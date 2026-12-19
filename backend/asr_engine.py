"""Multilingual ASR & English Translation Engine (OpenVINO GenAI + faster-whisper fallback).

Supports en, hi, kn, ta, te, ml (plus auto-detect) and includes a
deterministic MOCK_ASR=1 offline fallback so tests run without downloading
model weights.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import io
import logging
import os
from pathlib import Path
import re
import time
from typing import Any
import unicodedata

import numpy as np

from backend.translator import translate_to_english

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "kn": "Kannada",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
}

INDIC_UNICODE_RANGES: dict[str, tuple[int, int]] = {
    "hi": (0x0900, 0x097F),
    "kn": (0x0C80, 0x0CFF),
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "ml": (0x0D00, 0x0D7F),
}

_REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OV_MODEL_DIR = _REPO_ROOT / "models" / "whisper-large-v3-turbo-int8-ov"
DEFAULT_OV_CACHE_DIR = _REPO_ROOT / "ov_cache"

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}
_OV_PIPELINE_CACHE: dict[str, tuple[Any, str]] = {}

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
    device: str = "cpu"
    processing_ms: float = 0.0
    translation_provider: str = "whisper-local"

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


def _sanitize_text(text: str | None) -> tuple[str, int]:
    """Strip Unicode replacement characters and normalize whitespace."""
    if not text:
        return "", 0
    removed = text.count("\ufffd")
    cleaned = text.replace("\ufffd", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, removed


def _has_looping_combining_marks(text: str, max_consecutive: int = 4) -> bool:
    """Return True if text contains >max_consecutive combining diacritics in a row."""
    streak = 0
    for ch in text:
        if unicodedata.category(ch).startswith("M"):
            streak += 1
            if streak > max_consecutive:
                return True
        else:
            streak = 0
    return False


def _has_char_repetition_loop(text: str, min_run: int = 8) -> bool:
    """Return True if any non-whitespace character repeats >= min_run times consecutively."""
    prev = ""
    run = 0
    for ch in text:
        if ch.isspace():
            prev = ""
            run = 0
            continue
        if ch == prev:
            run += 1
            if run >= min_run:
                return True
        else:
            prev = ch
            run = 1
    return False


def _is_valid_transcript_for_language(raw_text: str, lang: str | None) -> bool:
    """Validate Unicode integrity and script alignment for a transcribed string."""
    cleaned, removed_replacements = _sanitize_text(raw_text)
    if not cleaned:
        return False
    if removed_replacements > 2:
        return False
    if _has_looping_combining_marks(cleaned, max_consecutive=4):
        return False
    if _has_char_repetition_loop(cleaned, min_run=8):
        return False

    if lang in INDIC_UNICODE_RANGES:
        start, end = INDIC_UNICODE_RANGES[lang]
        non_ascii_letters = [
            ch for ch in cleaned
            if ord(ch) > 127 and unicodedata.category(ch)[0] in ("L", "M")
        ]
        target_chars = [ch for ch in non_ascii_letters if start <= ord(ch) <= end]
        if non_ascii_letters:
            invalid_ratio = 1.0 - (len(target_chars) / len(non_ascii_letters))
            if invalid_ratio > 0.40:
                return False
        else:
            ascii_letters = [ch for ch in cleaned if ch.isascii() and ch.isalpha()]
            if ascii_letters:
                return False
    elif lang == "en":
        all_letters = [ch for ch in cleaned if unicodedata.category(ch)[0] in ("L", "M")]
        non_latin = [ch for ch in all_letters if ord(ch) > 0x024F]
        if all_letters and (len(non_latin) / len(all_letters)) > 0.40:
            return False

    return True


def _is_valid_english_translation(raw_text: str) -> bool:
    """Verify translated text is readable Latin/English rather than Indic or mojibake."""
    cleaned, removed_replacements = _sanitize_text(raw_text)
    if not cleaned or removed_replacements > 2:
        return False
    if _has_looping_combining_marks(cleaned, max_consecutive=4):
        return False
    if _has_char_repetition_loop(cleaned, min_run=8):
        return False

    all_letters = [ch for ch in cleaned if unicodedata.category(ch)[0] in ("L", "M")]
    if not all_letters:
        return False
    ascii_letters = [ch for ch in all_letters if ch.isascii() and ch.isalpha()]
    return (len(ascii_letters) / len(all_letters)) >= 0.70


def _normalize_audio_array(audio: np.ndarray) -> np.ndarray:
    """Ensure 1D float32 mono array normalized within [-1.0, 1.0]."""
    arr = np.asarray(audio, dtype=np.float32)
    if arr.ndim > 1:
        arr = np.mean(arr, axis=-1, dtype=np.float32)
    arr = np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=-1.0).astype(np.float32, copy=False)
    if arr.size == 0:
        return arr
    peak = float(np.max(np.abs(arr)))
    if peak > 1.0:
        arr = (arr / peak).astype(np.float32, copy=False)
    return np.ascontiguousarray(arr, dtype=np.float32)


def _decode_audio_with_av(source: Any) -> np.ndarray:
    """Decode audio stream via PyAV (no external ffmpeg.exe required) to 16 kHz mono float32."""
    import av

    resampler = av.audio.resampler.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []
    with av.open(source) as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError("No audio stream found in input media.")
        for frame in container.decode(audio_streams[0]):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray()
                if arr.size > 0:
                    chunks.append(arr[0])
        for resampled in resampler.resample(None):
            arr = resampled.to_ndarray()
            if arr.size > 0:
                chunks.append(arr[0])

    if not chunks:
        raise ValueError("Decoded audio contains zero samples.")
    return _normalize_audio_array(np.concatenate(chunks))


def _decode_audio_with_soundfile(source: Any) -> np.ndarray:
    """Fallback decoder using soundfile + scipy.signal.resample_poly."""
    import soundfile as sf
    from scipy.signal import resample_poly
    import math

    data, sample_rate = sf.read(source, dtype="float32", always_2d=False)
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim > 1:
        arr = np.mean(arr, axis=1, dtype=np.float32)
    if sample_rate != 16000 and arr.size > 0:
        gcd = math.gcd(16000, int(sample_rate))
        up = 16000 // gcd
        down = int(sample_rate) // gcd
        arr = resample_poly(arr, up, down).astype(np.float32)
    if arr.size == 0:
        raise ValueError("Decoded audio contains zero samples.")
    return _normalize_audio_array(arr)


def decode_audio_to_16k_mono(
    audio_bytes: bytes | None = None,
    file_path: str | Path | None = None,
) -> np.ndarray:
    """Decode audio_bytes or file_path into a 16 kHz mono float32 array in [-1.0, 1.0]."""
    if file_path is not None:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")
        try:
            return _decode_audio_with_av(str(path))
        except Exception as av_err:
            logger.debug("PyAV decode failed for %s (%s); trying soundfile fallback.", path, av_err)
            return _decode_audio_with_soundfile(str(path))

    if audio_bytes is None or len(audio_bytes) == 0:
        raise ValueError("Audio payload is empty.")

    try:
        return _decode_audio_with_av(io.BytesIO(audio_bytes))
    except Exception as av_err:
        logger.debug("PyAV bytes decode failed (%s); trying soundfile fallback.", av_err)
        return _decode_audio_with_soundfile(io.BytesIO(audio_bytes))


def _get_ov_model_dir() -> Path:
    return Path(os.environ.get("OV_WHISPER_MODEL_PATH", str(DEFAULT_OV_MODEL_DIR)))


def _get_ov_cache_dir() -> Path:
    return Path(os.environ.get("OV_CACHE_DIR", str(DEFAULT_OV_CACHE_DIR)))


def _get_ov_pipeline() -> tuple[Any, str] | tuple[None, None]:
    """Load and cache OpenVINO GenAI WhisperPipeline (GPU first, CPU fallback)."""
    model_dir = _get_ov_model_dir()
    cache_key = str(model_dir.resolve())
    if cache_key in _OV_PIPELINE_CACHE:
        return _OV_PIPELINE_CACHE[cache_key]

    if not model_dir.is_dir() or not (model_dir / "openvino_encoder_model.xml").is_file():
        logger.warning("OpenVINO Whisper model directory not found at %s; will use fallback.", model_dir)
        return None, None

    try:
        import openvino_genai as ov_genai
    except Exception as exc:
        logger.warning("openvino_genai unavailable (%s); will use fallback.", exc)
        return None, None

    cache_dir = _get_ov_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)

    preferred = os.environ.get("OV_WHISPER_DEVICE", "").strip().upper()
    devices = [preferred, "CPU"] if preferred and preferred != "CPU" else (
        ["CPU"] if preferred == "CPU" else ["GPU", "CPU"]
    )

    last_err: Exception | None = None
    for device in devices:
        try:
            t0 = time.perf_counter()
            pipe = ov_genai.WhisperPipeline(str(model_dir), device, CACHE_DIR=str(cache_dir))
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            logger.info("Loaded OpenVINO WhisperPipeline on %s in %.1f ms (cache=%s)", device, elapsed_ms, cache_dir)
            _OV_PIPELINE_CACHE[cache_key] = (pipe, device)
            return pipe, device
        except Exception as exc:
            last_err = exc
            logger.warning("Failed to initialize OpenVINO WhisperPipeline on %s: %s", device, exc)

    logger.warning("All OpenVINO WhisperPipeline devices failed (%s); using fallback.", last_err)
    return None, None


def preload_asr_model() -> str | None:
    """Warm up the OpenVINO ASR pipeline at startup when MOCK_ASR is disabled."""
    if is_mock_asr_enabled():
        return None
    pipe, device = _get_ov_pipeline()
    return device if pipe is not None else None


def _get_whisper_model(model_size: str, device: str, compute_type: str) -> Any:
    cache_key = (model_size, device, compute_type)
    if cache_key not in _MODEL_CACHE:
        from faster_whisper import WhisperModel  # lazy import for offline/mock safety

        try:
            _MODEL_CACHE[cache_key] = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                local_files_only=True,
            )
        except Exception:
            _MODEL_CACHE[cache_key] = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
            )
    return _MODEL_CACHE[cache_key]


def _build_ov_config(
    pipe: Any,
    language: str | None,
    task: str,
    greedy_retry: bool = False,
) -> Any:
    config = pipe.get_generation_config()
    if language and language in SUPPORTED_LANGUAGES:
        config.language = f"<|{language}|>"
    else:
        try:
            config.language = None
        except Exception:
            pass
    config.task = task
    config.return_timestamps = task == "transcribe"
    config.max_new_tokens = 256
    config.no_repeat_ngram_size = 0
    config.repetition_penalty = 1.05 if greedy_retry else 1.0
    if greedy_retry:
        config.num_beams = 1
        config.do_sample = False
    return config


def _extract_ov_output(
    res: Any,
    fallback_duration: float,
) -> tuple[str, list[dict[str, Any]]]:
    segments_list: list[dict[str, Any]] = []
    chunks = getattr(res, "chunks", None)
    if chunks:
        for chunk in chunks:
            clean_chunk, _ = _sanitize_text(getattr(chunk, "text", ""))
            if clean_chunk:
                segments_list.append(
                    {
                        "start": round(float(getattr(chunk, "start_ts", 0.0)), 2),
                        "end": round(float(getattr(chunk, "end_ts", fallback_duration)), 2),
                        "text": clean_chunk,
                    }
                )

    texts = getattr(res, "texts", None) or []
    raw_joined = " ".join(str(t) for t in texts if t)
    clean_text, _ = _sanitize_text(raw_joined)
    if not clean_text and segments_list:
        clean_text = " ".join(s["text"] for s in segments_list).strip()
    if clean_text and not segments_list:
        segments_list = [{"start": 0.0, "end": fallback_duration, "text": clean_text}]
    return clean_text, segments_list


def _infer_language_from_script(text: str) -> str | None:
    """Infer an Indic language code from Unicode script blocks when auto-detect is ambiguous."""
    if not text:
        return None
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


_HINDI_FUNCTION_WORDS: frozenset[str] = frozenset({
    "है", "हैं", "में", "को", "से", "के", "का", "की", "मेरा", "मेरे",
    "और", "ने", "पर", "रहा", "रही", "किया", "कर", "नहीं", "यह", "था", "थी",
})

_KANNADA_DEVANAGARI_MARKERS: tuple[str, ...] = (
    "नन्न", "हेसरु", "हे सरू", "रल्ली", "माडी", "हाकि", "विद्यार्थिग", "बेदरिके",
)


def _has_kannada_devanagari_markers(text: str) -> bool:
    return any(marker in text for marker in _KANNADA_DEVANAGARI_MARKERS)


def _looks_like_non_hindi_in_devanagari(text: str) -> bool:
    """Detect non-Hindi Indic speech (e.g. Kannada) transliterated into Devanagari."""
    if not text:
        return False
    if _has_kannada_devanagari_markers(text):
        return True
    dev_words = set(re.findall(r"[\u0900-\u097F]+", text))
    if not dev_words:
        return False
    return not any(word in _HINDI_FUNCTION_WORDS for word in dev_words)


def _detect_supported_language_fw(
    audio_np: np.ndarray,
    exclude: set[str] | None = None,
) -> tuple[str, float] | None:
    """Run faster-whisper language detection restricted to SUPPORTED_LANGUAGES."""
    try:
        model_size = os.environ.get("WHISPER_MODEL_SIZE", "small")
        device = os.environ.get("WHISPER_DEVICE", "cpu")
        compute_type = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
        model = _get_whisper_model(model_size, device, compute_type)
        _, _, all_probs = model.detect_language(audio_np)
        candidates = [
            (lang, float(prob))
            for lang, prob in all_probs
            if lang in SUPPORTED_LANGUAGES and (not exclude or lang not in exclude)
        ]
        if candidates:
            best_lang, best_prob = max(candidates, key=lambda item: item[1])
            return best_lang, round(best_prob, 4)
    except Exception as exc:
        logger.warning("faster-whisper detect_language failed: %s", exc)
    return None


def _resolve_ov_language(
    res: Any,
    requested_lang: str | None,
    text: str = "",
) -> tuple[str, float]:
    if requested_lang is not None:
        return requested_lang, 0.96
    raw_lang = getattr(res, "language", None)
    if isinstance(raw_lang, str):
        cleaned = raw_lang.strip().lower().strip("<|>")
        if cleaned in SUPPORTED_LANGUAGES:
            scores = getattr(res, "scores", None)
            conf = 0.96
            if scores and len(scores) > 0:
                try:
                    conf = round(float(max(0.0, min(1.0, scores[0]))), 4)
                except (TypeError, ValueError):
                    conf = 0.96
            return cleaned, conf
    inferred = _infer_language_from_script(text)
    if inferred is not None:
        return inferred, 0.85
    return "en", 0.85


def _faster_whisper_run(
    audio_np: np.ndarray,
    language: str | None,
    task: str,
    beam_size: int = 1,
) -> tuple[str, list[dict[str, Any]], str, float, str]:
    model_size = os.environ.get("WHISPER_MODEL_SIZE", "small")
    device = os.environ.get("WHISPER_DEVICE", "cpu")
    compute_type = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
    model = _get_whisper_model(model_size, device, compute_type)

    segments_iter, info = model.transcribe(
        audio_np,
        language=language,
        task=task,
        beam_size=beam_size,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    segments_list = []
    for seg in segments_iter:
        clean_seg, _ = _sanitize_text(seg.text)
        if clean_seg:
            segments_list.append(
                {
                    "start": round(float(seg.start), 2),
                    "end": round(float(seg.end), 2),
                    "text": clean_seg,
                }
            )
    text = " ".join(s["text"] for s in segments_list).strip()
    detected = getattr(info, "language", None) or language or "en"
    if detected not in SUPPORTED_LANGUAGES:
        detected = language or "en"
    lang_prob = round(float(getattr(info, "language_probability", 0.9)), 4)
    return text, segments_list, detected, lang_prob, f"faster-whisper-{model_size}"


def _mock_transcribe(
    audio_bytes: bytes | None,
    file_path: str | Path | None,
    language: str | None,
    filename: str | None,
    text_hint: str | None,
) -> ASRResult:
    t0 = time.perf_counter()
    resolved_lang = language
    if resolved_lang is None:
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
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return ASRResult(
        transcript_native=native_text,
        transcript_en=en_text,
        detected_language=resolved_lang,
        language_confidence=0.98 if language else 0.94,
        duration_seconds=duration,
        segments=[{"start": 0.0, "end": duration, "text": native_text}],
        is_mock=True,
        model_name="mock-faster-whisper",
        device="mock",
        processing_ms=elapsed_ms,
        translation_provider="passthrough-en" if resolved_lang == "en" else "mock-translator",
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
    downloading or loading model weights.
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

    t_start = time.perf_counter()

    if audio_bytes is None and file_path is None:
        if text_hint and text_hint.strip():
            clean_hint, _ = _sanitize_text(text_hint)
            resolved = normalized_lang or _infer_language_from_script(clean_hint) or "en"
            en_text = clean_hint
            translation_provider = "passthrough-en"
            if resolved != "en":
                try:
                    tr = translate_to_english(clean_hint, source_language=resolved, mock=False)
                    if not tr.is_fallback and _is_valid_english_translation(tr.translated_text):
                        en_text = tr.translated_text
                        translation_provider = tr.provider
                    else:
                        translation_provider = tr.provider
                except Exception as exc:
                    logger.warning("Typed text translation failed (%s); keeping native text.", exc)
                    translation_provider = "whisper-fallback"
            return ASRResult(
                transcript_native=clean_hint,
                transcript_en=en_text,
                detected_language=resolved,
                language_confidence=1.0 if normalized_lang else 0.9,
                duration_seconds=0.0,
                segments=[{"start": 0.0, "end": 0.0, "text": clean_hint}],
                is_mock=False,
                model_name="text-intake",
                device="cpu",
                processing_ms=round((time.perf_counter() - t_start) * 1000.0, 2),
                translation_provider=translation_provider,
            )
        raise ValueError("Either audio_bytes or file_path must be provided")

    audio_np = decode_audio_to_16k_mono(audio_bytes=audio_bytes, file_path=file_path)
    duration = round(float(audio_np.size) / 16000.0, 2)
    audio_list = audio_np.tolist()

    ov_pipe, ov_device = _get_ov_pipeline()

    native_text = ""
    segments_list: list[dict[str, Any]] = []
    detected = normalized_lang or "en"
    lang_prob = 0.95
    model_name = "openvino-whisper-large-v3-turbo-int8"
    active_device = ov_device or "CPU"
    used_ov_native = False

    if ov_pipe is not None:
        try:
            cfg = _build_ov_config(ov_pipe, normalized_lang, task="transcribe", greedy_retry=False)
            res = ov_pipe.generate(audio_list, cfg)
            raw_texts = getattr(res, "texts", None) or []
            raw_joined = " ".join(str(t) for t in raw_texts if t)
            native_text, segments_list = _extract_ov_output(res, duration)
            detected, lang_prob = _resolve_ov_language(
                res, normalized_lang, text=raw_joined or native_text
            )
            check_lang = normalized_lang or detected

            if _is_valid_transcript_for_language(raw_joined or native_text, check_lang):
                used_ov_native = True
            else:
                logger.warning(
                    "OpenVINO pass 1 produced invalid/garbled output for lang=%s; retrying with greedy decoding.",
                    check_lang,
                )
                retry_cfg = _build_ov_config(ov_pipe, check_lang, task="transcribe", greedy_retry=True)
                retry_res = ov_pipe.generate(audio_list, retry_cfg)
                retry_raw = " ".join(str(t) for t in (getattr(retry_res, "texts", None) or []) if t)
                retry_text, retry_segments = _extract_ov_output(retry_res, duration)
                retry_detected, retry_prob = _resolve_ov_language(
                    retry_res, normalized_lang, text=retry_raw or retry_text
                )
                retry_check_lang = normalized_lang or retry_detected
                if _is_valid_transcript_for_language(retry_raw or retry_text, retry_check_lang):
                    native_text = retry_text
                    segments_list = retry_segments
                    detected, lang_prob = retry_detected, retry_prob
                    used_ov_native = True

            if (
                used_ov_native
                and normalized_lang is None
                and detected == "hi"
                and _looks_like_non_hindi_in_devanagari(native_text)
            ):
                locked_lang: str | None = None
                locked_prob = 0.92
                if _has_kannada_devanagari_markers(native_text):
                    locked_lang = "kn"
                else:
                    fw_det = _detect_supported_language_fw(audio_np)
                    if fw_det is not None:
                        locked_lang, locked_prob = fw_det
                if locked_lang and locked_lang != "hi":
                    logger.info(
                        "Auto-detect Devanagari output matched non-Hindi markers; re-transcribing with locked language=%s.",
                        locked_lang,
                    )
                    locked_cfg = _build_ov_config(ov_pipe, locked_lang, task="transcribe", greedy_retry=False)
                    locked_res = ov_pipe.generate(audio_list, locked_cfg)
                    locked_raw = " ".join(str(t) for t in (getattr(locked_res, "texts", None) or []) if t)
                    locked_text, locked_segments = _extract_ov_output(locked_res, duration)
                    if not _is_valid_transcript_for_language(locked_raw or locked_text, locked_lang):
                        locked_retry_cfg = _build_ov_config(ov_pipe, locked_lang, task="transcribe", greedy_retry=True)
                        locked_res = ov_pipe.generate(audio_list, locked_retry_cfg)
                        locked_raw = " ".join(str(t) for t in (getattr(locked_res, "texts", None) or []) if t)
                        locked_text, locked_segments = _extract_ov_output(locked_res, duration)
                    if _is_valid_transcript_for_language(locked_raw or locked_text, locked_lang):
                        native_text = locked_text
                        segments_list = locked_segments
                        detected = locked_lang
                        lang_prob = max(locked_prob, 0.85)
        except Exception as exc:
            logger.warning("OpenVINO transcribe failed (%s); falling back to faster-whisper.", exc)

    if not used_ov_native:
        logger.warning("Falling back to faster-whisper for native transcription (lang=%s).", normalized_lang)
        fw_text, fw_segments, fw_lang, fw_prob, fw_name = _faster_whisper_run(
            audio_np,
            language=normalized_lang,
            task="transcribe",
            beam_size=1,
        )
        check_lang = normalized_lang or fw_lang
        if _is_valid_transcript_for_language(fw_text, check_lang) or not native_text:
            native_text = fw_text
            segments_list = fw_segments
            detected = normalized_lang or fw_lang
            lang_prob = fw_prob
            model_name = fw_name
            active_device = os.environ.get("WHISPER_DEVICE", "cpu")

    if not _is_valid_transcript_for_language(native_text, normalized_lang or detected):
        # Never propagate mojibake or looping marks downstream.
        cleaned_native, _ = _sanitize_text(native_text)
        if _has_looping_combining_marks(cleaned_native) or _has_char_repetition_loop(cleaned_native):
            native_text = (text_hint or "").strip()
            segments_list = [{"start": 0.0, "end": duration, "text": native_text}] if native_text else []

    translation_provider = "passthrough-en"
    if detected == "en":
        en_text = native_text
    else:
        en_text = ""
        translation_provider = "whisper-local"
        if native_text.strip():
            try:
                tr = translate_to_english(native_text, source_language=detected, mock=False)
                if not tr.is_fallback and _is_valid_english_translation(tr.translated_text):
                    en_text = tr.translated_text
                    translation_provider = tr.provider
                    logger.info(
                        "Translated transcript via %s in %.1f ms (lang=%s).",
                        tr.provider,
                        tr.latency_ms,
                        detected,
                    )
                elif not tr.is_fallback:
                    logger.warning(
                        "Translation provider %s returned invalid English text; falling back to Whisper translate.",
                        tr.provider,
                    )
            except Exception as exc:
                logger.warning("translate_to_english failed (%s); falling back to Whisper translate.", exc)

        if not en_text and ov_pipe is not None:
            try:
                tr_cfg = _build_ov_config(ov_pipe, detected, task="translate", greedy_retry=False)
                tr_res = ov_pipe.generate(audio_list, tr_cfg)
                tr_raw = " ".join(str(t) for t in (getattr(tr_res, "texts", None) or []) if t)
                tr_clean, _ = _sanitize_text(tr_raw)
                if _is_valid_english_translation(tr_clean):
                    en_text = tr_clean
                    translation_provider = "whisper-local"
            except Exception as exc:
                logger.warning("OpenVINO translate failed (%s); falling back to faster-whisper.", exc)

        if not _is_valid_english_translation(en_text):
            try:
                fw_en, _, _, _, _ = _faster_whisper_run(
                    audio_np,
                    language=detected,
                    task="translate",
                    beam_size=1,
                )
                if _is_valid_english_translation(fw_en):
                    en_text = fw_en
                    translation_provider = "whisper-local"
            except Exception as exc:
                logger.warning("Fallback faster-whisper translate failed: %s", exc)

        if not en_text:
            en_text = native_text
            translation_provider = "whisper-fallback"

    processing_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    return ASRResult(
        transcript_native=native_text,
        transcript_en=en_text,
        detected_language=detected,
        language_confidence=lang_prob,
        duration_seconds=duration,
        segments=segments_list,
        is_mock=False,
        model_name=model_name,
        device=active_device,
        processing_ms=processing_ms,
        translation_provider=translation_provider,
    )
