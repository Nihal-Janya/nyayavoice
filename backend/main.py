"""FastAPI application and 8 REST endpoints for NyayaVoice."""

from __future__ import annotations

import json
import logging
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.asr_engine import (
    SUPPORTED_LANGUAGES,
    is_mock_asr_enabled,
    preload_asr_model,
    transcribe_and_translate,
)
from backend.bsa_forensics import (
    get_sealed_audio_path,
    persist_sealed_audio,
    seal_audio,
    verify_audio_file,
)
from backend.classifier import classify_complaint
from backend.database import AuditLog, Complaint, SessionLocal, get_db, init_db
from backend.inngest_client import (
    EVENT_COMPLAINT_CREATED,
    EVENT_COMPLAINT_RESOLVED,
    EVENT_COMPLAINT_SIGNED,
    EVENT_OFFICER_REFUSED,
    emit_workflow_event,
    inngest_client,
)
from backend.legal_rules import (
    compute_sla_deadlines,
    evaluate_sla_status,
    generate_legal_draft,
    get_initial_status,
    sign_efir,
    validate_transition,
)
from backend.pii_masker import mask_pii
from backend.schemas import (
    AuditLogEntry,
    ComplaintActionResponse,
    ComplaintCreateResponse,
    ComplaintDetailResponse,
    ComplaintListResponse,
    ComplaintStatus,
    ComplaintSummary,
    ForensicCertificateResponse,
    HealthResponse,
    PublicCaseStatusResponse,
    SignComplaintRequest,
    SLATickRequest,
    SLATickResponse,
    SLATickTransition,
    StatutoryTrack,
    TransitionRequest,
)
from backend.workflows import WORKFLOW_FUNCTIONS

logger = logging.getLogger(__name__)


def _verify_authority_header(
    x_authority_passcode: Optional[str] = Header(default=None, alias="X-Authority-Passcode"),
) -> None:
    """Optionally enforce X-Authority-Passcode when REQUIRE_AUTHORITY_AUTH=1."""
    if os.getenv("REQUIRE_AUTHORITY_AUTH", "0").strip() != "1":
        return
    expected = os.getenv("AUTHORITY_PASSCODE", "auth@3241")
    if not x_authority_passcode or not secrets.compare_digest(x_authority_passcode.strip(), expected):
        raise HTTPException(status_code=401, detail="Invalid or missing authority passcode.")


def _to_aware_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _now_aware_utc() -> datetime:
    return datetime.now(timezone.utc)


def _json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _complaint_to_summary(c: Complaint) -> ComplaintSummary:
    return ComplaintSummary(
        id=c.id,
        created_at=c.created_at,
        updated_at=c.updated_at,
        detected_language=c.detected_language,
        statutory_track=StatutoryTrack(c.statutory_track),
        status=ComplaintStatus(c.status),
        masked_text=c.masked_text,
        classification_confidence=c.classification_confidence,
        audio_sha256=c.audio_sha256,
        signature_deadline_at=c.signature_deadline_at,
        sla_deadline_at=c.sla_deadline_at,
        simulated_hours_elapsed=c.simulated_hours_elapsed,
    )


def _append_audit_log(
    db: Session,
    complaint_id: str,
    actor: str,
    action: str,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        complaint_id=complaint_id,
        timestamp=_to_naive_utc(_now_aware_utc()),
        actor=actor,
        action=action,
        from_status=from_status,
        to_status=to_status,
        details_json=json.dumps(details or {}, default=str),
    )
    db.add(entry)
    return entry


