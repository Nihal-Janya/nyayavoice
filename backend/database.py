"""SQLite SQLAlchemy models and session management for NyayaVoice."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
    text,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

DATABASE_URL = os.getenv("NYAYAVOICE_DB_URL", "sqlite:///./nyayavoice.db")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def utcnow() -> datetime:
    """Return naive UTC datetime for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Complaint(Base):
    """Primary complaint record across BNSS_EFIR, POSH, and RAGGING tracks."""

    __tablename__ = "complaints"

    id = Column(String(36), primary_key=True, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    language = Column(String(16), default="auto", nullable=False)
    detected_language = Column(String(16), default="en", nullable=False)

    raw_transcript = Column(Text, default="", nullable=False)
    translated_text = Column(Text, default="", nullable=False)
    masked_text = Column(Text, default="", nullable=False)
    pii_entities_json = Column(Text, default="[]", nullable=False)

    statutory_track = Column(String(32), nullable=False, index=True)
    status = Column(String(32), nullable=False, index=True)
    classification_confidence = Column(Float, default=1.0, nullable=False)
    classification_reason = Column(Text, default="", nullable=False)
    matched_sections_json = Column(Text, default="[]", nullable=False)
    matched_statutes_json = Column(Text, default="[]", nullable=True)
    translation_provider = Column(String(64), nullable=True)
    workflow_event_id = Column(String(128), nullable=True)
    legal_draft = Column(Text, default="", nullable=False)

    is_woman_victim = Column(Boolean, default=False, nullable=False)
    informant_name = Column(String(128), nullable=True)
    source_device = Column(String(128), default="web-mic", nullable=False)

    audio_sha256 = Column(String(64), nullable=True)
    bsa_certificate_json = Column(Text, nullable=True)

    signature_deadline_at = Column(DateTime, nullable=True)
    signed_at = Column(DateTime, nullable=True)
    sla_deadline_at = Column(DateTime, nullable=True)
    simulated_hours_elapsed = Column(Float, default=0.0, nullable=False)

    audit_logs = relationship(
        "AuditLog",
        back_populates="complaint",
        order_by="AuditLog.id",
        cascade="all, delete-orphan",
    )


class AuditLog(Base):
    """Append-only audit trail for every complaint intake, signature, and transition."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    complaint_id = Column(String(36), ForeignKey("complaints.id"), nullable=False, index=True)
    timestamp = Column(DateTime, default=utcnow, nullable=False)
    actor = Column(String(64), nullable=False)
    action = Column(String(64), nullable=False)
    from_status = Column(String(32), nullable=True)
    to_status = Column(String(32), nullable=True)
    details_json = Column(Text, default="{}", nullable=False)

    complaint = relationship("Complaint", back_populates="audit_logs")


@event.listens_for(AuditLog, "before_update")
def _prevent_audit_log_update(mapper, connection, target) -> None:  # noqa: ARG001
    raise ValueError("AuditLog is append-only and cannot be updated.")


@event.listens_for(AuditLog, "before_delete")
def _prevent_audit_log_delete(mapper, connection, target) -> None:  # noqa: ARG001
    raise ValueError("AuditLog is append-only and cannot be deleted.")


_COMPLAINT_MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("matched_statutes_json", "TEXT DEFAULT '[]'"),
    ("translation_provider", "VARCHAR(64)"),
    ("workflow_event_id", "VARCHAR(128)"),
)


def _auto_migrate_sqlite_columns() -> None:
    """Add new nullable/defaulted Complaint columns to existing SQLite databases."""
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(complaints)")).fetchall()
        existing_cols = {str(row[1]) for row in rows}
        for col_name, col_def in _COMPLAINT_MIGRATIONS:
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE complaints ADD COLUMN {col_name} {col_def}"))


def init_db() -> None:
    """Create all tables if they do not exist and apply additive SQLite migrations."""
    Base.metadata.create_all(bind=engine)
    _auto_migrate_sqlite_columns()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
