"""Tests for Inngest routes, fail-safe events, public status privacy, authority auth, and BSA disk tamper detection."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

os.environ["MOCK_ASR"] = "1"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backend.database as db_mod
from backend.database import Base
from backend.inngest_client import emit_workflow_event
from backend.main import app

ALLOWED_PUBLIC_STATUS_FIELDS = {
    "id",
    "created_at",
    "statutory_track",
    "status",
    "signature_deadline_at",
    "sla_deadline_at",
    "simulated_hours_elapsed",
}


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Use a fresh temporary SQLite database for every test."""
    db_file = tmp_path / "test_inngest.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("NYAYAVOICE_DB_URL", db_url)
    monkeypatch.setenv("MOCK_ASR", "1")
    monkeypatch.delenv("REQUIRE_AUTHORITY_AUTH", raising=False)
    monkeypatch.delenv("AUTHORITY_PASSCODE", raising=False)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestingSessionLocal)

    import backend.main as main_mod

    monkeypatch.setattr(main_mod, "SessionLocal", TestingSessionLocal)
    Base.metadata.create_all(bind=test_engine)
    yield TestingSessionLocal
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_inngest_route_registered() -> None:
    paths = {getattr(route, "path", "") for route in app.routes}
    assert "/api/inngest" in paths, f"/api/inngest not found in routes: {sorted(paths)}"


def test_emit_workflow_event_fails_safe_when_dev_server_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("INNGEST_ENABLED", "1")
    monkeypatch.setenv("MOCK_ASR", "0")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)

    with patch("backend.inngest_client.inngest_client.send_sync", side_effect=ConnectionError("Dev server offline")):
        event_id = emit_workflow_event(
            "nyayavoice/complaint.created",
            {
                "complaint_id": "NV-OFFLINE-TEST",
                "statutory_track": "BNSS_EFIR",
                "status": "DRAFT_UNSIGNED",
                "created_at_iso": "2026-12-19T14:00:00Z",
                "demo_fast_mode": False,
            },
        )
    assert event_id is None


def test_public_status_returns_only_allowed_fields_no_pii(client: TestClient) -> None:
    secret_phone = "9876543210"
    secret_name = "Confidential Informant"
    create_res = client.post(
        "/api/complaints",
        data={
            "language": "en",
            "informant_name": secret_name,
            "text": f"Someone threatened me near my house. Call {secret_phone}.",
        },
    )
    assert create_res.status_code == 201
    cid = create_res.json()["complaint"]["id"]

    pub_res = client.get(f"/api/complaints/{cid}/public-status")
    assert pub_res.status_code == 200
    payload = pub_res.json()

    assert set(payload.keys()) == ALLOWED_PUBLIC_STATUS_FIELDS
    assert payload["id"] == cid
    assert payload["statutory_track"] == "BNSS_EFIR"
    serialized = str(payload)
    assert secret_phone not in serialized
    assert secret_name not in serialized
    assert "threatened" not in serialized
    assert "transcript" not in serialized.lower()


def test_optional_authority_passcode_guard(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REQUIRE_AUTHORITY_AUTH", "1")
    monkeypatch.setenv("AUTHORITY_PASSCODE", "test-secret-2026")

    # Citizen-facing endpoints remain open without passcode
    assert client.get("/health").status_code == 200
    create_res = client.post(
        "/api/complaints",
        data={"language": "en", "text": "My bicycle was stolen from the apartment."},
    )
    assert create_res.status_code == 201
    cid = create_res.json()["complaint"]["id"]
    assert client.get(f"/api/complaints/{cid}/public-status").status_code == 200

    # Authority-only endpoints reject missing or wrong passcode
    assert client.get("/api/complaints").status_code in {401, 403}
    assert (
        client.get("/api/complaints", headers={"X-Authority-Passcode": "wrong-pass"}).status_code
        in {401, 403}
    )

    # Authority-only endpoints succeed with correct passcode
    ok_res = client.get(
        "/api/complaints",
        headers={"X-Authority-Passcode": "test-secret-2026"},
    )
    assert ok_res.status_code == 200
    assert client.get(
        f"/api/complaints/{cid}",
        headers={"X-Authority-Passcode": "test-secret-2026"},
    ).status_code == 200


def test_disk_backed_bsa_tamper_detection(client: TestClient) -> None:
    audio_bytes = b"RIFF\x00\x00\x00\x00WAVEfmt authentic-evidence-bytes-12345"
    res = client.post(
        "/api/complaints",
        data={
            "language": "en",
            "source_device": "test-mic",
            "text": "My phone was stolen at the metro station.",
        },
        files={"audio": ("evidence.wav", audio_bytes, "audio/wav")},
    )
    assert res.status_code == 201
    cid = res.json()["complaint"]["id"]
    audio_path = ROOT / "storage" / "audio" / f"{cid}.bin"

    try:
        assert audio_path.exists(), f"Expected sealed audio file at {audio_path}"

        ok_forensics = client.get(f"/api/complaints/{cid}/forensics")
        assert ok_forensics.status_code == 200
        assert ok_forensics.json()["verified"] is True

        # Flip 1 byte in the disk-backed sealed audio file
        tampered = bytearray(audio_path.read_bytes())
        tampered[-1] ^= 0x01
        audio_path.write_bytes(bytes(tampered))

        tampered_forensics = client.get(f"/api/complaints/{cid}/forensics")
        assert tampered_forensics.status_code == 200
        assert tampered_forensics.json()["verified"] is False
    finally:
        if audio_path.exists():
            audio_path.unlink()
