"""Statutory escalation timers, status transitions, and legal draft generators.

Implements deterministic statutory workflows for:
- BNSS_EFIR: Bharatiya Nagarik Suraksha Sanhita, 2023 Sec. 173(1)-(4)
- POSH: Sexual Harassment of Women at Workplace Act, 2013 (7d/10d/90d/10d/60d)
- RAGGING: UGC Anti-Ragging Regulations, 2009 (24h FIR SLA)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.classifier import load_rules_config

STATUTORY_TRACKS: tuple[str, ...] = ("BNSS_EFIR", "POSH", "RAGGING")

COMPLAINT_STATUSES: tuple[str, ...] = (
    "DRAFT_UNSIGNED",
    "REGISTERED",
    "PRELIM_ENQUIRY_14D",
    "ESCALATED_L2",
    "ESCALATED_SP",
    "SIGNATURE_EXPIRED",
    "RESOLVED",
)

TERMINAL_STATUSES: frozenset[str] = frozenset({"RESOLVED", "SIGNATURE_EXPIRED"})


def ensure_utc(dt: datetime | None) -> datetime:
    """Normalize a datetime to timezone-aware UTC; default to current UTC time."""
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_track(statutory_track: str) -> None:
    if statutory_track not in STATUTORY_TRACKS:
        raise ValueError(
            f"Invalid statutory_track {statutory_track!r}; expected one of {STATUTORY_TRACKS}"
        )


def _validate_status(status: str) -> None:
    if status not in COMPLAINT_STATUSES:
        raise ValueError(
            f"Invalid complaint status {status!r}; expected one of {COMPLAINT_STATUSES}"
        )


def get_initial_status(statutory_track: str, is_efir_signed: bool = False) -> str:
    """Return the initial complaint status for a statutory track.

    BNSS Sec. 173(1)(ii): Electronic information (e-FIR) starts as DRAFT_UNSIGNED
    until signed by the informant within 72 hours, unless already signed.
    POSH and RAGGING complaints start as REGISTERED.
    """
    _validate_track(statutory_track)
    if statutory_track == "BNSS_EFIR" and not is_efir_signed:
        return "DRAFT_UNSIGNED"
    return "REGISTERED"


def compute_sla_deadlines(
    statutory_track: str,
    created_at: datetime | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Compute statutory SLA deadlines and milestones for a complaint.

    Returns a dictionary containing:
        - statutory_track: str
        - initial_status: str
        - sla_hours: int
        - sla_due_at: datetime (UTC)
        - signature_due_at: datetime | None (72h for BNSS_EFIR)
        - prelim_enquiry_due_at: datetime | None (14d when PRELIM_ENQUIRY_14D)
        - milestones: dict[str, datetime]
    """
    _validate_track(statutory_track)
    base_time = ensure_utc(created_at)
    cfg = load_rules_config()
    sla_cfg: dict[str, int] = cfg["tracks"][statutory_track]["sla"]
    resolved_status = status or get_initial_status(statutory_track)
    _validate_status(resolved_status)

    signature_due_at: datetime | None = None
    prelim_enquiry_due_at: datetime | None = None
    milestones: dict[str, datetime] = {}

    if statutory_track == "BNSS_EFIR":
        sig_hours = int(sla_cfg.get("efir_signature_hours", 72))
        prelim_days = int(sla_cfg.get("prelim_enquiry_days", 14))
        zero_fir_hours = int(sla_cfg.get("zero_fir_transfer_hours", 24))
        sp_hours = int(sla_cfg.get("sp_escalation_trigger_hours", 24))

        signature_due_at = base_time + timedelta(hours=sig_hours)
        milestones = {
            "efir_72h_signature_due": signature_due_at,
            "zero_fir_24h_transfer_due": base_time + timedelta(hours=zero_fir_hours),
            "sp_escalation_trigger_due": base_time + timedelta(hours=sp_hours),
            "prelim_enquiry_14d_due": base_time + timedelta(days=prelim_days),
        }
        if resolved_status == "DRAFT_UNSIGNED":
            sla_hours = sig_hours
            sla_due_at = signature_due_at
        elif resolved_status == "PRELIM_ENQUIRY_14D":
            sla_hours = prelim_days * 24
            prelim_enquiry_due_at = base_time + timedelta(days=prelim_days)
            sla_due_at = prelim_enquiry_due_at
        else:
            sla_hours = zero_fir_hours
            sla_due_at = milestones["zero_fir_24h_transfer_due"]

    elif statutory_track == "POSH":
        notice_days = int(sla_cfg.get("respondent_notice_days", 7))
        reply_days = int(sla_cfg.get("respondent_reply_days", 10))
        inquiry_days = int(sla_cfg.get("inquiry_completion_days", 90))
        report_days = int(sla_cfg.get("report_submission_days", 10))
        action_days = int(sla_cfg.get("employer_action_days", 60))

        notice_due = base_time + timedelta(days=notice_days)
        reply_due = notice_due + timedelta(days=reply_days)
        inquiry_due = base_time + timedelta(days=inquiry_days)
        report_due = inquiry_due + timedelta(days=report_days)
        action_due = report_due + timedelta(days=action_days)

        sla_hours = inquiry_days * 24
        sla_due_at = inquiry_due
        milestones = {
            "posh_7d_respondent_notice_due": notice_due,
            "posh_10d_respondent_reply_due": reply_due,
            "posh_90d_inquiry_completion_due": inquiry_due,
            "posh_10d_report_submission_due": report_due,
            "posh_60d_employer_action_due": action_due,
        }

    else:  # RAGGING
        fir_hours = int(sla_cfg.get("fir_registration_hours", 24))
        squad_hours = int(sla_cfg.get("anti_ragging_squad_probe_hours", 24))
        arc_days = int(sla_cfg.get("arc_action_days", 7))

        sla_hours = fir_hours
        sla_due_at = base_time + timedelta(hours=fir_hours)
        milestones = {
            "ragging_24h_fir_due": sla_due_at,
            "ragging_24h_squad_probe_due": base_time + timedelta(hours=squad_hours),
            "ragging_7d_arc_action_due": base_time + timedelta(days=arc_days),
        }

    return {
        "statutory_track": statutory_track,
        "initial_status": resolved_status,
        "sla_hours": sla_hours,
        "sla_due_at": sla_due_at,
        "signature_due_at": signature_due_at,
        "prelim_enquiry_due_at": prelim_enquiry_due_at,
        "milestones": milestones,
    }