def _seed_demo_complaints() -> None:
    """Seed 3 demo complaints (BNSS_EFIR, POSH, RAGGING) if database is empty."""
    db = SessionLocal()
    try:
        if db.query(Complaint).count() > 0:
            return
        samples = [
            {
                "id": "NV-DEMO-BNSS-001",
                "language": "hi",
                "text": "My mobile phone and wallet were snatched near Majestic bus stand last night by two men on a bike.",
                "informant_name": "Ramesh Kumar",
                "is_woman_victim": False,
                "source_device": "android-kiosk-01",
                "track": "BNSS_EFIR",
            },
            {
                "id": "NV-DEMO-POSH-002",
                "language": "en",
                "text": "My team manager has been sending unwelcome sexual messages and threatening my appraisal if I refuse.",
                "informant_name": "Anonymous Employee",
                "is_woman_victim": True,
                "source_device": "web-portal",
                "track": "POSH",
            },
            {
                "id": "NV-DEMO-RAGGING-003",
                "language": "kn",
                "text": "Senior hostel students forced first-year students to stand outside all night and verbally abused us.",
                "informant_name": "First Year Student",
                "is_woman_victim": False,
                "source_device": "campus-helpline",
                "track": "RAGGING",
            },
        ]
        now_utc = _now_aware_utc()
        for sample in samples:
            cls_res = classify_complaint(sample["text"], language=sample["language"])
            track = sample["track"]
            pii_res = mask_pii(sample["text"], track=track)
            init_status = get_initial_status(track, is_efir_signed=False)
            deadlines = compute_sla_deadlines(track, created_at=now_utc, status=init_status)
            draft_res = generate_legal_draft(
                track,
                {
                    "complaint_id": sample["id"],
                    "masked_text": pii_res.masked_text,
                    "language": sample["language"],
                    "status": init_status,
                    "informant_alias": sample["informant_name"],
                    "woman_officer_required": cls_res.woman_officer_required or sample["is_woman_victim"],
                    "prelim_enquiry_eligible": cls_res.prelim_enquiry_eligible,
                    "bsa_sha256": "TEXT_ONLY_INTAKE",
                    "created_at": now_utc,
                },
            )
            complaint = Complaint(
                id=sample["id"],
                created_at=_to_naive_utc(now_utc),
                updated_at=_to_naive_utc(now_utc),
                language=sample["language"],
                detected_language=sample["language"],
                raw_transcript=sample["text"],
                translated_text=sample["text"],
                masked_text=pii_res.masked_text,
                pii_entities_json=json.dumps(pii_res.findings),
                statutory_track=track,
                status=init_status,
                classification_confidence=cls_res.confidence,
                classification_reason=cls_res.reasoning,
                matched_sections_json=json.dumps(cls_res.applicable_sections),
                matched_statutes_json=json.dumps(
                    list(getattr(cls_res, "matched_statute_details", None) or [])
                ),
                translation_provider="demo-seed",
                legal_draft=draft_res.get("draft_text", ""),
                is_woman_victim=sample["is_woman_victim"],
                informant_name=sample["informant_name"],
                source_device=sample["source_device"],
                signature_deadline_at=_to_naive_utc(deadlines.get("signature_due_at")),
                sla_deadline_at=_to_naive_utc(deadlines.get("sla_due_at")),
                simulated_hours_elapsed=0.0,
            )
            db.add(complaint)
            _append_audit_log(
                db,
                complaint_id=sample["id"],
                actor="system_seeder",
                action="DEMO_SEEDED",
                from_status=None,
                to_status=init_status,
                details={"track": track, "sections": cls_res.applicable_sections},
            )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_db()
    _seed_demo_complaints()
    try:
        from backend.vector_store import get_vector_store

        get_vector_store()
    except Exception as exc:
        logger.warning("Legal vector store warm-up skipped: %s", exc)
    if not is_mock_asr_enabled():
        preload_asr_model()
    yield


app = FastAPI(
    title="NyayaVoice API",
    description="Constitution to Code — Multilingual Voice Complaint & Escalation Simulator",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    import inngest.fast_api

    inngest.fast_api.serve(app, inngest_client, WORKFLOW_FUNCTIONS)
except Exception as exc:
    logger.warning("Inngest FastAPI serve mount skipped: %s", exc)


# 1. Health & Config
@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        mock_asr=is_mock_asr_enabled(),
        db_ok=db_ok,
        supported_languages=SUPPORTED_LANGUAGES,
        statutory_tracks=list(StatutoryTrack),
        complaint_statuses=list(ComplaintStatus),
    )


