"""Ordered multilingual-to-English translation cascade with LRU caching.

Provider cascade (8-second timeout per external call):
  0. Passthrough (empty text, ``source_language="en"``, or clean ASCII English)
  0. Mock mode (``mock=True`` or ``MOCK_ASR=1``) — deterministic, zero network
  1. Sarvam AI (``SARVAM_API_KEY`` set) — ``mayura:v1`` formal translation
  2. Bhasini API (``BHASINI_API_KEY`` set)
  3. Zero-key ``deep-translator`` (``GoogleTranslator``) unless
     ``DISABLE_EXTERNAL_TRANSLATE=1``
  4. Offline fallback (``provider="whisper-fallback"``, ``is_fallback=True``)
     so ``backend.asr_engine`` can fall back to local Whisper translation.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass, replace
from functools import lru_cache
import json
import logging
import os
import re
import time
from typing import Any
import unicodedata
from urllib import error as urllib_error
from urllib import request as urllib_request

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 8.0
SARVAM_TRANSLATE_URL = "https://api.sarvam.ai/translate"
BHASINI_TRANSLATE_URL = "https://mcp.bhasini.com/v1/translate"

SUPPORTED_LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
}

SARVAM_BCP47_MAP: dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "kn": "kn-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "ml": "ml-IN",
}

INDIC_UNICODE_RANGES: dict[str, tuple[int, int]] = {
    "hi": (0x0900, 0x097F),
    "kn": (0x0C80, 0x0CFF),
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "ml": (0x0D00, 0x0D7F),
}


@dataclass(frozen=True)
class TranslationResult:
    """Structured result returned by ``translate_to_english``."""

    translated_text: str
    source_language: str
    target_language: str
    provider: str
    latency_ms: float
    is_fallback: bool


class _FallbackSentinel(Exception):
    """Internal sentinel to prevent ``lru_cache`` from caching fallback errors."""

    def __init__(self, result: TranslationResult) -> None:
        super().__init__("translation fallback")
        self.result = result


def _is_env_truthy(name: str) -> bool:
    return os.getenv(name, "0").strip().lower() in {"1", "true", "yes", "on"}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _normalize_source_language(source_language: str | None) -> str:
    if source_language is None:
        return "auto"
    cleaned = source_language.strip().lower()
    if cleaned in {"", "auto", "detect", "auto-detect"}:
        return "auto"
    return cleaned


def _infer_language_from_script(text: str) -> str | None:
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for lang_code, (start, end) in INDIC_UNICODE_RANGES.items():
            if start <= cp <= end:
                counts[lang_code] = counts.get(lang_code, 0) + 1
                break
    if not counts:
        return None
    best_lang, best_count = max(counts.items(), key=lambda item: item[1])
    return best_lang if best_count > 0 else None


def _is_clean_english(text: str) -> bool:
    """Heuristic check for clean ASCII/English text requiring no translation."""
    if not text:
        return True
    for ch in text:
        cp = ord(ch)
        for start, end in INDIC_UNICODE_RANGES.values():
            if start <= cp <= end:
                return False
    all_letters = [ch for ch in text if unicodedata.category(ch)[0] in ("L", "M")]
    if not all_letters:
        return True
    ascii_letters = [ch for ch in all_letters if ch.isascii() and ch.isalpha()]
    return (len(ascii_letters) / len(all_letters)) >= 0.95


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        **headers,
    }
    req = urllib_request.Request(url, data=body, headers=req_headers, method="POST")
    with urllib_request.urlopen(req, timeout=timeout_seconds) as resp:
        raw = resp.read().decode("utf-8")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object response from translation provider.")
    return parsed


def _translate_via_sarvam(
    text: str,
    source_language: str,
    api_key: str,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> str | None:
    bcp47_source = SARVAM_BCP47_MAP.get(source_language, "auto")
    payload = {
        "input": text,
        "source_language_code": bcp47_source,
        "target_language_code": "en-IN",
        "model": "mayura:v1",
        "mode": "formal",
    }
    try:
        data = _post_json(
            SARVAM_TRANSLATE_URL,
            payload=payload,
            headers={"api-subscription-key": api_key},
            timeout_seconds=timeout_seconds,
        )
        translated = data.get("translated_text")
        if isinstance(translated, str) and translated.strip():
            return _normalize_text(translated)
        logger.warning("Sarvam AI returned empty translated_text.")
    except (urllib_error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("Sarvam AI translation failed: %s", exc)
    return None


def _translate_via_bhasini(
    text: str,
    source_language: str,
    api_key: str,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> str | None:
    payload = {
        "text": text,
        "source": source_language,
        "target": "en",
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
    }
    try:
        data = _post_json(
            BHASINI_TRANSLATE_URL,
            payload=payload,
            headers=headers,
            timeout_seconds=timeout_seconds,
        )
        for key in ("translated_text", "translation", "output", "text"):
            candidate = data.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return _normalize_text(candidate)
        logger.warning("Bhasini API returned no recognized translation field.")
    except (urllib_error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("Bhasini API translation failed: %s", exc)
    return None


def _translate_via_deep_translator(
    text: str,
    source_language: str,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> str | None:
    if _is_env_truthy("DISABLE_EXTERNAL_TRANSLATE"):
        return None
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        logger.debug("deep-translator is not installed; skipping Tier 3 translation.")
        return None

    def _invoke() -> str | None:
        return GoogleTranslator(source=source_language or "auto", target="en").translate(text)

    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_invoke)
    try:
        translated = future.result(timeout=timeout_seconds)
    except FutureTimeoutError:
        pool.shutdown(wait=False, cancel_futures=True)
        logger.warning("deep-translator timed out after %.1fs.", timeout_seconds)
        return None
    except Exception as exc:
        pool.shutdown(wait=False, cancel_futures=True)
        logger.warning("deep-translator failed: %s", exc)
        return None
    else:
        pool.shutdown(wait=False)

    if isinstance(translated, str) and translated.strip():
        return _normalize_text(translated)
    return None


def _run_cascade(
    normalized_text: str,
    normalized_source: str,
    mock_flag: bool,
) -> TranslationResult:
    if normalized_source == "en" or (
        normalized_source == "auto" and _is_clean_english(normalized_text)
    ):
        return TranslationResult(
            translated_text=normalized_text,
            source_language="en",
            target_language="en",
            provider="passthrough-en",
            latency_ms=0.0,
            is_fallback=False,
        )

    resolved_source = (
        normalized_source
        if normalized_source != "auto"
        else (_infer_language_from_script(normalized_text) or "auto")
    )

    if mock_flag:
        lang_label = SUPPORTED_LANGUAGE_NAMES.get(
            resolved_source,
            resolved_source.upper() if resolved_source != "auto" else "Unknown",
        )
        return TranslationResult(
            translated_text=f"[Translated from {lang_label}] {normalized_text}",
            source_language=resolved_source,
            target_language="en",
            provider="mock-translator",
            latency_ms=0.0,
            is_fallback=False,
        )

    # Tier 1: Sarvam AI
    sarvam_key = os.getenv("SARVAM_API_KEY", "").strip()
    if sarvam_key:
        translated = _translate_via_sarvam(normalized_text, resolved_source, sarvam_key)
        if translated:
            return TranslationResult(
                translated_text=translated,
                source_language=resolved_source,
                target_language="en",
                provider="sarvam",
                latency_ms=0.0,
                is_fallback=False,
            )

    # Tier 2: Bhasini API
    bhasini_key = os.getenv("BHASINI_API_KEY", "").strip()
    if bhasini_key:
        translated = _translate_via_bhasini(normalized_text, resolved_source, bhasini_key)
        if translated:
            return TranslationResult(
                translated_text=translated,
                source_language=resolved_source,
                target_language="en",
                provider="bhasini",
                latency_ms=0.0,
                is_fallback=False,
            )

    # Tier 3: Zero-key external API (deep-translator)
    translated = _translate_via_deep_translator(normalized_text, resolved_source)
    if translated:
        return TranslationResult(
            translated_text=translated,
            source_language=resolved_source,
            target_language="en",
            provider="deep-translator",
            latency_ms=0.0,
            is_fallback=False,
        )

    # Tier 4: Offline fallback (signals ASR engine to use local Whisper translate)
    return TranslationResult(
        translated_text=normalized_text,
        source_language=resolved_source,
        target_language="en",
        provider="whisper-fallback",
        latency_ms=0.0,
        is_fallback=True,
    )


@lru_cache(maxsize=256)
def _cached_translate(
    normalized_text: str,
    normalized_source: str,
    mock_flag: bool,
) -> TranslationResult:
    result = _run_cascade(normalized_text, normalized_source, mock_flag)
    if result.is_fallback:
        raise _FallbackSentinel(result)
    return result


def clear_translation_cache() -> None:
    """Clear the in-memory LRU translation cache."""
    _cached_translate.cache_clear()


def translate_to_english(
    text: str,
    source_language: str | None = None,
    *,
    mock: bool | None = None,
) -> TranslationResult:
    """Translate text into English via the ordered provider cascade.

    Successful (non-fallback) results are cached in an in-memory LRU cache
    (maxsize=256) keyed on ``(normalized_text, normalized_source, mock_flag)``.
    """
    t0 = time.perf_counter()
    normalized_source = _normalize_source_language(source_language)

    if not text or not text.strip():
        return TranslationResult(
            translated_text="",
            source_language="en" if normalized_source == "auto" else normalized_source,
            target_language="en",
            provider="passthrough-en",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            is_fallback=False,
        )

    normalized_text = _normalize_text(text)
    mock_flag = _is_env_truthy("MOCK_ASR") if mock is None else bool(mock)

    try:
        cached = _cached_translate(normalized_text, normalized_source, mock_flag)
        return replace(cached, latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))
    except _FallbackSentinel as exc:
        return replace(exc.result, latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))
