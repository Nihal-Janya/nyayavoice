"""Comprehensive API tests for NyayaVoice FastAPI backend using MOCK_ASR=1."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["MOCK_ASR"] = "1"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backend.database as db_mod
from backend.database import AuditLog, Base
from backend.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Use a fresh temporary SQLite database for every test."""
    db_file = tmp_path / "test_nyayavoice.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("NYAYAVOICE_DB_URL", db_url)
    monkeypatch.setenv("MOCK_ASR", "1")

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


def test_health_endpoint_and_demo_seeder(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["mock_asr"] is True
    assert data["db_ok"] is True
    assert set(data["statutory_tracks"]) == {"BNSS_EFIR", "POSH", "RAGGING"}
    assert "DRAFT_UNSIGNED" in data["complaint_statuses"]
    assert "ESCALATED_SP" in data["complaint_statuses"]
    assert set(data["supported_languages"].keys()) == {"en", "hi", "kn", "ta", "te", "ml"}

    # Startup seeder should have seeded 3 demo complaints
    list_res = client.get("/api/complaints")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 3


def test_voice_intake_and_forensics_certificate(client: TestClient) -> None:
    audio_bytes = b"RIFF\x00\x00\x00\x00WAVEfmt mock-audio-payload"
    res = client.post(
        "/api/complaints",
        data={
            "language": "hi",
            "source_device": "android-test-mic",
            "informant_name": "Suresh",
            "text": "My phone 9876543210 was stolen at the railway station.",
        },
        files={"audio": ("complaint.wav", audio_bytes, "audio/wav")},
    )
    assert res.status_code == 201
    body = res.json()
    cid = body["complaint"]["id"]
    assert body["complaint"]["statutory_track"] == "BNSS_EFIR"
    assert body["complaint"]["status"] == "DRAFT_UNSIGNED"
    assert body["complaint"]["audio_sha256"] is not None
    assert "9876543210" not in body["masked_text"]
    assert "63(4)(c)" in body["bsa_certificate"]["statute"]

    # Endpoint 8: Forensics certificate + hash verification
    f_res = client.get(f"/api/complaints/{cid}/forensics")
    assert f_res.status_code == 200
    assert f_res.json()["verified"] is True

    sha = body["complaint"]["audio_sha256"]
    f_match = client.get(f"/api/complaints/{cid}/forensics", params={"expected_hash": sha})
    assert f_match.status_code == 200
    assert f_match.json()["verified"] is True

    f_mismatch = client.get(f"/api/complaints/{cid}/forensics", params={"expected_hash": "0" * 64})
    assert f_mismatch.status_code == 200
    assert f_mismatch.json()["verified"] is False


def test_bnss_efir_sign_within_72h_and_prelim_enquiry_and_escalation(client: TestClient) -> None:
    create_res = client.post(
        "/api/complaints",
        data={
            "language": "en",
            "text": "Someone broke into my shop and stole cash.",
            "informant_name": "Anita",
        },
    )
    assert create_res.status_code == 201
    cid = create_res.json()["complaint"]["id"]
    assert create_res.json()["complaint"]["status"] == "DRAFT_UNSIGNED"

    # Sign within 72h window
    sign_res = client.post(
        f"/api/complaints/{cid}/sign",
        json={"informant_name": "Anita", "signature_method": "aadhaar_esign_mock"},
    )
    assert sign_res.status_code == 200
    assert sign_res.json()["status"] == "REGISTERED"

    # Transition to PRELIM_ENQUIRY_14D requires dsp_approved=True
    bad_tr = client.post(
        f"/api/complaints/{cid}/transition",
        json={"target_status": "PRELIM_ENQUIRY_14D", "actor": "sho", "dsp_approved": False},
    )
    assert bad_tr.status_code == 400

    good_tr = client.post(
        f"/api/complaints/{cid}/transition",
        json={"target_status": "PRELIM_ENQUIRY_14D", "actor": "dsp", "dsp_approved": True},
    )
    assert good_tr.status_code == 200
    assert good_tr.json()["status"] == "PRELIM_ENQUIRY_14D"

    # Escalate to SP (BNSS Sec. 173(4))
    sp_tr = client.post(
        f"/api/complaints/{cid}/transition",
        json={"target_status": "ESCALATED_SP", "actor": "informant", "reason": "No action after enquiry"},
    )
    assert sp_tr.status_code == 200
    assert sp_tr.json()["status"] == "ESCALATED_SP"

    # Check detail + audit logs
    detail_res = client.get(f"/api/complaints/{cid}")
    assert detail_res.status_code == 200
    logs = detail_res.json()["audit_logs"]
    actions = [l["action"] for l in logs]
    assert "COMPLAINT_CREATED" in actions
    assert "EFIR_SIGNED" in actions
    assert actions.count("STATUS_TRANSITION") == 2


def test_sla_tick_signature_expiry_and_ragging_escalation(client: TestClient) -> None:
    # Create an unsigned BNSS e-FIR
    bnss_res = client.post(
        "/api/complaints",
        data={"language": "en", "text": "Theft of motorcycle outside office."},
    )
    bnss_id = bnss_res.json()["complaint"]["id"]

    # Create a RAGGING complaint (24h FIR SLA)
    rag_res = client.post(
        "/api/complaints",
        data={
            "language": "en",
            "text": "Senior students are ragging and assaulting freshers in the hostel.",
        },
    )
    rag_id = rag_res.json()["complaint"]["id"]
    assert rag_res.json()["complaint"]["statutory_track"] == "RAGGING"
    assert rag_res.json()["complaint"]["status"] == "REGISTERED"

    # Advance 25 hours -> RAGGING should escalate to ESCALATED_L2, BNSS still DRAFT_UNSIGNED
    tick_25 = client.post("/api/sla/tick", json={"hours_elapsed": 25.0})
    assert tick_25.status_code == 200
    rag_detail = client.get(f"/api/complaints/{rag_id}").json()
    assert rag_detail["complaint"]["status"] == "ESCALATED_L2"
    assert client.get(f"/api/complaints/{bnss_id}").json()["complaint"]["status"] == "DRAFT_UNSIGNED"

    # Advance another 50 hours (total 75h > 72h) -> BNSS e-FIR should expire
    tick_50 = client.post("/api/sla/tick", json={"hours_elapsed": 50.0, "complaint_id": bnss_id})
    assert tick_50.status_code == 200
    bnss_detail = client.get(f"/api/complaints/{bnss_id}").json()
    assert bnss_detail["complaint"]["status"] == "SIGNATURE_EXPIRED"


def test_audit_log_is_append_only(isolated_db) -> None:
    session = isolated_db()
    try:
        log = AuditLog(
            complaint_id="NV-TEST-APPEND",
            actor="tester",
            action="TEST_EVENT",
            from_status=None,
            to_status="REGISTERED",
            details_json="{}",
        )
        session.add(log)
        session.commit()

        log.action = "TAMPERED"
        with pytest.raises(ValueError, match="append-only"):
            session.commit()
        session.rollback()

        session.delete(log)
        with pytest.raises(ValueError, match="append-only"):
            session.commit()
        session.rollback()
    finally:
        session.close()