# 2. Voice / Text Complaint Intake
@app.post("/api/complaints", response_model=ComplaintCreateResponse, status_code=201, tags=["complaints"])
async def create_complaint(
    audio: Optional[UploadFile] = File(default=None),
    text_input: Optional[str] = Form(default=None, alias="text"),
    language: str = Form(default="auto"),
    source_device: str = Form(default="web-mic"),
    informant_name: Optional[str] = Form(default=None),
    is_woman_victim: bool = Form(default=False),
    is_efir_signed: bool = Form(default=False),
    demo_fast_mode: bool = Form(default=False),
    track_override: Optional[StatutoryTrack] = Form(default=None),
    db: Session = Depends(get_db),
) -> ComplaintCreateResponse:
    complaint_id = f"NV-{uuid.uuid4().hex[:10].upper()}"
    audio_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    mime_type: Optional[str] = None
    bsa_cert_dict: Optional[Dict[str, Any]] = None
    audio_sha256: Optional[str] = None

    if audio is not None:
        audio_bytes = await audio.read()
        filename = audio.filename or "upload.wav"
        mime_type = audio.content_type or "audio/wav"
        if not audio_bytes and not (text_input and text_input.strip()):
            raise HTTPException(status_code=400, detail="Uploaded audio file is empty and no text was provided.")
        if audio_bytes:
            cert = seal_audio(
                audio_bytes=audio_bytes,
                filename=filename,
                mime_type=mime_type,
                device_metadata={"source_device": source_device, "language_hint": language},
            )
            bsa_cert_dict = cert.to_dict()
            audio_sha256 = cert.sha256_hash
            persist_sealed_audio(complaint_id, audio_bytes)

    if audio_bytes is None and (text_input is None or not text_input.strip()):
        raise HTTPException(status_code=400, detail="Provide either an audio file or non-empty complaint text.")

    asr_res = transcribe_and_translate(
        audio_bytes=audio_bytes,
        language=None if language == "auto" else language,
        filename=filename,
        text_hint=text_input,
    )
    raw_transcript = asr_res.transcript_native or (text_input or "")
    translated_text = asr_res.transcript_en or raw_transcript
    detected_language = asr_res.detected_language or (language if language != "auto" else "en")
    translation_provider = getattr(asr_res, "translation_provider", None) or (
        "mock-translator" if asr_res.is_mock else "whisper-local"
    )

    cls_res = classify_complaint(
        f"{translated_text}\n{raw_transcript}",
        language=detected_language,
        metadata={"is_woman_victim": is_woman_victim, "source_device": source_device},
    )
    track = track_override.value if track_override is not None else cls_res.statutory_track
    matched_statutes = list(getattr(cls_res, "matched_statute_details", None) or [])

    pii_res = mask_pii(translated_text, track=track)
    now_utc = _now_aware_utc()
    initial_status = get_initial_status(track, is_efir_signed=is_efir_signed)
    deadlines = compute_sla_deadlines(track, created_at=now_utc, status=initial_status)

    draft_res = generate_legal_draft(
        track,
        {
            "complaint_id": complaint_id,
            "masked_text": pii_res.masked_text,
            "language": detected_language,
            "status": initial_status,
            "informant_alias": informant_name or "Informant (Identity Protected)",
            "woman_officer_required": cls_res.woman_officer_required or is_woman_victim,
            "prelim_enquiry_eligible": cls_res.prelim_enquiry_eligible,
            "bsa_sha256": audio_sha256 or "TEXT_ONLY_INTAKE",
            "created_at": now_utc,
        },
    )

    signed_at_dt = now_utc if (initial_status == ComplaintStatus.REGISTERED.value and is_efir_signed) else None
    complaint = Complaint(
        id=complaint_id,
        created_at=_to_naive_utc(now_utc),
        updated_at=_to_naive_utc(now_utc),
        language=language,
        detected_language=detected_language,
        raw_transcript=raw_transcript,
        translated_text=translated_text,
        masked_text=pii_res.masked_text,
        pii_entities_json=json.dumps(pii_res.findings),
        statutory_track=track,
        status=initial_status,
        classification_confidence=cls_res.confidence,
        classification_reason=cls_res.reasoning,
        matched_sections_json=json.dumps(cls_res.applicable_sections),
        matched_statutes_json=json.dumps(matched_statutes),
        translation_provider=translation_provider,
        legal_draft=draft_res.get("draft_text", ""),
        is_woman_victim=is_woman_victim or cls_res.woman_officer_required,
        informant_name=informant_name,
        source_device=source_device,
        audio_sha256=audio_sha256,
        bsa_certificate_json=json.dumps(bsa_cert_dict) if bsa_cert_dict else None,
        signature_deadline_at=_to_naive_utc(deadlines.get("signature_due_at")),
        signed_at=_to_naive_utc(signed_at_dt),
        sla_deadline_at=_to_naive_utc(deadlines.get("sla_due_at")),
        simulated_hours_elapsed=0.0,
    )
    db.add(complaint)
    _append_audit_log(
        db,
        complaint_id=complaint_id,
        actor=informant_name or "citizen",
        action="COMPLAINT_CREATED",
        from_status=None,
        to_status=initial_status,
        details={
            "track": track,
            "detected_language": detected_language,
            "mock_asr": asr_res.is_mock,
            "audio_sha256": audio_sha256,
            "redaction_count": pii_res.redaction_count,
            "translation_provider": translation_provider,
        },
    )
    db.commit()

    workflow_event_id = emit_workflow_event(
        EVENT_COMPLAINT_CREATED,
        {
            "complaint_id": complaint_id,
            "statutory_track": track,
            "status": initial_status,
            "created_at_iso": now_utc.isoformat(),
            "demo_fast_mode": demo_fast_mode,
        },
    )
    if workflow_event_id:
        complaint.workflow_event_id = workflow_event_id
        db.commit()

    db.refresh(complaint)

    return ComplaintCreateResponse(
        complaint=_complaint_to_summary(complaint),
        raw_transcript=raw_transcript,
        translated_text=translated_text,
        masked_text=pii_res.masked_text,
        pii_entities=pii_res.findings,
        matched_sections=cls_res.applicable_sections,
        matched_statutes=matched_statutes,
        translation_provider=complaint.translation_provider,
        workflow_event_id=complaint.workflow_event_id,
        classification_reason=cls_res.reasoning,
        legal_draft=complaint.legal_draft,
        is_woman_victim=complaint.is_woman_victim,
        bsa_certificate=bsa_cert_dict,
    )