def validate_transition(
    statutory_track: str,
    current_status: str,
    target_status: str,
    *,
    dsp_approved: bool = False,
    officer_refused: bool = False,
    signature_provided: bool = False,
) -> tuple[bool, str]:
    """Validate whether a statutory status transition is legally permitted."""
    _validate_track(statutory_track)
    _validate_status(current_status)
    _validate_status(target_status)

    if current_status == target_status:
        return True, f"Status remains {current_status}."

    if current_status in TERMINAL_STATUSES:
        return (
            False,
            f"Cannot transition from terminal status {current_status} to {target_status}.",
        )

    if current_status == "DRAFT_UNSIGNED":
        if target_status == "REGISTERED":
            if not signature_provided:
                return (
                    False,
                    "BNSS Sec. 173(1)(ii): Informant signature is required to register an unsigned e-FIR.",
                )
            return True, "Informant signature verified; e-FIR registered."
        if target_status == "SIGNATURE_EXPIRED":
            return True, "72-hour BNSS Sec. 173(1)(ii) signature window expired."
        if target_status == "ESCALATED_SP" and officer_refused:
            return True, "BNSS Sec. 173(4) escalation to Superintendent of Police."
        return (
            False,
            f"Invalid transition from DRAFT_UNSIGNED to {target_status}; must sign or expire.",
        )

    if target_status == "PRELIM_ENQUIRY_14D":
        if statutory_track != "BNSS_EFIR":
            return (
                False,
                "PRELIM_ENQUIRY_14D under BNSS Sec. 173(3) applies only to BNSS_EFIR complaints.",
            )
        if not dsp_approved:
            return (
                False,
                "BNSS Sec. 173(3): Prior permission of Deputy Superintendent of Police (DSP) is required for 14-day preliminary enquiry.",
            )
        if current_status == "REGISTERED":
            return True, "BNSS Sec. 173(3) 14-day DSP-approved preliminary enquiry initiated."
        return False, f"Cannot enter PRELIM_ENQUIRY_14D from {current_status}."

    if target_status == "ESCALATED_SP":
        if statutory_track != "BNSS_EFIR":
            return (
                False,
                "ESCALATED_SP under BNSS Sec. 173(4) applies only to BNSS_EFIR complaints.",
            )
        return (
            True,
            "BNSS Sec. 173(4): Escalated to Superintendent of Police (SP).",
        )

    if target_status == "ESCALATED_L2":
        return True, f"Escalated to Level 2 authority from {current_status}."

    if target_status == "RESOLVED":
        return True, f"Complaint marked RESOLVED from {current_status}."

    return False, f"Transition {current_status} -> {target_status} is not permitted."


