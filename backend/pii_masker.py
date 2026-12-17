"""Regex-based PII Masking with Stricter Confidentiality for POSH & RAGGING.

Masks standard Indian and general PII (phone numbers, emails, Aadhaar, PAN,
UPI/IFSC, vehicle registration) across all tracks, and applies stricter
identity/location redaction for POSH (Sec. 16 confidentiality) and RAGGING
(UGC Anti-Ragging complainant/student protection) tracks.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

STRICT_TRACKS = frozenset({"POSH", "RAGGING"})

_STANDARD_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "EMAIL",
        "[EMAIL_REDACTED]",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
    (
        "AADHAAR",
        "[AADHAAR_REDACTED]",
        re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    ),
    (
        "PAN",
        "[PAN_REDACTED]",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    ),
    (
        "IFSC",
        "[IFSC_REDACTED]",
        re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
    ),
    (
        "UPI",
        "[UPI_REDACTED]",
        re.compile(r"\b[A-Za-z0-9._-]{2,}@[a-zA-Z]{2,}\b"),
    ),
    (
        "VEHICLE",
        "[VEHICLE_REDACTED]",
        re.compile(r"\b[A-Z]{2}[\s-]?\d{2}[\s-]?[A-Z]{1,2}[\s-]?\d{4}\b"),
    ),
    (
        "PHONE",
        "[PHONE_REDACTED]",
        re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    ),
]

_STRICT_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "ID_NUMBER",
        "[ID_REDACTED]",
        re.compile(
            r"\b(?:Roll\s*(?:No\.?|Number)|USN|Emp(?:loyee)?\s*ID|Staff\s*ID|Student\s*ID|ID)\s*[:#-]?\s*[A-Za-z0-9/-]{3,20}\b",
            re.IGNORECASE,
        ),
    ),
    (
        "LOCATION",
        "[LOCATION_REDACTED]",
        re.compile(
            r"\b(?:"
            r"Hostel(?:\s+(?:Block|Wing|Building)\s*[A-Za-z0-9-]+|\s+(?!Room\b|Floor\b)[A-Za-z0-9-]+)?(?:,?\s*(?:Room|Floor)\s*(?:No\.?|Number)?\s*[A-Za-z0-9-]+)+"
            r"|Hostel\s*(?:Block\s*[A-Za-z0-9-]+|[A-Za-z0-9-]+)"
            r"|Room\s*(?:No\.?|Number)?\s*[A-Za-z0-9-]+"
            r"|Flat\s*(?:No\.?|Number)?\s*[A-Za-z0-9-]+"
            r"|Cubicle\s*[A-Za-z0-9-]+"
            r"|Department\s+of\s+[A-Z][A-Za-z\s&]{2,30}"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "NAME",
        "[NAME_REDACTED]",
        re.compile(
            r"(?i:\b(?:my\s+name\s+is|i\s+am|complainant\s*:|victim\s*:|survivor\s*:|accused\s*:)\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})",
        ),
    ),
    (
        "NAME",
        "[NAME_REDACTED]",
        re.compile(
            r"\b(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Prof\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b",
        ),
    ),
]


@dataclass(frozen=True)
class PIIMaskResult:
    """Output from PII masking pass."""

    masked_text: str
    redaction_count: int
    redacted_types: list[str]
    strict_mode: bool
    track: str
    findings: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def _apply_pattern(
    text: str,
    pii_type: str,
    placeholder: str,
    pattern: re.Pattern[str],
    findings: list[dict[str, Any]],
) -> str:
    def _repl(match: re.Match[str]) -> str:
        findings.append(
            {
                "type": pii_type,
                "placeholder": placeholder,
                "start": match.start(),
                "end": match.end(),
            }
        )
        if match.lastindex:
            # Preserve leading context phrase (e.g., "my name is ") and mask captured group 1
            prefix = text[match.start() : match.start(1)]
            return f"{prefix}{placeholder}"
        return placeholder

    return pattern.sub(_repl, text)


def mask_pii(
    text: str,
    track: str = "BNSS_EFIR",
    strict: bool | None = None,
) -> PIIMaskResult:
    """Mask PII in text, applying stricter rules for POSH and RAGGING tracks."""
    if text is None:
        text = ""
    normalized_track = (track or "BNSS_EFIR").strip().upper()
    use_strict = (normalized_track in STRICT_TRACKS) if strict is None else bool(strict)

    masked = text
    findings: list[dict[str, Any]] = []

    for pii_type, placeholder, pattern in _STANDARD_PATTERNS:
        masked = _apply_pattern(masked, pii_type, placeholder, pattern, findings)

    if use_strict:
        for pii_type, placeholder, pattern in _STRICT_PATTERNS:
            masked = _apply_pattern(masked, pii_type, placeholder, pattern, findings)

    redacted_types = sorted({item["type"] for item in findings})
    return PIIMaskResult(
        masked_text=masked,
        redaction_count=len(findings),
        redacted_types=redacted_types,
        strict_mode=use_strict,
        track=normalized_track,
        findings=findings,
    )