# 3. List Complaints
@app.get(
    "/api/complaints",
    response_model=ComplaintListResponse,
    tags=["complaints"],
    dependencies=[Depends(_verify_authority_header)],
)
def list_complaints(
    track: Optional[StatutoryTrack] = Query(default=None),
    status: Optional[ComplaintStatus] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ComplaintListResponse:
    query = db.query(Complaint)
    if track is not None:
        query = query.filter(Complaint.statutory_track == track.value)
    if status is not None:
        query = query.filter(Complaint.status == status.value)

    total = query.count()
    rows = query.order_by(Complaint.created_at.desc()).offset(offset).limit(limit).all()
    return ComplaintListResponse(total=total, items=[_complaint_to_summary(r) for r in rows])


# 3b. Privacy-Safe Citizen Status Lookup (Zero Transcript / Zero PII)
@app.get(
    "/api/complaints/{complaint_id}/public-status",
    response_model=PublicCaseStatusResponse,
    tags=["complaints"],
)
def get_public_case_status(complaint_id: str, db: Session = Depends(get_db)) -> PublicCaseStatusResponse:
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail=f"Complaint {complaint_id} not found.")

    return PublicCaseStatusResponse(
        id=c.id,
        created_at=c.created_at,
        statutory_track=StatutoryTrack(c.statutory_track),
        status=ComplaintStatus(c.status),
        signature_deadline_at=c.signature_deadline_at,
        sla_deadline_at=c.sla_deadline_at,
        simulated_hours_elapsed=c.simulated_hours_elapsed,
    )


