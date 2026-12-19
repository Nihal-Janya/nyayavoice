"""Deterministic rule-based complaint classifier for NyayaVoice.

Classifies multilingual complaint text into one of the three statutory tracks
defined in the statutory schema:
- BNSS_EFIR: Criminal complaints (BNS/BNSS Sec. 173)
- POSH: Workplace/Campus sexual harassment (POSH Act 2013)
- RAGGING: Campus ragging (UGC Anti-Ragging Regulations)
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.vector_store import get_vector_store

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "rules_config.json"
TRACK_TIE_ORDER = ("POSH", "RAGGING", "BNSS_EFIR")
HIGH_CONFIDENCE_MATCH_THRESHOLD = 0.55


@dataclass(frozen=True)
class ClassificationResult:
    """Deterministic classification output for a complaint."""

    statutory_track: str
    confidence: float
    matched_rules: list[str] = field(default_factory=list)
    applicable_sections: list[str] = field(default_factory=list)
    reasoning: str = ""
    woman_officer_required: bool = False
    prelim_enquiry_eligible: bool = False
    scores: dict[str, float] = field(default_factory=dict)
    matched_statute_details: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


@lru_cache(maxsize=4)
def _load_cached_config(resolved_path: str) -> dict[str, Any]:
    with open(resolved_path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_rules_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load rules_config.json deterministically from disk."""
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    return _load_cached_config(str(path.resolve()))


def _match_keyword(text_lower: str, keyword: str) -> bool:
    kw_lower = keyword.lower()
    if kw_lower.isascii():
        pattern = r"\b" + re.escape(kw_lower) + r"\b"
        return re.search(pattern, text_lower) is not None
    return kw_lower in text_lower


def _check_patterns(text: str, patterns: list[str]) -> bool:
    for raw_pattern in patterns:
        if re.search(raw_pattern, text, flags=re.IGNORECASE | re.UNICODE):
            return True
    return False


def classify_complaint(
    text: str,
    language: str = "en",
    metadata: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
) -> ClassificationResult:
    """Deterministically classify a complaint into BNSS_EFIR, POSH, or RAGGING.

    Args:
        text: Complaint transcript or English-translated text.
        language: ISO 639-1 language code (en, hi, kn, ta, te, ml, or auto).
        metadata: Optional context hints (e.g., {"context": "workplace" | "campus"}).
        config: Optional pre-loaded rules_config dictionary.

    Returns:
        ClassificationResult with statutory_track, confidence, matched_rules,
        applicable_sections, reasoning, woman_officer_required, and
        prelim_enquiry_eligible.
    """
    cfg = config if config is not None else load_rules_config()
    tracks_cfg: dict[str, Any] = cfg["tracks"]
    normalized = (text or "").strip()
    text_lower = normalized.lower()

    scores: dict[str, float] = {track: 0.0 for track in TRACK_TIE_ORDER}
    matched_by_track: dict[str, list[str]] = {track: [] for track in TRACK_TIE_ORDER}

    for track in TRACK_TIE_ORDER:
        track_def = tracks_cfg[track]
        for kw, weight in track_def.get("keywords", {}).items():
            if _match_keyword(text_lower, kw):
                scores[track] += float(weight)
                matched_by_track[track].append(f"KW:{kw}")

        for pat in track_def.get("patterns", []):
            if re.search(pat["regex"], normalized, flags=re.IGNORECASE | re.UNICODE):
                scores[track] += float(pat["weight"])
                matched_by_track[track].append(f"PAT:{pat['id']}")

    if metadata:
        context = str(metadata.get("context", "")).strip().lower()
        if context in {"workplace", "office", "corporate"}:
            scores["POSH"] += 2.0
            matched_by_track["POSH"].append("META:context=workplace")
        elif context in {"campus", "hostel", "college", "university"}:
            scores["RAGGING"] += 2.0
            matched_by_track["RAGGING"].append("META:context=campus")

    max_score = max(scores.values())
    if max_score <= 0.0:
        selected_track = "BNSS_EFIR"
        confidence = 0.50
        matched_rules = ["FALLBACK:DEFAULT_BNSS_EFIR"]
        reasoning = (
            f"No specialized POSH or RAGGING rules matched (language={language}); "
            "defaulted to BNSS_EFIR Zero FIR criminal complaint track."
        )
    else:
        selected_track = max(
            TRACK_TIE_ORDER,
            key=lambda t: (scores[t], -TRACK_TIE_ORDER.index(t)),
        )
        total_score = sum(scores.values())
        dominance = scores[selected_track] / (total_score + 4.0)
        confidence = round(min(0.99, 0.52 + dominance * 0.47), 4)
        matched_rules = matched_by_track[selected_track]
        reasoning = (
            f"Classified as {selected_track} (score={scores[selected_track]:.2f}, "
            f"language={language}) via {len(matched_rules)} deterministic rule(s): "
            + ", ".join(matched_rules[:6])
        )

    woman_officer_required = _check_patterns(
        normalized, cfg.get("woman_officer_proviso_patterns", [])
    )
    if selected_track == "POSH":
        woman_officer_required = True

    prelim_enquiry_eligible = (
        selected_track == "BNSS_EFIR"
        and _check_patterns(normalized, cfg.get("prelim_enquiry_eligible_patterns", []))
    )

    applicable_sections = list(tracks_cfg[selected_track].get("sections", []))
    matched_statute_details: list[dict[str, Any]] = []

    if normalized:
        try:
            matches = get_vector_store().retrieve_sections(
                normalized,
                track_hint=selected_track,
                top_k=3,
            )
            matched_statute_details = [asdict(m) for m in matches]

            existing_lower = {s.lower() for s in applicable_sections}
            for match in matches:
                if match.legacy_ipc:
                    citation = f"{match.code} — {match.title} (Legacy: {match.legacy_ipc})"
                else:
                    citation = f"{match.code} — {match.title}"
                if citation.lower() not in existing_lower:
                    applicable_sections.append(citation)
                    existing_lower.add(citation.lower())

                if match.score >= HIGH_CONFIDENCE_MATCH_THRESHOLD:
                    if match.woman_officer_required:
                        woman_officer_required = True
                    if selected_track == "BNSS_EFIR" and match.prelim_enquiry_eligible:
                        prelim_enquiry_eligible = True
        except Exception as exc:
            logger.warning("Legal vector retrieval skipped due to error: %s", exc)

    return ClassificationResult(
        statutory_track=selected_track,
        confidence=confidence,
        matched_rules=matched_rules,
        applicable_sections=applicable_sections,
        reasoning=reasoning,
        woman_officer_required=woman_officer_required,
        prelim_enquiry_eligible=prelim_enquiry_eligible,
        scores={k: round(v, 4) for k, v in scores.items()},
        matched_statute_details=matched_statute_details,
    )
