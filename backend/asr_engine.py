"""Multilingual ASR & English Translation Engine using faster-whisper.

Supports en, hi, kn, ta, te, ml (plus auto-detect) and includes a
deterministic MOCK_ASR=1 offline fallback so tests run without downloading
model weights.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Any

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
}

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}

_MOCK_SAMPLES: dict[str, dict[str, str]] = {
    "en": {
        "native": (
            "My name is Rajesh Kumar, phone 9876543210. Yesterday night around 10 PM "
            "near MG Road Metro Station, two men snatched my mobile phone and threatened me."
        ),
        "en": (
            "My name is Rajesh Kumar, phone 9876543210. Yesterday night around 10 PM "
            "near MG Road Metro Station, two men snatched my mobile phone and threatened me."
        ),
    },
    "hi": {
        "native": (
            "मेरा नाम प्रिया शर्मा है, फोन 9811223344। मेरे कार्यालय में वरिष्ठ प्रबंधक "
            "पिछले दो सप्ताह से अवांछित टिप्पणियां और अनुचित व्यवहार कर रहे हैं।"
        ),
        "en": (
            "My name is Priya Sharma, phone 9811223344. At my workplace, a senior manager "
            "has been making unwelcome remarks and inappropriate sexual harassment advances "
            "for the past two weeks."
        ),
    },
    "kn": {
        "native": (
            "ನನ್ನ ಹೆಸರು ಕಿರಣ್, ಹಾಸ್ಟೆಲ್ ರೂಮ್ 204 ರಲ್ಲಿ ಹಿರಿಯ ವಿದ್ಯಾರ್ಥಿಗಳು "
            "ನನ್ನನ್ನು ರಾತ್ರಿ ರ್ಯಾಗಿಂಗ್ ಮಾಡಿ ಬೆದರಿಕೆ ಹಾಕಿದ್ದಾರೆ."
        ),
        "en": (
            "My name is Kiran, in Hostel Room 204 senior students subjected me to "
            "ragging at night and threatened me."
        ),
    },
    "ta": {
        "native": (
            "என் பெயர் அருண், தொலைபேசி 9444112233. நேற்று இரவு என் வீட்டில் "
            "திருட்டு நடந்தது, நகை மற்றும் பணம் திருடப்பட்டது."
        ),
        "en": (
            "My name is Arun, phone 9444112233. Last night a theft occurred at my house, "
            "and jewelry and cash were stolen."
        ),
    },
    "te": {
        "native": (
            "నా పేరు స్వాతి, నా కార్యాలయంలో మేనేజర్ నన్ను వేధిస్తున్నారు "
            "మరియు ఫిర్యాదు చేస్తే ఉద్యోగం తీసేస్తామని బెదిరిస్తున్నారు."
        ),
        "en": (
            "My name is Swathi, my manager at the workplace is harassing me "
            "and threatening to terminate my job if I file a complaint."
        ),
    },
    "ml": {
        "native": (
            "എന്റെ പേര് അമൽ, കോളേജ് ഹോസ്റ്റലിൽ സീനിയർ വിദ്യാർത്ഥികൾ "
            "എന്നെ റാഗിംഗ് ചെയ്യുകയും ശാരീരികമായി ഉപദ്രവിക്കുകയും ചെയ്തു."
        ),
        "en": (
            "My name is Amal, at the college hostel senior students subjected me "
            "to ragging and physically assaulted me."
        ),
    },
}


@dataclass(frozen=True)
class ASRResult:
    """Result from multilingual speech recognition and English translation."""

    transcript_native: str
    transcript_en: str
    detected_language: str
    language_confidence: float
    duration_seconds: float
    segments: list[dict[str, Any]]
    is_mock: bool
    model_name: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def is_mock_asr_enabled() -> bool:
    """Return True when MOCK_ASR env var is enabled."""
    return os.environ.get("MOCK_ASR", "0").strip().lower() in {"1", "true", "yes", "on"}


def normalize_language(language: str | None) -> str | None:
    """Normalize language code; return None for auto-detect."""
    if language is None:
        return None
    cleaned = language.strip().lower()
    if cleaned in {"", "auto", "detect", "auto-detect"}:
        return None
    if cleaned not in SUPPORTED_LANGUAGES:
        supported = ", ".join(sorted(SUPPORTED_LANGUAGES))
        raise ValueError(f"Unsupported language '{language}'. Supported: {supported}, or 'auto'.")
    return cleaned


def _get_whisper_model(model_size: str, device: str, compute_type: str) -> Any:
    cache_key = (model_size, device, compute_type)
    if cache_key not in _MODEL_CACHE:
        from faster_whisper import WhisperModel  # lazy import for offline/mock safety

        _MODEL_CACHE[cache_key] = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
        )
    return _MODEL_CACHE[cache_key]


def _mock_transcribe(
    audio_bytes: bytes | None,
    file_path: str | Path | None,
    language: str | None,
    filename: str | None,
    text_hint: str | None,
) -> ASRResult:
    resolved_lang = language
    if resolved_lang is None:
        # Deterministic auto-detect from filename prefix or audio hash
        hint_name = (filename or (Path(file_path).name if file_path else "")).lower()
        for code in SUPPORTED_LANGUAGES:
            if f"_{code}" in hint_name or f"-{code}" in hint_name or hint_name.startswith(f"{code}_"):
                resolved_lang = code
                break

    if resolved_lang is None:
        if audio_bytes:
            seed = int(hashlib.sha256(audio_bytes).hexdigest()[:8], 16)
        elif file_path and Path(file_path).is_file():
            seed = int(hashlib.sha256(Path(file_path).read_bytes()).hexdigest()[:8], 16)
        else:
            seed = 0
        ordered_codes = list(SUPPORTED_LANGUAGES.keys())
        resolved_lang = ordered_codes[seed % len(ordered_codes)]

    sample = _MOCK_SAMPLES[resolved_lang]
    native_text = text_hint.strip() if text_hint and text_hint.strip() else sample["native"]
    en_text = text_hint.strip() if (text_hint and text_hint.strip() and resolved_lang == "en") else sample["en"]
    if text_hint and text_hint.strip() and resolved_lang != "en":
        en_text = f"[Translated from {SUPPORTED_LANGUAGES[resolved_lang]}] {text_hint.strip()}"

    byte_len = len(audio_bytes) if audio_bytes is not None else (
        Path(file_path).stat().st_size if file_path and Path(file_path).is_file() else 16000
    )
    duration = round(max(2.5, min(120.0, byte_len / 16000.0)), 2)

    return ASRResult(
        transcript_native=native_text,
        transcript_en=en_text,
        detected_language=resolved_lang,
        language_confidence=0.98 if language else 0.94,
        duration_seconds=duration,
        segments=[{"start": 0.0, "end": duration, "text": native_text}],
        is_mock=True,
        model_name="mock-faster-whisper",
    )


def transcribe_and_translate(
    audio_bytes: bytes | None = None,
    file_path: str | Path | None = None,
    language: str | None = None,
    filename: str | None = None,
    text_hint: str | None = None,
    mock: bool | None = None,
) -> ASRResult:
    """Transcribe audio in its native language and produce an English translation.

    When ``MOCK_ASR=1`` (or ``mock=True``), returns deterministic output without
    downloading or loading faster-whisper weights.
    """
    normalized_lang = normalize_language(language)
    use_mock = is_mock_asr_enabled() if mock is None else mock

    if use_mock:
        return _mock_transcribe(
            audio_bytes=audio_bytes,
            file_path=file_path,
            language=normalized_lang,
            filename=filename,
            text_hint=text_hint,
        )

    if audio_bytes is None and file_path is None:
        raise ValueError("Either audio_bytes or file_path must be provided")

    model_size = os.environ.get("WHISPER_MODEL_SIZE", "small")
    device = os.environ.get("WHISPER_DEVICE", "cpu")
    compute_type = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
    model = _get_whisper_model(model_size, device, compute_type)

    temp_path: Path | None = None
    try:
        if file_path is not None:
            audio_path = Path(file_path)
            if not audio_path.is_file():
                raise FileNotFoundError(f"Audio file not found: {audio_path}")
        else:
            assert audio_bytes is not None
            suffix = Path(filename).suffix if filename else ".wav"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix or ".wav") as tmp:
                tmp.write(audio_bytes)
                temp_path = Path(tmp.name)
            audio_path = temp_path

        segments_iter, info = model.transcribe(
            str(audio_path),
            language=normalized_lang,
            task="transcribe",
            beam_size=5,
        )
        segments_list = [
            {
                "start": round(float(seg.start), 2),
                "end": round(float(seg.end), 2),
                "text": seg.text.strip(),
            }
            for seg in segments_iter
        ]
        native_text = " ".join(s["text"] for s in segments_list if s["text"]).strip()

        detected = getattr(info, "language", None) or normalized_lang or "en"
        if detected not in SUPPORTED_LANGUAGES:
            detected = normalized_lang or "en"
        lang_prob = round(float(getattr(info, "language_probability", 0.9)), 4)
        duration = round(float(getattr(info, "duration", 0.0)), 2)

        if detected == "en":
            en_text = native_text
        else:
            en_segments_iter, _ = model.transcribe(
                str(audio_path),
                language=detected,
                task="translate",
                beam_size=5,
            )
            en_text = " ".join(seg.text.strip() for seg in en_segments_iter if seg.text.strip()).strip()

        return ASRResult(
            transcript_native=native_text,
            transcript_en=en_text,
            detected_language=detected,
            language_confidence=lang_prob,
            duration_seconds=duration,
            segments=segments_list,
            is_mock=False,
            model_name=f"faster-whisper-{model_size}",
        )
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)
