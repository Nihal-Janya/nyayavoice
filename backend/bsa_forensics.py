"""BSA Section 63(4)(c) Raw Audio Forensic Sealing & Verification.

Implements SHA-256 hashing of raw audio bytes/files, UTC timestamping,
device/source metadata capture, and certificate payload generation +
verification per Bharatiya Sakshya Adhiniyam, 2023 (Section 63(4)(c)).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from typing import Any
import uuid

BSA_STATUTE_REFERENCE = "Bharatiya Sakshya Adhiniyam, 2023 — Section 63(4)(c)"
HASH_ALGORITHM = "SHA-256"
_CHUNK_SIZE = 65536


@dataclass(frozen=True)
class BSACertificate:
    """Electronic record forensic seal certificate under BSA Sec. 63(4)(c)."""

    certificate_id: str
    statute: str
    hash_algorithm: str
    sha256_hash: str
    file_size_bytes: int
    filename: str | None
    mime_type: str | None
    device_metadata: dict[str, Any]
    sealed_at_utc: str
    chain_of_custody_note: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


@dataclass(frozen=True)
class BSAVerificationResult:
    """Result of verifying raw audio against a SHA-256 seal or certificate."""

    verified: bool
    expected_hash: str
    actual_hash: str
    checked_at_utc: str
    statute: str = BSA_STATUTE_REFERENCE
    details: str = ""
    certificate_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_audio_bytes(audio_bytes: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of raw audio bytes."""
    if not isinstance(audio_bytes, (bytes, bytearray, memoryview)):
        raise TypeError("audio_bytes must be bytes-like")
    return hashlib.sha256(audio_bytes).hexdigest()


def hash_audio_file(file_path: str | Path) -> tuple[str, int]:
    """Compute SHA-256 digest and byte size of an audio file on disk."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")

    digest = hashlib.sha256()
    total_bytes = 0
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
            total_bytes += len(chunk)
    return digest.hexdigest(), total_bytes


def seal_audio(
    audio_bytes: bytes | None = None,
    file_path: str | Path | None = None,
    filename: str | None = None,
    mime_type: str | None = None,
    device_metadata: dict[str, Any] | None = None,
    chain_of_custody_note: str | None = None,
) -> BSACertificate:
    """Seal raw audio bytes or an audio file with a BSA Sec. 63(4)(c) certificate.

    Exactly one of ``audio_bytes`` or ``file_path`` should be provided
    (if both are provided, ``audio_bytes`` takes precedence).
    """
    if audio_bytes is None and file_path is None:
        raise ValueError("Either audio_bytes or file_path must be provided")

    if audio_bytes is not None:
        sha256_hex = hash_audio_bytes(audio_bytes)
        file_size = len(audio_bytes)
        resolved_filename = filename
    else:
        assert file_path is not None
        path = Path(file_path)
        sha256_hex, file_size = hash_audio_file(path)
        resolved_filename = filename or path.name

    metadata = dict(device_metadata) if device_metadata else {}
    metadata.setdefault("source_channel", "voice_intake")
    metadata.setdefault("capture_integrity", "raw_unmodified_stream")

    sealed_at = _utc_now_iso()
    note = chain_of_custody_note or (
        "Raw audio stream hashed at intake prior to transcription and PII masking "
        "in compliance with BSA Section 63(4)(c)."
    )

    return BSACertificate(
        certificate_id=f"BSA63-{uuid.uuid4().hex[:12].upper()}",
        statute=BSA_STATUTE_REFERENCE,
        hash_algorithm=HASH_ALGORITHM,
        sha256_hash=sha256_hex,
        file_size_bytes=file_size,
        filename=resolved_filename,
        mime_type=mime_type,
        device_metadata=metadata,
        sealed_at_utc=sealed_at,
        chain_of_custody_note=note,
    )


def verify_audio_seal(
    audio_bytes: bytes,
    expected_sha256: str,
    certificate_id: str | None = None,
) -> BSAVerificationResult:
    """Verify raw audio bytes against an expected SHA-256 hex digest."""
    normalized_expected = expected_sha256.strip().lower()
    actual_hash = hash_audio_bytes(audio_bytes)
    matched = actual_hash == normalized_expected
    details = (
        "SHA-256 digest matches sealed raw audio record."
        if matched
        else "SHA-256 mismatch: audio bytes do not match sealed record."
    )
    return BSAVerificationResult(
        verified=matched,
        expected_hash=normalized_expected,
        actual_hash=actual_hash,
        checked_at_utc=_utc_now_iso(),
        statute=BSA_STATUTE_REFERENCE,
        details=details,
        certificate_id=certificate_id,
    )


def verify_audio_file(
    file_path: str | Path,
    expected_sha256: str,
    certificate_id: str | None = None,
) -> BSAVerificationResult:
    """Verify an audio file on disk against an expected SHA-256 hex digest."""
    normalized_expected = expected_sha256.strip().lower()
    actual_hash, _ = hash_audio_file(file_path)
    matched = actual_hash == normalized_expected
    details = (
        "SHA-256 digest matches sealed audio file."
        if matched
        else "SHA-256 mismatch: audio file does not match sealed record."
    )
    return BSAVerificationResult(
        verified=matched,
        expected_hash=normalized_expected,
        actual_hash=actual_hash,
        checked_at_utc=_utc_now_iso(),
        statute=BSA_STATUTE_REFERENCE,
        details=details,
        certificate_id=certificate_id,
    )


def verify_certificate(
    audio_bytes: bytes,
    certificate: BSACertificate | dict[str, Any],
) -> BSAVerificationResult:
    """Verify raw audio bytes against a BSACertificate instance or dict."""
    if isinstance(certificate, BSACertificate):
        expected_hash = certificate.sha256_hash
        cert_id = certificate.certificate_id
    elif isinstance(certificate, dict):
        expected_hash = str(certificate.get("sha256_hash", ""))
        cert_id = certificate.get("certificate_id")
    else:
        raise TypeError("certificate must be a BSACertificate or dict")

    if not expected_hash:
        raise ValueError("certificate missing sha256_hash")

    return verify_audio_seal(
        audio_bytes=audio_bytes,
        expected_sha256=expected_hash,
        certificate_id=cert_id,
    )