# 4. Get Complaint Detail + Audit Logs
@app.get(
    "/api/complaints/{complaint_id}",
    response_model=ComplaintDetailResponse,
    tags=["complaints"],
    dependencies=[Depends(_verify_authority_header)],
)
def get_complaint(complaint_id: str, db: Session = Depends(get_db)) -> ComplaintDetailResponse:
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail=f"Complaint {complaint_id} not found.")

    audit_entries = [
        AuditLogEntry(
            id=log.id,
            complaint_id=log.complaint_id,
            timestamp=log.timestamp,
            actor=log.actor,
            action=log.action,
            from_status=log.from_status,
            to_status=log.to_status,
            details=_json_loads(log.details_json, {}),
        )
        for log in c.audit_logs
    ]

    return ComplaintDetailResponse(
        complaint=_complaint_to_summary(c),
        language=c.language,
        raw_transcript=c.raw_transcript,
        translated_text=c.translated_text,
        pii_entities=_json_loads(c.pii_entities_json, []),
        matched_sections=_json_loads(c.matched_sections_json, []),
        matched_statutes=_json_loads(c.matched_statutes_json, []),
        translation_provider=c.translation_provider,
        workflow_event_id=c.workflow_event_id,
        classification_reason=c.classification_reason,
        legal_draft=c.legal_draft,
        is_woman_victim=c.is_woman_victim,
        informant_name=c.informant_name,
        source_device=c.source_device,
        signed_at=c.signed_at,
        bsa_certificate=_json_loads(c.bsa_certificate_json, None),
        audit_logs=audit_entries,
    )


# 5. Sign e-FIR (72h BNSS Sec. 173 window)
@app.post("/api/complaints/{complaint_id}/sign", response_model=ComplaintActionResponse, tags=["complaints"])
def sign_complaint(
    complaint_id: str,
    payload: Optional[SignComplaintRequest] = None,
    db: Session = Depends(get_db),
) -> ComplaintActionResponse:
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail=f"Complaint {complaint_id} not found.")

    body = payload or SignComplaintRequest()
    created_aware = _to_aware_utc(c.created_at)
    assert created_aware is not None
    sim_now = created_aware + timedelta(hours=c.simulated_hours_elapsed)
    if _now_aware_utc() > sim_now and c.simulated_hours_elapsed == 0.0:
        sim_now = _now_aware_utc()

    res = sign_efir(
        current_status=c.status,
        created_at=created_aware,
        signed_at=sim_now,
        signature_due_at=_to_aware_utc(c.signature_deadline_at),
    )

    prev_status = ComplaintStatus(c.status)
    new_status = ComplaintStatus(res["new_status"])
    c.status = new_status.value
    c.updated_at = _to_naive_utc(_now_aware_utc())

    if res["success"]:
        c.signed_at = _to_naive_utc(_to_aware_utc(res["signed_at"]) or sim_now)
        if body.informant_name:
            c.informant_name = body.informant_name
        deadlines = compute_sla_deadlines(c.statutory_track, created_at=sim_now, status=new_status.value)
        c.sla_deadline_at = _to_naive_utc(deadlines.get("sla_due_at"))
        action_name = "EFIR_SIGNED"
    else:
        action_name = "EFIR_SIGNATURE_FAILED"

    _append_audit_log(
        db,
        complaint_id=c.id,
        actor=body.informant_name or c.informant_name or "informant",
        action=action_name,
        from_status=prev_status.value,
        to_status=new_status.value,
        details={"signature_method": body.signature_method, "reason": res["reason"]},
    )
    db.commit()
    db.refresh(c)

    if not res["success"]:
        raise HTTPException(status_code=409, detail=res["reason"])

    emit_workflow_event(
        EVENT_COMPLAINT_SIGNED,
        {
            "complaint_id": c.id,
            "signed_at_iso": (_to_aware_utc(c.signed_at) or sim_now).isoformat(),
        },
    )

    return ComplaintActionResponse(
        id=c.id,
        previous_status=prev_status,
        status=new_status,
        action=action_name,
        message=res["reason"],
        updated_at=c.updated_at,
        sla_deadline_at=c.sla_deadline_at,
        signed_at=c.signed_at,
    )


