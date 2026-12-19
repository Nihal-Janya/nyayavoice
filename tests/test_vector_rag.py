"""Tests for Qdrant-backed BNS 2023 + Legacy IPC vector RAG retrieval."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ["MOCK_ASR"] = "1"
os.environ["QDRANT_IN_MEMORY"] = "1"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.classifier import classify_complaint
from backend.vector_store import LegalVectorStore, StatuteMatch, get_vector_store


@pytest.fixture(scope="module")
def store() -> LegalVectorStore:
    return get_vector_store()


def test_vector_store_corpus_indexed(store: LegalVectorStore) -> None:
    matches = store.retrieve_sections("theft of property", top_k=5)
    assert len(matches) >= 3
    for match in matches:
        assert isinstance(match, StatuteMatch)
        assert 0.0 <= match.score <= 1.0
        assert match.track in {"BNSS_EFIR", "POSH", "RAGGING"}
        assert match.code
        assert match.title
        assert match.punishment


def test_rag_phone_snatching_bns_304(store: LegalVectorStore) -> None:
    query = "Two men on a bike snatched my mobile phone out of my hand near Majestic bus stand."
    matches = store.retrieve_sections(query, track_hint="BNSS_EFIR", top_k=3)
    codes = [m.code for m in matches]
    assert any("304" in code for code in codes), f"Expected BNS Sec. 304 in {codes}"

    cls_res = classify_complaint(query, language="en")
    assert cls_res.statutory_track == "BNSS_EFIR"
    assert len(cls_res.matched_statute_details) >= 1
    assert any("304" in d["code"] for d in cls_res.matched_statute_details)


def test_rag_house_burglary_bns_305_ipc_380(store: LegalVectorStore) -> None:
    query = "Burglars broke into my locked house at night and stole gold jewellery and cash from the dwelling."
    matches = store.retrieve_sections(query, track_hint="BNSS_EFIR", top_k=3)
    combined = " ".join(f"{m.code} {m.legacy_ipc or ''}" for m in matches)
    assert "305" in combined or "380" in combined, f"Expected BNS 305 / IPC 380 in {combined}"


def test_rag_online_bank_cheating_bns_318_4_ipc_420(store: LegalVectorStore) -> None:
    query = "Scammers cheated me through online bank OTP phishing fraud and stole Rs 50000 from my account."
    matches = store.retrieve_sections(query, track_hint="BNSS_EFIR", top_k=3)
    combined = " ".join(f"{m.code} {m.legacy_ipc or ''}" for m in matches)
    assert "318(4)" in combined or "420" in combined, f"Expected BNS 318(4) / IPC 420 in {combined}"
    cheating_match = next(
        m for m in matches if "318(4)" in m.code or "420" in (m.legacy_ipc or "")
    )
    assert cheating_match.prelim_enquiry_eligible is True

    cls_res = classify_complaint(query, language="en")
    assert cls_res.statutory_track == "BNSS_EFIR"
    assert cls_res.prelim_enquiry_eligible is True


def test_rag_stalking_bns_78_ipc_354d_woman_officer(store: LegalVectorStore) -> None:
    query = "A man has been stalking and following me repeatedly every day from my office and sending unwanted messages online."
    matches = store.retrieve_sections(query, track_hint="BNSS_EFIR", top_k=3)
    combined = " ".join(f"{m.code} {m.legacy_ipc or ''}" for m in matches)
    assert "78" in combined or "354D" in combined, f"Expected BNS 78 / IPC 354D in {combined}"
    stalking_match = next(
        m for m in matches if "78" in m.code or "354D" in (m.legacy_ipc or "")
    )
    assert stalking_match.woman_officer_required is True

    cls_res = classify_complaint(query, language="en")
    assert cls_res.statutory_track == "BNSS_EFIR"
    assert cls_res.woman_officer_required is True


def test_rag_workplace_harassment_posh(store: LegalVectorStore) -> None:
    query = "My manager at the workplace made unwelcome sexual advances and asked for sexual favours for my promotion."
    matches = store.retrieve_sections(query, track_hint="POSH", top_k=3)
    assert any("POSH" in m.code or m.track == "POSH" for m in matches), (
        f"Expected POSH statute in {[(m.code, m.track) for m in matches]}"
    )

    cls_res = classify_complaint(query, language="en")
    assert cls_res.statutory_track == "POSH"
    assert any("POSH" in sec for sec in cls_res.applicable_sections)


def test_rag_hostel_ragging_ugc(store: LegalVectorStore) -> None:
    query = "Senior students in the college hostel assaulted and humiliated freshers during ragging last night."
    matches = store.retrieve_sections(query, track_hint="RAGGING", top_k=3)
    assert any("UGC" in m.code or m.track == "RAGGING" for m in matches), (
        f"Expected UGC Anti-Ragging statute in {[(m.code, m.track) for m in matches]}"
    )

    cls_res = classify_complaint(query, language="en")
    assert cls_res.statutory_track == "RAGGING"
    assert any("UGC" in sec for sec in cls_res.applicable_sections)
