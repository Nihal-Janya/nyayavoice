"""Pydantic DTOs and Enums for the NyayaVoice statutory schema."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SupportedLanguage(str, Enum):
    en = "en"
    hi = "hi"
    kn = "kn"
    ta = "ta"
    te = "te"
    ml = "ml"
    auto = "auto"


class StatutoryTrack(str, Enum):
    BNSS_EFIR = "BNSS_EFIR"
    POSH = "POSH"
    RAGGING = "RAGGING"


class ComplaintStatus(str, Enum):
    DRAFT_UNSIGNED = "DRAFT_UNSIGNED"
    REGISTERED = "REGISTERED"
    PRELIM_ENQUIRY_14D = "PRELIM_ENQUIRY_14D"
    ESCALATED_L2 = "ESCALATED_L2"
    ESCALATED_SP = "ESCALATED_SP"
    SIGNATURE_EXPIRED = "SIGNATURE_EXPIRED"
    RESOLVED = "RESOLVED"


class HealthResponse(BaseModel):
    status: str = "ok"
    mock_asr: bool
    db_ok: bool
    supported_languages: Dict[str, str]
    statutory_tracks: List[StatutoryTrack]
    complaint_statuses: List[ComplaintStatus]


class AuditLogEntry(BaseModel):
    id: int
    complaint_id: str
    timestamp: datetime
    actor: str
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class ComplaintSummary(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime
    detected_language: str
    statutory_track: StatutoryTrack
    status: ComplaintStatus
    masked_text: str
    classification_confidence: float
    audio_sha256: Optional[str] = None
    signature_deadline_at: Optional[datetime] = None
    sla_deadline_at: Optional[datetime] = None
    simulated_hours_elapsed: float = 0.0


class ComplaintCreateResponse(BaseModel):
    complaint: ComplaintSummary
    raw_transcript: str
    translated_text: str
    masked_text: str
    pii_entities: List[Dict[str, Any]] = Field(default_factory=list)
    matched_sections: List[str] = Field(default_factory=list)
    matched_statutes: List[Dict[str, Any]] = Field(default_factory=list)
    translation_provider: Optional[str] = None
    workflow_event_id: Optional[str] = None
    classification_reason: str
    legal_draft: str
    is_woman_victim: bool = False
    bsa_certificate: Optional[Dict[str, Any]] = None


class ComplaintDetailResponse(BaseModel):
    complaint: ComplaintSummary
    language: str
    raw_transcript: str
    translated_text: str
    pii_entities: List[Dict[str, Any]] = Field(default_factory=list)
    matched_sections: List[str] = Field(default_factory=list)
    matched_statutes: List[Dict[str, Any]] = Field(default_factory=list)
    translation_provider: Optional[str] = None
    workflow_event_id: Optional[str] = None
    classification_reason: str
    legal_draft: str
    is_woman_victim: bool = False
    informant_name: Optional[str] = None
    source_device: str = "web-mic"
    signed_at: Optional[datetime] = None
    bsa_certificate: Optional[Dict[str, Any]] = None
    audit_logs: List[AuditLogEntry] = Field(default_factory=list)


class PublicCaseStatusResponse(BaseModel):
    """Privacy-safe citizen lookup payload containing zero transcript or PII."""

    id: str
    created_at: datetime
    statutory_track: StatutoryTrack
    status: ComplaintStatus
    signature_deadline_at: Optional[datetime] = None
    sla_deadline_at: Optional[datetime] = None
    simulated_hours_elapsed: float = 0.0


class ComplaintListResponse(BaseModel):
    total: int
    items: List[ComplaintSummary]


class SignComplaintRequest(BaseModel):
    informant_name: Optional[str] = None
    signature_method: str = "aadhaar_esign_mock"


class TransitionRequest(BaseModel):
    target_status: ComplaintStatus
    actor: str = "officer"
    reason: str = "Statutory workflow transition"
    dsp_approved: bool = False
    officer_refused: bool = False


class ComplaintActionResponse(BaseModel):
    id: str
    previous_status: ComplaintStatus
    status: ComplaintStatus
    action: str
    message: str
    updated_at: datetime
    sla_deadline_at: Optional[datetime] = None
    signed_at: Optional[datetime] = None


class SLATickRequest(BaseModel):
    hours_elapsed: float = Field(default=0.0, ge=0.0)
    complaint_id: Optional[str] = None


class SLATickTransition(BaseModel):
    complaint_id: str
    from_status: ComplaintStatus
    to_status: ComplaintStatus
    reason: str


class SLATickResponse(BaseModel):
    checked_count: int
    hours_added: float
    transitions: List[SLATickTransition] = Field(default_factory=list)


class ForensicCertificateResponse(BaseModel):
    complaint_id: str
    audio_sha256: Optional[str] = None
    verified: bool
    verification_reason: str
    bsa_section: str = "BSA Sec. 63(4)(c)"
    certificate: Optional[Dict[str, Any]] = None