# 6. Statutory Transition (Prelim Enquiry 14D / Escalate L2 / Escalate SP / Resolve)
@app.post(
    "/api/complaints/{complaint_id}/transition",
    response_model=ComplaintActionResponse,
    tags=["complaints"],
    dependencies=[Depends(_verify_authority_header)],
)
def transition_complaint(
    complaint_id: str,
    payload: TransitionRequest,
    db: Session = Depends(get_db),
) -> ComplaintActionResponse:
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail=f"Complaint {complaint_id} not found.")

    allowed, reason = validate_transition(
        c.statutory_track,
        c.status,
        payload.target_status.value,
        dsp_approved=payload.dsp_approved,
        officer_refused=payload.officer_refused,
        signature_provided=(c.signed_at is not None),
    )
    if not allowed:
        raise HTTPException(status_code=400, detail=reason)

    prev_status = ComplaintStatus(c.status)
    now_utc = _now_aware_utc()
    created_aware = _to_aware_utc(c.created_at)
    assert created_aware is not None
    sim_now = created_aware + timedelta(hours=c.simulated_hours_elapsed)
    if now_utc > sim_now and c.simulated_hours_elapsed == 0.0:
        sim_now = now_utc

    c.status = payload.target_status.value
    c.updated_at = _to_naive_utc(now_utc)

    if payload.target_status.value != prev_status.value:
        deadlines = compute_sla_deadlines(c.statutory_track, created_at=sim_now, status=c.status)
        if deadlines.get("prelim_enquiry_due_at") and c.status == ComplaintStatus.PRELIM_ENQUIRY_14D.value:
            c.sla_deadline_at = _to_naive_utc(deadlines["prelim_enquiry_due_at"])
        elif deadlines.get("sla_due_at"):
            c.sla_deadline_at = _to_naive_utc(deadlines["sla_due_at"])

    _append_audit_log(
        db,
        complaint_id=c.id,
        actor=payload.actor,
        action="STATUS_TRANSITION",
        from_status=prev_status.value,
        to_status=c.status,
        details={
            "reason": payload.reason,
            "dsp_approved": payload.dsp_approved,
            "officer_refused": payload.officer_refused,
        },
    )
    db.commit()
    db.refresh(c)

    if payload.officer_refused or c.status == ComplaintStatus.ESCALATED_SP.value:
        emit_workflow_event(
            EVENT_OFFICER_REFUSED,
            {
                "complaint_id": c.id,
                "actor": payload.actor,
                "reason": payload.reason,
            },
        )
    if c.status == ComplaintStatus.RESOLVED.value:
        emit_workflow_event(
            EVENT_COMPLAINT_RESOLVED,
            {
                "complaint_id": c.id,
                "resolved_at_iso": now_utc.isoformat(),
                "target_status": c.status,
            },
        )

    return ComplaintActionResponse(
        id=c.id,
        previous_status=prev_status,
        status=ComplaintStatus(c.status),
        action="STATUS_TRANSITION",
        message=reason,
        updated_at=c.updated_at,
        sla_deadline_at=c.sla_deadline_at,
        signed_at=c.signed_at,
    )


# 7. SLA Check / Time-Tick Simulator
@app.post(
    "/api/sla/tick",
    response_model=SLATickResponse,
    tags=["sla"],
    dependencies=[Depends(_verify_authority_header)],
)
def sla_tick(
    payload: Optional[SLATickRequest] = None,
    db: Session = Depends(get_db),
) -> SLATickResponse:
    req = payload or SLATickRequest()
    query = db.query(Complaint).filter(
        Complaint.status.notin_(
            [ComplaintStatus.RESOLVED.value, ComplaintStatus.SIGNATURE_EXPIRED.value]
        )
    )
    if req.complaint_id:
        query = query.filter(Complaint.id == req.complaint_id)

    complaints = query.all()
    transitions: List[SLATickTransition] = []

    for c in complaints:
        c.simulated_hours_elapsed += req.hours_elapsed
        created_aware = _to_aware_utc(c.created_at)
        assert created_aware is not None
        sim_now = created_aware + timedelta(hours=c.simulated_hours_elapsed)
        if req.hours_elapsed == 0.0 and c.simulated_hours_elapsed == 0.0:
            sim_now = _now_aware_utc()

        sla_res = evaluate_sla_status(
            statutory_track=c.statutory_track,
            current_status=c.status,
            created_at=created_aware,
            now=sim_now,
            signature_due_at=_to_aware_utc(c.signature_deadline_at),
            prelim_enquiry_due_at=_to_aware_utc(c.sla_deadline_at)
            if c.status == ComplaintStatus.PRELIM_ENQUIRY_14D.value
            else None,
            sla_due_at=_to_aware_utc(c.sla_deadline_at),
        )
        recommended = sla_res.get("recommended_status", c.status)
        if recommended != c.status:
            prev = ComplaintStatus(c.status)
            nxt = ComplaintStatus(recommended)
            c.status = nxt.value
            c.updated_at = _to_naive_utc(_now_aware_utc())
            _append_audit_log(
                db,
                complaint_id=c.id,
                actor="sla_monitor",
                action="SLA_AUTO_TRANSITION",
                from_status=prev.value,
                to_status=nxt.value,
                details={
                    "simulated_hours_elapsed": c.simulated_hours_elapsed,
                    "reason": sla_res.get("reason", "SLA threshold reached"),
                },
            )
            transitions.append(
                SLATickTransition(
                    complaint_id=c.id,
                    from_status=prev,
                    to_status=nxt,
                    reason=sla_res.get("reason", "SLA threshold reached"),
                )
            )

    db.commit()
    return SLATickResponse(
        checked_count=len(complaints),
        hours_added=req.hours_elapsed,
        transitions=transitions,
    )


