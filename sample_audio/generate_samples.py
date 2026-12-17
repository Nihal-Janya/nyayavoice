"""Generate 6 multilingual MP3 sample clips using gTTS and emit manifest.json.

Saves identical MP3 clips to both:
- sample_audio/<filename>.mp3
- frontend/public/sample_audio/<filename>.mp3

And writes:
- frontend/public/sample_audio/manifest.json
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from gtts import gTTS

ROOT_DIR = Path(__file__).resolve().parents[1]
SAMPLE_AUDIO_DIR = ROOT_DIR / "sample_audio"
FRONTEND_SAMPLE_DIR = ROOT_DIR / "frontend" / "public" / "sample_audio"
MANIFEST_PATH = FRONTEND_SAMPLE_DIR / "manifest.json"

SAMPLE_CLIPS: list[dict[str, str]] = [
    {
        "id": "en_zero_fir",
        "filename": "en_zero_fir.mp3",
        "label": "English — Zero FIR Robbery Complaint (BNSS Sec. 173)",
        "language": "en",
        "track_hint": "BNSS_EFIR",
        "text": (
            "My name is Rajesh Kumar, phone 9876543210. Yesterday night around 10 PM "
            "near MG Road Metro Station, two men snatched my mobile phone and threatened me. "
            "I want to register a Zero FIR."
        ),
    },
    {
        "id": "hi_posh",
        "filename": "hi_posh.mp3",
        "label": "हिन्दी — कार्यस्थल उत्पीड़न शिकायत (POSH Act 2013)",
        "language": "hi",
        "track_hint": "POSH",
        "text": (
            "मेरा नाम प्रिया शर्मा है, फोन 9811223344। मेरे कार्यालय में वरिष्ठ प्रबंधक "
            "पिछले दो सप्ताह से अवांछित टिप्पणियां और अनुचित व्यवहार कर रहे हैं।"
        ),
    },
    {
        "id": "kn_ragging",
        "filename": "kn_ragging.mp3",
        "label": "ಕನ್ನಡ — ಹಾಸ್ಟೆಲ್ ರ್ಯಾಗಿಂಗ್ ದೂರು (UGC Anti-Ragging)",
        "language": "kn",
        "track_hint": "RAGGING",
        "text": (
            "ನನ್ನ ಹೆಸರು ಕಿರಣ್, ಹಾಸ್ಟೆಲ್ ರೂಮ್ 204 ರಲ್ಲಿ ಹಿರಿಯ ವಿದ್ಯಾರ್ಥಿಗಳು "
            "ನನ್ನನ್ನು ರಾತ್ರಿ ರ್ಯಾಗಿಂಗ್ ಮಾಡಿ ಬೆದರಿಕೆ ಹಾಕಿದ್ದಾರೆ."
        ),
    },
    {
        "id": "ta_theft",
        "filename": "ta_theft.mp3",
        "label": "தமிழ் — வீட்டுத் திருட்டு புகார் (BNSS Zero FIR)",
        "language": "ta",
        "track_hint": "BNSS_EFIR",
        "text": (
            "என் பெயர் அருண், தொலைபேசி 9444112233. நேற்று இரவு என் வீட்டில் "
            "திருட்டு நடந்தது, நகை மற்றும் பணம் திருடப்பட்டது."
        ),
    },
    {
        "id": "te_posh",
        "filename": "te_posh.mp3",
        "label": "తెలుగు — కార్యాలయ వేధింపుల ఫిర్యాదు (POSH Act 2013)",
        "language": "te",
        "track_hint": "POSH",
        "text": (
            "నా పేరు స్వాతి, నా కార్యాలయంలో మేనేజర్ నన్ను వేధిస్తున్నారు "
            "మరియు ఫిర్యాదు చేస్తే ఉద్యోగం తీసేస్తామని బెదిరిస్తున్నారు."
        ),
    },
    {
        "id": "ml_ragging",
        "filename": "ml_ragging.mp3",
        "label": "മലയാളം — ഹോസ്റ്റൽ റാഗിംഗ് പരാതി (UGC Anti-Ragging)",
        "language": "ml",
        "track_hint": "RAGGING",
        "text": (
            "എന്റെ പേര് അമൽ, കോളേജ് ഹോസ്റ്റലിൽ സീനിയർ വിദ്യാർത്ഥികൾ "
            "എന്നെ റാഗിംഗ് ചെയ്യുകയും ശാരീരികമായി ഉപദ്രവിക്കുകയും ചെയ്തു."
        ),
    },
]


def generate_all_samples() -> list[dict[str, Any]]:
    """Generate MP3 clips via gTTS, mirror to frontend/public/sample_audio, and write manifest.json."""
    SAMPLE_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    FRONTEND_SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, Any]] = []

    for clip in SAMPLE_CLIPS:
        target_sample = SAMPLE_AUDIO_DIR / clip["filename"]
        target_frontend = FRONTEND_SAMPLE_DIR / clip["filename"]

        tts = gTTS(text=clip["text"], lang=clip["language"], slow=False)
        tts.save(str(target_sample))
        shutil.copy2(target_sample, target_frontend)

        manifest.append(
            {
                "id": clip["id"],
                "label": clip["label"],
                "language": clip["language"],
                "track_hint": clip["track_hint"],
                "file_url": f"/sample_audio/{clip['filename']}",
            }
        )
        size_kb = target_sample.stat().st_size / 1024.0
        print(f"[OK] Generated {clip['filename']} ({size_kb:.1f} KB) -> {target_sample} & {target_frontend}")

    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] Wrote manifest ({len(manifest)} entries) -> {MANIFEST_PATH}")
    return manifest


if __name__ == "__main__":
    generate_all_samples()
