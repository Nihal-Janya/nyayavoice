"""Offline unit tests for backend/translator.py provider cascade & LRU caching."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backend.translator as translator_mod
from backend.translator import TranslationResult, clear_translation_cache, translate_to_english


@pytest.fixture(autouse=True)
def clean_cache_and_env(monkeypatch: pytest.MonkeyPatch):
    clear_translation_cache()
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("BHASINI_API_KEY", raising=False)
    monkeypatch.delenv("DISABLE_EXTERNAL_TRANSLATE", raising=False)
    monkeypatch.setenv("MOCK_ASR", "0")
    yield
    clear_translation_cache()


def test_empty_and_english_passthrough() -> None:
    empty_res = translate_to_english("   ", source_language="kn", mock=False)
    assert isinstance(empty_res, TranslationResult)
    assert empty_res.provider == "passthrough-en"
    assert empty_res.is_fallback is False

    en_res = translate_to_english(
        "My phone was snatched near Majestic bus stand.",
        source_language="en",
        mock=False,
    )
    assert en_res.provider == "passthrough-en"
    assert en_res.target_language == "en"
    assert en_res.translated_text == "My phone was snatched near Majestic bus stand."
    assert en_res.is_fallback is False

    auto_en_res = translate_to_english(
        "Burglars broke into my house yesterday night.",
        source_language="auto",
        mock=False,
    )
    assert auto_en_res.provider == "passthrough-en"
    assert auto_en_res.is_fallback is False


def test_mock_mode_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_ASR", "1")
    res = translate_to_english(
        "ಮೆಜೆಸ್ಟಿಕ್ ಹತ್ತಿರ ನನ್ನ ಫೋನ್ ಕಸಿದುಕೊಂಡರು.",
        source_language="kn",
    )
    assert isinstance(res, TranslationResult)
    assert res.provider == "mock-translator"
    assert res.target_language == "en"
    assert res.is_fallback is False
    assert res.translated_text.strip() != ""


def test_cascade_falls_back_to_whisper_when_keys_absent_and_external_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DISABLE_EXTERNAL_TRANSLATE", "1")
    text = "मेरा मोबाइल फोन चोरी हो गया है।"
    res = translate_to_english(text, source_language="hi", mock=False)
    assert res.provider == "whisper-fallback"
    assert res.is_fallback is True
    assert res.translated_text == text
    assert res.source_language == "hi"
    assert res.target_language == "en"


def test_cascade_handles_failing_providers_and_falls_back_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "fake-sarvam-key")
    monkeypatch.setenv("BHASINI_API_KEY", "fake-bhasini-key")

    text = "ನನ್ನ ಬ್ಯಾಂಕ್ ಖಾತೆಯಿಂದ ಹಣ ಕಳವಾಗಿದೆ."

    with (
        patch("urllib.request.urlopen", side_effect=OSError("Network unreachable")),
        patch("deep_translator.GoogleTranslator", side_effect=RuntimeError("Translate blocked")),
    ):
        res = translate_to_english(text, source_language="kn", mock=False)

    assert res.provider == "whisper-fallback"
    assert res.is_fallback is True
    assert res.translated_text == text


def test_cascade_uses_deep_translator_tier3_when_no_api_keys() -> None:
    mock_instance = MagicMock()
    mock_instance.translate.return_value = "My phone was snatched near Majestic."

    with patch("deep_translator.GoogleTranslator", return_value=mock_instance) as mock_cls:
        res = translate_to_english(
            "ಮೆಜೆಸ್ಟಿಕ್ ಹತ್ತಿರ ನನ್ನ ಫೋನ್ ಕಸಿದುಕೊಂಡರು.",
            source_language="kn",
            mock=False,
        )

    assert res.is_fallback is False
    assert res.translated_text == "My phone was snatched near Majestic."
    assert res.target_language == "en"
    assert mock_cls.called
    assert mock_instance.translate.call_count == 1


def test_lru_cache_hits_on_repeated_call() -> None:
    mock_instance = MagicMock()

    def slow_translate(txt: str) -> str:
        time.sleep(0.02)
        return "Senior students are ragging freshers in the hostel."

    mock_instance.translate.side_effect = slow_translate
    text = "ಹಾಸ್ಟೆಲ್‌ನಲ್ಲಿ ಸೀನಿಯರ್ ವಿದ್ಯಾರ್ಥಿಗಳು ರ್ಯಾಗಿಂಗ್ ಮಾಡುತ್ತಿದ್ದಾರೆ."

    with patch("deep_translator.GoogleTranslator", return_value=mock_instance):
        first = translate_to_english(text, source_language="kn", mock=False)
        t0 = time.perf_counter()
        second = translate_to_english(text, source_language="kn", mock=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert first.is_fallback is False
    assert second.translated_text == first.translated_text
    assert second.provider == first.provider
    assert mock_instance.translate.call_count == 1
    assert elapsed_ms < 5.0
    assert second.latency_ms < 1.0
