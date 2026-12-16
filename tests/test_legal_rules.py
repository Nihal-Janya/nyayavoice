"""Comprehensive unit tests for NyayaVoice rules_config, classifier, and legal_rules."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.classifier import ClassificationResult, classify_complaint, load_rules_config
from backend.legal_rules import (
    COMPLAINT_STATUSES,
    STATUTORY_TRACKS,
    compute_sla_deadlines,
    evaluate_sla_status,
    generate_legal_draft,
    get_initial_status,
    sign_efir,
    validate_transition,
)


def test_rules_config_matches_agents_contract() -> None:
    cfg = load_rules_config()
    assert tuple(cfg["statutory_tracks"]) == STATUTORY_TRACKS
    assert tuple(cfg["complaint_statuses"]) == COMPLAINT_STATUSES
    assert set(cfg["supported_languages"]) == {"en", "hi", "kn", "ta", "te", "ml"}


def test_classify_bnss_efir_and_woman_proviso() -> None:
    res = classify_complaint(
        "I want to file a Zero FIR at the police station because my phone was stolen and I was threatened.",
        language="en",
    )
    assert isinstance(res, ClassificationResult)
    assert res.statutory_track == "BNSS_EFIR"
    assert res.confidence > 0.5
    assert res.woman_officer_required is False

    res_woman = classify_complaint(
        "I am reporting stalking and molestation near the railway station for an e-FIR.",
        language="en",
    )
    assert res_woman.statutory_track == "BNSS_EFIR"
    assert res_woman.woman_officer_required is True


def test_classify_bnss_prelim_enquiry_eligible() -> None:
    res = classify_complaint(
        "Someone committed fraud and cheating in a commercial dispute; I want to file an FIR.",
        language="en",
    )
    assert res.statutory_track == "BNSS_EFIR"
    assert res.prelim_enquiry_eligible is True


def test_classify_posh_workplace_harassment() -> None:
    res = classify_complaint(
        "My manager at the office made unwelcome sexual advances and asked for sexual favours for my promotion.",
        language="en",
    )
    assert res.statutory_track == "POSH"
    assert res.woman_officer_required is True
    assert res.prelim_enquiry_eligible is False
    assert any("POSH" in sec for sec in res.applicable_sections)


def test_classify_ragging_campus() -> None:
    res = classify_complaint(
        "Senior students in the college hostel forced freshers to strip during ragging last night.",
        language="en",
    )
    assert res.statutory_track == "RAGGING"
    assert res.prelim_enquiry_eligible is False
    assert any("UGC" in sec for sec in res.applicable_sections)


def test_classify_multilingual_and_deterministic_fallback() -> None:
    hindi_theft = classify_complaint("मेरा फोन चोरी हो गया है, पुलिस में एफआईआर दर्ज करनी है।", language="hi")
    assert hindi_theft.statutory_track == "BNSS_EFIR"

    fallback_1 = classify_complaint("Something happened yesterday evening.", language="en")
    fallback_2 = classify_complaint("Something happened yesterday evening.", language="en")
    assert fallback_1.statutory_track == "BNSS_EFIR"
    assert fallback_1 == fallback_2


def test_initial_status_and_sla_deadlines() -> None:
    base = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    assert get_initial_status("BNSS_EFIR", is_efir_signed=False) == "DRAFT_UNSIGNED"
    assert get_initial_status("BNSS_EFIR", is_efir_signed=True) == "REGISTERED"
    assert get_initial_status("POSH") == "REGISTERED"
    assert get_initial_status("RAGGING") == "REGISTERED"

    bnss_sla = compute_sla_deadlines("BNSS_EFIR", created_at=base)
    assert bnss_sla["sla_hours"] == 72
    assert bnss_sla["signature_due_at"] == base + timedelta(hours=72)

    posh_sla = compute_sla_deadlines("POSH", created_at=base)
    assert posh_sla["milestones"]["posh_7d_respondent_notice_due"] == base + timedelta(days=7)
    assert posh_sla["milestones"]["posh_10d_respondent_reply_due"] == base + timedelta(days=17)
    assert posh_sla["milestones"]["posh_90d_inquiry_completion_due"] == base + timedelta(days=90)
    assert posh_sla["milestones"]["posh_10d_report_submission_due"] == base + timedelta(days=100)
    assert posh_sla["milestones"]["posh_60d_employer_action_due"] == base + timedelta(days=160)

    rag_sla = compute_sla_deadlines("RAGGING", created_at=base)
    assert rag_sla["sla_hours"] == 24
    assert rag_sla["sla_due_at"] == base + timedelta(hours=24)


def test_sign_efir_72h_window() -> None:
    base = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    ok = sign_efir("DRAFT_UNSIGNED", created_at=base, signed_at=base + timedelta(hours=48))
    assert ok["success"] is True
    assert ok["new_status"] == "REGISTERED"

    expired = sign_efir("DRAFT_UNSIGNED", created_at=base, signed_at=base + timedelta(hours=73))
    assert expired["success"] is False
    assert expired["new_status"] == "SIGNATURE_EXPIRED"

    not_draft = sign_efir("REGISTERED", created_at=base, signed_at=base + timedelta(hours=1))
    assert not_draft["success"] is False
    assert not_draft["new_status"] == "REGISTERED"


def test_validate_transition_rules() -> None:
    ok_sign, _ = validate_transition("BNSS_EFIR", "DRAFT_UNSIGNED", "REGISTERED", signature_provided=True)
    assert ok_sign is True

    bad_sign, _ = validate_transition("BNSS_EFIR", "DRAFT_UNSIGNED", "REGISTERED", signature_provided=False)
    assert bad_sign is False

    bad_prelim, _ = validate_transition("BNSS_EFIR", "REGISTERED", "PRELIM_ENQUIRY_14D", dsp_approved=False)
    assert bad_prelim is False

    ok_prelim, _ = validate_transition("BNSS_EFIR", "REGISTERED", "PRELIM_ENQUIRY_14D", dsp_approved=True)
    assert ok_prelim is True

    bad_posh_sp, _ = validate_transition("POSH", "REGISTERED", "ESCALATED_SP")
    assert bad_posh_sp is False

    ok_bnss_sp, _ = validate_transition("BNSS_EFIR", "REGISTERED", "ESCALATED_SP")
    assert ok_bnss_sp is True

    bad_terminal, _ = validate_transition("BNSS_EFIR", "SIGNATURE_EXPIRED", "REGISTERED", signature_provided=True)
    assert bad_terminal is False


def test_evaluate_sla_status_breaches() -> None:
    base = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    sig_breach = evaluate_sla_status(
        "BNSS_EFIR", "DRAFT_UNSIGNED", created_at=base, now=base + timedelta(hours=75)
    )
    assert sig_breach["breached"] is True
    assert sig_breach["recommended_status"] == "SIGNATURE_EXPIRED"

    sp_refusal = evaluate_sla_status(
        "BNSS_EFIR", "REGISTERED", created_at=base, now=base + timedelta(hours=1), officer_refused=True
    )
    assert sp_refusal["breached"] is True
    assert sp_refusal["recommended_status"] == "ESCALATED_SP"

    prelim_breach = evaluate_sla_status(
        "BNSS_EFIR", "PRELIM_ENQUIRY_14D", created_at=base, now=base + timedelta(days=15)
    )
    assert prelim_breach["breached"] is True
    assert prelim_breach["recommended_status"] == "ESCALATED_L2"

    rag_breach = evaluate_sla_status(
        "RAGGING", "REGISTERED", created_at=base, now=base + timedelta(hours=25)
    )
    assert rag_breach["breached"] is True
    assert rag_breach["recommended_status"] == "ESCALATED_L2"

    posh_ok = evaluate_sla_status(
        "POSH", "REGISTERED", created_at=base, now=base + timedelta(days=30)
    )
    assert posh_ok["breached"] is False
    assert posh_ok["recommended_status"] == "REGISTERED"

    posh_breach = evaluate_sla_status(
        "POSH", "REGISTERED", created_at=base, now=base + timedelta(days=91)
    )
    assert posh_breach["breached"] is True
    assert posh_breach["recommended_status"] == "ESCALATED_L2"


def test_generate_legal_drafts_all_tracks() -> None:
    base = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    bnss_draft = generate_legal_draft(
        "BNSS_EFIR",
        {
            "complaint_id": "CMP-001",
            "language": "hi",
            "masked_text": "My bag was snatched near Majestic.",
            "status": "DRAFT_UNSIGNED",
            "created_at": base,
            "woman_officer_required": True,
            "prelim_enquiry_eligible": True,
            "bsa_sha256": "abc123",
        },
    )
    assert bnss_draft["statutory_track"] == "BNSS_EFIR"
    assert "BNSS SEC. 173" in bnss_draft["title"]
    assert "Woman Officer Proviso Triggered: YES" in bnss_draft["draft_text"]
    assert "abc123" in bnss_draft["draft_text"]

    posh_draft = generate_legal_draft(
        "POSH",
        {
            "complaint_id": "CMP-002",
            "language": "en",
            "masked_text": "Unwelcome advances by [PERSON] at office.",
            "status": "REGISTERED",
            "created_at": base,
        },
    )
    assert posh_draft["statutory_track"] == "POSH"
    assert "POSH ACT, 2013" in posh_draft["title"]
    assert "90-Day Inquiry" in posh_draft["draft_text"]

    rag_draft = generate_legal_draft(
        "RAGGING",
        {
            "complaint_id": "CMP-003",
            "language": "en",
            "masked_text": "Freshers harassed in hostel.",
            "status": "REGISTERED",
            "created_at": base,
        },
    )
    assert rag_draft["statutory_track"] == "RAGGING"
    assert "24-HOUR FIR" in rag_draft["title"]
    assert "UGC" in rag_draft["draft_text"]