def sign_efir(
    current_status: str,
    created_at: datetime,
    signed_at: datetime | None = None,
    signature_due_at: datetime | None = None,
) -> dict[str, Any]:
    """Process informant signature within the BNSS Sec. 173(1)(ii) 72-hour window."""
    _validate_status(current_status)
    created_utc = ensure_utc(created_at)
    signed_utc = ensure_utc(signed_at)
    deadline_utc = (
        ensure_utc(signature_due_at)
        if signature_due_at is not None
        else created_utc + timedelta(hours=72)
    )

    if current_status != "DRAFT_UNSIGNED":
        return {
            "success": False,
            "previous_status": current_status,
            "new_status": current_status,
            "signed_at": signed_utc,
            "deadline_at": deadline_utc,
            "reason": f"Complaint is in status {current_status}, not DRAFT_UNSIGNED.",
        }

    if signed_utc <= deadline_utc:
        return {
            "success": True,
            "previous_status": current_status,
            "new_status": "REGISTERED",
            "signed_at": signed_utc,
            "deadline_at": deadline_utc,
            "reason": "Informant signature verified within 72-hour BNSS Sec. 173(1)(ii) window.",
        }

    return {
        "success": False,
        "previous_status": current_status,
        "new_status": "SIGNATURE_EXPIRED",
        "signed_at": signed_utc,
        "deadline_at": deadline_utc,
        "reason": "72-hour BNSS Sec. 173(1)(ii) signature window expired; e-FIR marked SIGNATURE_EXPIRED.",
    }