# 8. BSA Sec. 63(4)(c) Forensic Certificate & Verification
@app.get(
    "/api/complaints/{complaint_id}/forensics",
    response_model=ForensicCertificateResponse,
    tags=["forensics"],
    dependencies=[Depends(_verify_authority_header)],
)
def get_forensic_certificate(
    complaint_id: str,
    expected_hash: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> ForensicCertificateResponse:
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail=f"Complaint {complaint_id} not found.")

    cert = _json_loads(c.bsa_certificate_json, None)
    if not c.audio_sha256 or cert is None:
        return ForensicCertificateResponse(
            complaint_id=c.id,
            audio_sha256=None,
            verified=False,
            verification_reason="No audio evidence was attached to this complaint (text-only intake).",
            certificate=None,
        )

    disk_verified: Optional[bool] = None
    disk_reason: Optional[str] = None
    try:
        audio_path = get_sealed_audio_path(c.id)
        if audio_path.is_file():
            disk_res = verify_audio_file(
                file_path=audio_path,
                expected_sha256=c.audio_sha256,
                certificate_id=cert.get("certificate_id"),
            )
            disk_verified = disk_res.verified
            if not disk_res.verified:
                disk_reason = (
                    "TAMPER DETECTED: SHA-256 digest of sealed audio file on disk "
                    f"({disk_res.actual_hash[:12]}...) does not match sealed record."
                )
    except ValueError:
        disk_verified = False
        disk_reason = "Invalid complaint identifier for sealed audio verification."

    if disk_verified is False:
        return ForensicCertificateResponse(
            complaint_id=c.id,
            audio_sha256=c.audio_sha256,
            verified=False,
            verification_reason=disk_reason or "Sealed audio file integrity verification failed.",
            certificate=cert,
        )

    if expected_hash:
        matches = expected_hash.strip().lower() == c.audio_sha256.lower()
        if matches and disk_verified is True:
            reason = "SHA-256 hash matches sealed BSA Sec. 63(4)(c) certificate and disk audio bytes."
        elif matches:
            reason = "SHA-256 hash matches sealed BSA Sec. 63(4)(c) certificate."
        else:
            reason = "SHA-256 hash mismatch against sealed BSA Sec. 63(4)(c) certificate."
        return ForensicCertificateResponse(
            complaint_id=c.id,
            audio_sha256=c.audio_sha256,
            verified=matches,
            verification_reason=reason,
            certificate=cert,
        )

    cert_hash = (cert.get("sha256_hash") or "").lower()
    matches = cert_hash == c.audio_sha256.lower()
    if matches and disk_verified is True:
        reason = "BSA Sec. 63(4)(c) forensic certificate verified against sealed audio bytes on disk."
    elif matches:
        reason = "BSA Sec. 63(4)(c) forensic certificate present and intact."
    else:
        reason = "Stored certificate hash mismatch."
    return ForensicCertificateResponse(
        complaint_id=c.id,
        audio_sha256=c.audio_sha256,
        verified=matches,
        verification_reason=reason,
        certificate=cert,
    )
