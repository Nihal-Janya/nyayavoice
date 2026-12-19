"""Durable Inngest workflow definitions for NyayaVoice statutory SLA timers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any

import inngest

import backend.database as _db
from backend.inngest_client import (
    EVENT_COMPLAINT_CREATED,
    EVENT_COMPLAINT_RESOLVED,
    EVENT_COMPLAINT_SIGNED,
    EVENT_OFFICER_REFUSED,
    inngest_client,
)


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _append_workflow_audit(
    db: Any,
    *,
    complaint_id: str,
    actor: str,
    action: str,
    from_status: str | None,
    to_status: str | None,
    details: dict[str, Any],
) -> None:
    db.add(
        _db.AuditLog(
            complaint_id=complaint_id,
            timestamp=_utcnow_naive(),
            actor=actor,
            action=action,
            from_status=from_status,
            to_status=to_status,
            details_json=json.dumps(details, default=str),
        )
    )


async def _expire_unsigned_efir(complaint_id: str) -> dict[str, Any]:
    """Mark an unsigned BNSS e-FIR as SIGNATURE_EXPIRED if still DRAFT_UNSIGNED."""
    db = _db.SessionLocal()
    try:
        complaint = db.query(_db.Complaint).filter(_db.Complaint.id == complaint_id).first()
        if complaint is None:
            return {"updated": False, "reason": "not_found", "complaint_id": complaint_id}
        if complaint.status != "DRAFT_UNSIGNED":
            return {
                "updated": False,
                "reason": "status_changed",
                "status": complaint.status,
                "complaint_id": complaint_id,
            }
        prev_status = complaint.status
        complaint.status = "SIGNATURE_EXPIRED"
        complaint.updated_at = _utcnow_naive()
        _append_workflow_audit(
            db,
            complaint_id=complaint_id,
            actor="inngest_sla_workflow",
            action="SLA_AUTO_TRANSITION",
            from_status=prev_status,
            to_status="SIGNATURE_EXPIRED",
            details={
                "reason": "BNSS Sec. 173(1)(ii): 72-hour informant signature window expired (Inngest durable timer)."
            },
        )
        db.commit()
        return {"updated": True, "status": "SIGNATURE_EXPIRED", "complaint_id": complaint_id}
    finally:
        db.close()


async def _escalate_if_status(
    complaint_id: str,
    expected_status: str,
    reason: str,
) -> dict[str, Any]:
    """Escalate a complaint to ESCALATED_L2 if it is still in expected_status."""
    db = _db.SessionLocal()
    try:
        complaint = db.query(_db.Complaint).filter(_db.Complaint.id == complaint_id).first()
        if complaint is None:
            return {"updated": False, "reason": "not_found", "complaint_id": complaint_id}
        if complaint.status != expected_status:
            return {
                "updated": False,
                "reason": "status_changed",
                "status": complaint.status,
                "complaint_id": complaint_id,
            }
        prev_status = complaint.status
        complaint.status = "ESCALATED_L2"
        complaint.updated_at = _utcnow_naive()
        _append_workflow_audit(
            db,
            complaint_id=complaint_id,
            actor="inngest_sla_workflow",
            action="SLA_AUTO_TRANSITION",
            from_status=prev_status,
            to_status="ESCALATED_L2",
            details={"reason": reason},
        )
        db.commit()
        return {"updated": True, "status": "ESCALATED_L2", "complaint_id": complaint_id}
    finally:
        db.close()


async def _log_posh_notice_milestone(complaint_id: str) -> dict[str, Any]:
    """Record the POSH Rule 7(2) 7-day respondent notice milestone in AuditLog."""
    db = _db.SessionLocal()
    try:
        complaint = db.query(_db.Complaint).filter(_db.Complaint.id == complaint_id).first()
        if complaint is None:
            return {"logged": False, "reason": "not_found", "complaint_id": complaint_id}
        _append_workflow_audit(
            db,
            complaint_id=complaint_id,
            actor="inngest_sla_workflow",
            action="POSH_7D_NOTICE_MILESTONE",
            from_status=complaint.status,
            to_status=complaint.status,
            details={
                "milestone": "posh_7d_respondent_notice_due",
                "statute": "POSH Act 2013 Rule 7(2)",
                "message": "7-day ICC respondent notice milestone reminder logged.",
            },
        )
        db.commit()
        return {"logged": True, "complaint_id": complaint_id}
    finally:
        db.close()


async def _record_sp_dispatch(complaint_id: str, actor: str, reason: str) -> dict[str, Any]:
    """Durably record an SP escalation dossier dispatch under BNSS Sec. 173(4)."""
    db = _db.SessionLocal()
    try:
        complaint = db.query(_db.Complaint).filter(_db.Complaint.id == complaint_id).first()
        if complaint is None:
            return {"dispatched": False, "reason": "not_found", "complaint_id": complaint_id}
        _append_workflow_audit(
            db,
            complaint_id=complaint_id,
            actor="inngest_sp_dispatch",
            action="SP_DOSSIER_DISPATCHED",
            from_status=complaint.status,
            to_status=complaint.status,
            details={
                "statute": "BNSS Sec. 173(4)",
                "trigger_actor": actor,
                "reason": reason,
                "message": "Escalation dossier queued for Superintendent of Police review.",
            },
        )
        db.commit()
        return {"dispatched": True, "complaint_id": complaint_id}
    finally:
        db.close()


@inngest_client.create_function(
    fn_id="bnss-efir-sla-workflow",
    name="BNSS e-FIR 72h Signature & 24h Action SLA",
    trigger=inngest.TriggerEvent(event=EVENT_COMPLAINT_CREATED),
)
async def bnss_efir_sla_workflow(ctx: inngest.Context) -> dict[str, Any]:
    """Enforce BNSS Sec. 173(1)(ii) 72h signature window and 24h action SLA."""
    data = ctx.event.data or {}
    if data.get("statutory_track") != "BNSS_EFIR" or data.get("status") != "DRAFT_UNSIGNED":
        return {"skipped": True, "reason": "not_unsigned_bnss_efir"}

    complaint_id = str(data.get("complaint_id", ""))
    demo_fast_mode = bool(data.get("demo_fast_mode", False))

    signed_event = await ctx.step.wait_for_event(
        "wait-efir-72h-signature",
        event=EVENT_COMPLAINT_SIGNED,
        if_exp="event.data.complaint_id == async.data.complaint_id",
        timeout=timedelta(seconds=30) if demo_fast_mode else timedelta(hours=72),
    )

    if signed_event is None:
        return await ctx.step.run("expire-unsigned-efir", _expire_unsigned_efir, complaint_id)

    resolved_event = await ctx.step.wait_for_event(
        "wait-efir-24h-action",
        event=EVENT_COMPLAINT_RESOLVED,
        if_exp="event.data.complaint_id == async.data.complaint_id",
        timeout=timedelta(seconds=30) if demo_fast_mode else timedelta(hours=24),
    )

    if resolved_event is None:
        return await ctx.step.run(
            "escalate-efir-l2",
            _escalate_if_status,
            complaint_id,
            "REGISTERED",
            "BNSS Sec. 173(1): 24-hour Zero FIR action SLA breached (Inngest durable timer).",
        )

    return {"completed": True, "complaint_id": complaint_id, "outcome": "resolved"}


@inngest_client.create_function(
    fn_id="ragging-24h-sla-workflow",
    name="UGC Anti-Ragging 24h Mandatory FIR SLA",
    trigger=inngest.TriggerEvent(event=EVENT_COMPLAINT_CREATED),
)
async def ragging_24h_sla_workflow(ctx: inngest.Context) -> dict[str, Any]:
    """Enforce UGC Anti-Ragging Reg. 6.3/7 mandatory 24-hour FIR SLA."""
    data = ctx.event.data or {}
    if data.get("statutory_track") != "RAGGING":
        return {"skipped": True, "reason": "not_ragging_track"}

    complaint_id = str(data.get("complaint_id", ""))
    demo_fast_mode = bool(data.get("demo_fast_mode", False))

    resolved_event = await ctx.step.wait_for_event(
        "wait-ragging-24h-fir",
        event=EVENT_COMPLAINT_RESOLVED,
        if_exp="event.data.complaint_id == async.data.complaint_id",
        timeout=timedelta(seconds=30) if demo_fast_mode else timedelta(hours=24),
    )

    if resolved_event is None:
        return await ctx.step.run(
            "escalate-ragging-l2",
            _escalate_if_status,
            complaint_id,
            "REGISTERED",
            "UGC Anti-Ragging Reg. 6.3/7: 24-hour mandatory FIR SLA breached (Inngest durable timer).",
        )

    return {"completed": True, "complaint_id": complaint_id, "outcome": "resolved"}


@inngest_client.create_function(
    fn_id="posh-sla-workflow",
    name="POSH Act 2013 7d Notice & 90d Inquiry SLA",
    trigger=inngest.TriggerEvent(event=EVENT_COMPLAINT_CREATED),
)
async def posh_sla_workflow(ctx: inngest.Context) -> dict[str, Any]:
    """Track POSH Rule 7(2) 7-day notice milestone and Sec. 11(4) 90-day inquiry cap."""
    data = ctx.event.data or {}
    if data.get("statutory_track") != "POSH":
        return {"skipped": True, "reason": "not_posh_track"}

    complaint_id = str(data.get("complaint_id", ""))
    demo_fast_mode = bool(data.get("demo_fast_mode", False))

    await ctx.step.sleep(
        "wait-posh-7d-notice",
        timedelta(seconds=10) if demo_fast_mode else timedelta(days=7),
    )
    await ctx.step.run("log-posh-7d-notice-milestone", _log_posh_notice_milestone, complaint_id)

    resolved_event = await ctx.step.wait_for_event(
        "wait-posh-90d-inquiry",
        event=EVENT_COMPLAINT_RESOLVED,
        if_exp="event.data.complaint_id == async.data.complaint_id",
        timeout=timedelta(seconds=30) if demo_fast_mode else timedelta(days=90),
    )

    if resolved_event is None:
        return await ctx.step.run(
            "escalate-posh-l2",
            _escalate_if_status,
            complaint_id,
            "REGISTERED",
            "POSH Act 2013 Sec. 11(4): 90-day ICC inquiry SLA breached (Inngest durable timer).",
        )

    return {"completed": True, "complaint_id": complaint_id, "outcome": "resolved"}


@inngest_client.create_function(
    fn_id="officer-refusal-sp-workflow",
    name="BNSS Sec. 173(4) SP Escalation Dossier Dispatch",
    trigger=inngest.TriggerEvent(event=EVENT_OFFICER_REFUSED),
)
async def officer_refusal_sp_workflow(ctx: inngest.Context) -> dict[str, Any]:
    """Durably record SP escalation dossier dispatch after officer refusal."""
    data = ctx.event.data or {}
    complaint_id = str(data.get("complaint_id", ""))
    actor = str(data.get("actor", "officer"))
    reason = str(data.get("reason", "Officer refused to record FIR"))

    return await ctx.step.run(
        "dispatch-sp-dossier",
        _record_sp_dispatch,
        complaint_id,
        actor,
        reason,
    )


WORKFLOW_FUNCTIONS = [
    bnss_efir_sla_workflow,
    ragging_24h_sla_workflow,
    posh_sla_workflow,
    officer_refusal_sp_workflow,
]