def evaluate_sla_status(
    statutory_track: str,
    current_status: str,
    created_at: datetime,
    now: datetime | None = None,
    signature_due_at: datetime | None = None,
    prelim_enquiry_due_at: datetime | None = None,
    officer_refused: bool = False,
    sla_due_at: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate whether a complaint has breached its statutory SLA at `now`."""
    _validate_track(statutory_track)
    _validate_status(current_status)
    created_utc = ensure_utc(created_at)
    now_utc = ensure_utc(now)

    deadlines = compute_sla_deadlines(
        statutory_track=statutory_track,
        created_at=created_utc,
        status=current_status,
    )

    if current_status in TERMINAL_STATUSES:
        return {
            "statutory_track": statutory_track,
            "current_status": current_status,
            "recommended_status": current_status,
            "breached": False,
            "remaining_seconds": 0,
            "due_at": deadlines["sla_due_at"],
            "reason": f"Complaint is in terminal status {current_status}.",
        }

    if officer_refused and statutory_track == "BNSS_EFIR":
        return {
            "statutory_track": statutory_track,
            "current_status": current_status,
            "recommended_status": "ESCALATED_SP",
            "breached": True,
            "remaining_seconds": 0,
            "due_at": deadlines["milestones"]["sp_escalation_trigger_due"],
            "reason": "BNSS Sec. 173(4): Officer refused to record FIR; escalated to Superintendent of Police.",
        }

    if current_status == "DRAFT_UNSIGNED" and statutory_track == "BNSS_EFIR":
        sig_due = (
            ensure_utc(signature_due_at)
            if signature_due_at is not None
            else deadlines["signature_due_at"]
        )
        remaining = int((sig_due - now_utc).total_seconds())
        if now_utc > sig_due:
            return {
                "statutory_track": statutory_track,
                "current_status": current_status,
                "recommended_status": "SIGNATURE_EXPIRED",
                "breached": True,
                "remaining_seconds": remaining,
                "due_at": sig_due,
                "reason": "BNSS Sec. 173(1)(ii): 72-hour informant signature window expired.",
            }
        return {
            "statutory_track": statutory_track,
            "current_status": current_status,
            "recommended_status": current_status,
            "breached": False,
            "remaining_seconds": remaining,
            "due_at": sig_due,
            "reason": "Within 72-hour BNSS Sec. 173(1)(ii) informant signature window.",
        }

    if current_status == "PRELIM_ENQUIRY_14D" and statutory_track == "BNSS_EFIR":
        prelim_due = (
            ensure_utc(prelim_enquiry_due_at)
            if prelim_enquiry_due_at is not None
            else deadlines["milestones"]["prelim_enquiry_14d_due"]
        )
        remaining = int((prelim_due - now_utc).total_seconds())
        if now_utc > prelim_due:
            return {
                "statutory_track": statutory_track,
                "current_status": current_status,
                "recommended_status": "ESCALATED_L2",
                "breached": True,
                "remaining_seconds": remaining,
                "due_at": prelim_due,
                "reason": "BNSS Sec. 173(3): 14-day DSP-approved preliminary enquiry SLA breached.",
            }
        return {
            "statutory_track": statutory_track,
            "current_status": current_status,
            "recommended_status": current_status,
            "breached": False,
            "remaining_seconds": remaining,
            "due_at": prelim_due,
            "reason": "Within 14-day BNSS Sec. 173(3) preliminary enquiry window.",
        }

    due_at: datetime = (
        ensure_utc(sla_due_at)
        if sla_due_at is not None
        else deadlines["sla_due_at"]
    )
    remaining = int((due_at - now_utc).total_seconds())
    if now_utc > due_at and current_status == "REGISTERED":
        if statutory_track == "RAGGING":
            reason = "UGC Anti-Ragging Reg. 6.3/7: 24-hour mandatory FIR SLA breached."
        elif statutory_track == "POSH":
            reason = "POSH Act 2013 Sec. 11(4): 90-day ICC inquiry SLA breached."
        else:
            reason = "BNSS Sec. 173(1): 24-hour Zero FIR action/transfer SLA breached."
        return {
            "statutory_track": statutory_track,
            "current_status": current_status,
            "recommended_status": "ESCALATED_L2",
            "breached": True,
            "remaining_seconds": remaining,
            "due_at": due_at,
            "reason": reason,
        }

    return {
        "statutory_track": statutory_track,
        "current_status": current_status,
        "recommended_status": current_status,
        "breached": False,
        "remaining_seconds": remaining,
        "due_at": due_at,
        "reason": f"Within statutory SLA for {statutory_track}.",
    }


def generate_legal_draft(
    statutory_track: str,
    complaint_data: dict[str, Any],
) -> dict[str, Any]:
    """Generate a structured formal legal draft for the given statutory track.

    Args:
        statutory_track: One of BNSS_EFIR, POSH, RAGGING.
        complaint_data: Dictionary with keys such as complaint_id, language,
            masked_text (or english_text), status, created_at, woman_officer_required,
            prelim_enquiry_eligible, bsa_sha256, location, informant_alias.
    """
    _validate_track(statutory_track)
    cfg = load_rules_config()
    track_cfg = cfg["tracks"][statutory_track]

    complaint_id = complaint_data.get("complaint_id", "PENDING-ID")
    status = complaint_data.get("status") or get_initial_status(statutory_track)
    language = complaint_data.get("language", "en")
    narrative = (
        complaint_data.get("masked_text")
        or complaint_data.get("english_text")
        or complaint_data.get("transcript")
        or "[No narrative provided]"
    )
    bsa_hash = complaint_data.get("bsa_sha256", "NOT_SEALED")
    location = complaint_data.get("location", "Jurisdiction / Zero-FIR Intake")
    informant = complaint_data.get("informant_alias", "Informant (Identity Protected)")
    woman_officer_required = bool(complaint_data.get("woman_officer_required", False))
    prelim_eligible = bool(complaint_data.get("prelim_enquiry_eligible", False))

    created_at = ensure_utc(complaint_data.get("created_at"))
    deadlines = compute_sla_deadlines(
        statutory_track=statutory_track,
        created_at=created_at,
        status=status,
    )
    sla_summary = {
        k: v.isoformat() if isinstance(v, datetime) else v
        for k, v in deadlines["milestones"].items()
    }

    procedural_notes: list[str] = []

    if statutory_track == "BNSS_EFIR":
        title = "ZERO FIR / ELECTRONIC INFORMATION DRAFT (BNSS SEC. 173)"
        procedural_notes.append(
            "Zero FIR Mandate (BNSS Sec. 173(1)): Must be recorded regardless of territorial jurisdiction and transferred to the jurisdictional police station."
        )
        procedural_notes.append(
            "72-Hour Signature Window (BNSS Sec. 173(1)(ii)): Electronic information must be signed by the informant within 72 hours to take effect as FIR."
        )
        if woman_officer_required:
            procedural_notes.append(
                "Woman Officer Proviso (BNSS Sec. 173(1) Proviso): Statement MUST be recorded by a woman police officer or any woman officer."
            )
        if prelim_eligible:
            procedural_notes.append(
                "Preliminary Enquiry Option (BNSS Sec. 173(3)): For offences punishable 3 to <7 years, a 14-day preliminary enquiry requires prior DSP permission."
            )
        procedural_notes.append(
            "SP Escalation Remedy (BNSS Sec. 173(4)): On refusal by Officer-in-Charge, send substance of information in writing to the Superintendent of Police."
        )

        draft_text = (
            f"=== {title} ===\n"
            f"Reference ID: {complaint_id} | Status: {status} | Language: {language}\n"
            f"Informant: {informant} | Place of Receipt: {location}\n"
            f"BSA Sec. 63(4)(c) Audio Hash (SHA-256): {bsa_hash}\n"
            f"Woman Officer Proviso Triggered: {'YES' if woman_officer_required else 'NO'}\n"
            f"72-Hour Signature Deadline (UTC): {deadlines['signature_due_at'].isoformat()}\n\n"
            f"STATEMENT OF INFORMATION:\n{narrative}\n\n"
            f"APPLICABLE PROVISIONS:\n- " + "\n- ".join(track_cfg["sections"]) + "\n\n"
            f"PROCEDURAL MANDATES:\n- " + "\n- ".join(procedural_notes)
        )

    elif statutory_track == "POSH":
        title = "FORMAL COMPLAINT TO INTERNAL COMPLAINTS COMMITTEE (POSH ACT, 2013)"
        procedural_notes.extend([
            "7-Day Notice (POSH Rule 7(2)): ICC must send a copy of the complaint to the respondent within 7 working days.",
            "10-Day Reply (POSH Rule 7(3)): Respondent must file reply with list of documents/witnesses within 10 working days.",
            "90-Day Inquiry (POSH Sec. 11(4)): ICC must complete the inquiry within 90 days.",
            "10-Day Report (POSH Sec. 13(1)): ICC must submit inquiry report to Employer/DO within 10 days of completion.",
            "60-Day Employer Action (POSH Sec. 13(4)): Employer must act on recommendations within 60 days.",
            "Strict Confidentiality (POSH Sec. 16): Identity of aggrieved woman, respondent, and witnesses must NOT be published.",
        ])
        draft_text = (
            f"=== {title} ===\n"
            f"Reference ID: {complaint_id} | Status: {status} | Language: {language}\n"
            f"Complainant: {informant} | Workplace/Location: {location}\n"
            f"BSA Sec. 63(4)(c) Audio Hash (SHA-256): {bsa_hash}\n"
            f"7-Day Respondent Notice Due: {sla_summary['posh_7d_respondent_notice_due']}\n"
            f"90-Day Inquiry Completion Due: {sla_summary['posh_90d_inquiry_completion_due']}\n\n"
            f"CONFIDENTIAL COMPLAINT NARRATIVE (SEC. 9):\n{narrative}\n\n"
            f"STATUTORY TIMELINES (7d / 10d / 90d / 10d / 60d):\n- "
            + "\n- ".join(procedural_notes)
        )

    else:  # RAGGING
        title = "URGENT ANTI-RAGGING COMPLAINT & 24-HOUR FIR INTIMATION (UGC REGULATIONS, 2009)"
        procedural_notes.extend([
            "24-Hour Mandatory FIR (UGC Reg. 6.3 & 7): Head of Institution must file an FIR with local police within 24 hours of receipt.",
            "24-Hour Anti-Ragging Squad Probe: Immediate on-the-spot enquiry and preservation of hostel/campus evidence.",
            "7-Day Anti-Ragging Committee (ARC) Action: Formal disciplinary proceedings and victim protection measures.",
        ])
        draft_text = (
            f"=== {title} ===\n"
            f"Reference ID: {complaint_id} | Status: {status} | Language: {language}\n"
            f"Complainant: {informant} | Institution/Hostel: {location}\n"
            f"BSA Sec. 63(4)(c) Audio Hash (SHA-256): {bsa_hash}\n"
            f"24-Hour Police FIR Deadline (UTC): {sla_summary['ragging_24h_fir_due']}\n\n"
            f"INCIDENT REPORT:\n{narrative}\n\n"
            f"UGC ANTI-RAGGING MANDATES:\n- " + "\n- ".join(procedural_notes)
        )

    return {
        "statutory_track": statutory_track,
        "title": title,
        "statute": track_cfg["statute"],
        "sections": list(track_cfg["sections"]),
        "draft_text": draft_text,
        "procedural_notes": procedural_notes,
        "sla_summary": sla_summary,
    }
