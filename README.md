# ⚖️ NyayaVoice

### *Justice shouldn't wait for fluency.*

**A privacy-first, multilingual voice complaint intake, cryptographic evidence sealing, and statutory escalation platform built for Indian legal workflows.**

[Features](#-key-features) • [Architecture](#-system-architecture) • [Legal Framework](#-statutory--legal-framework) • [Quick Start](#-quick-start) • [API Reference](#-api-reference) • [Testing](#-testing--benchmarks)

## 📖 Overview

**NyayaVoice** bridges the gap between spoken testimony and enforceable legal action. Citizens and students can speak or type complaints naturally across **6 Indian languages**—without navigating legal jargon or police station jurisdiction.

The moment audio is received, NyayaVoice seals the raw bytes with a **SHA-256 cryptographic certificate** under **BSA Section 63(4)(c)**, transcribes it **locally on-device** using **OpenVINO GenAI** (`whisper-large-v3-turbo-int8-ov` on Intel Arc GPU / NPU / CPU), masks sensitive personal identifiers under **POSH Section 16**, classifies the report into its statutory track, generates a structured legal draft, and enforces fixed statutory deadlines backed by an append-only audit log.

## 🌐 Supported Languages

| Code | Language | Native Script | Mode | 
| ----- | ----- | ----- | ----- | 
| `en` | English | English | Direct transcription | 
| `hi` | Hindi | हिन्दी | Native script + English legal translation | 
| `kn` | Kannada | ಕನ್ನಡ | Native script + English legal translation | 
| `ta` | Tamil | தமிழ் | Native script + English legal translation | 
| `te` | Telugu | తెలుగు | Native script + English legal translation | 
| `ml` | Malayalam | മലയാളം | Native script + English legal translation | 
| `auto` | Auto-Detect | Automatic | Dynamic script & language detection | 

## ✨ Key Features

### 1. Edge-Accelerated Multilingual ASR (Zero Cloud Leakage)

* **Local Hardware Acceleration:** Runs `OpenVINO/whisper-large-v3-turbo-int8-ov` locally on **Intel Arc GPU** (with automatic `ov_cache` kernel compilation caching and CPU fallback), keeping sensitive harassment and criminal recordings completely on-device.

* **In-Process Media Decoding:** Uses `PyAV` (`av`) to decode `.webm`, `.mp3`, `.wav`, `.ogg`, and `.m4a` streams directly to 16 kHz mono `float32` without requiring an external `ffmpeg` binary.

* **Indic Script Integrity Guards:** Protects 3-byte UTF-8 Indic BPE sequences against repetition loops and cross-script transliteration drift, with automatic `faster-whisper` and offline `MOCK_ASR=1` fallbacks.

### 2. BSA Section 63(4)(c) Cryptographic Evidence Sealing

* Computes a lowercase 64-character **SHA-256 digest** of raw audio bytes *prior* to transcription or PII masking.

* Mints a downloadable `BSA63-...` JSON forensic certificate containing UTC timestamps, byte size, MIME type, and chain-of-custody metadata.

* Exposes a live verification endpoint (`GET /api/complaints/{id}/forensics`) to detect even a single-bit modification.

### 3. Dual-Tier PII Masking & Citizen Privacy Isolation

* **Standard Tier (All Tracks):** Automatically redacts phone numbers, emails, Aadhaar numbers, PAN cards, IFSC codes, UPI IDs, and vehicle registration numbers.

* **Strict Tier (`POSH` & `RAGGING`):** Enforces **POSH Section 16** confidentiality by additionally masking complainant/accused names, Roll/USN/Employee IDs, and compound hostel/room/department locations.

* **Strict Data Isolation:** Citizens never query the global complaint registry. The **Track My Case** modal only accepts a specific Case Reference ID (plus private browser-local `localStorage` receipts), while the **Authority Portal** is protected behind a passcode access gate.

### 4. Deterministic Statutory Escalation Engine

* **Zero-Hallucination Routing:** Evaluates weighted multilingual keywords and regex patterns from `backend/rules_config.json` across both English translations and native scripts with deterministic priority tie-breaking (`POSH > RAGGING > BNSS_EFIR`).

* **7-State Legal Workflow:** Enforces transitions across `DRAFT_UNSIGNED`, `REGISTERED`, `PRELIM_ENQUIRY_14D`, `ESCALATED_L2`, `ESCALATED_SP`, `SIGNATURE_EXPIRED`, and `RESOLVED`.

* **Immutable Audit Trail:** SQLAlchemy `before_update` and `before_delete` hooks enforce a strictly append-only `AuditLog` table.

### 5. Editorial Civic-Justice Frontend & Tactile Motion

* Built with **React 18**, **Vite**, **Tailwind CSS**, **Motion**, and **Sonner**, split into three focused views: **Home**, **File Report**, and passcode-gated **Authority Operations**.

* Features 10 custom GPU-composited micro-interaction primitives (`ToggleSquash`, `HoldToConfirmButton`, `MagneticButton`, `PillTabs`, `SkeletonHandoff`, `MorphProgressButton`, `OriginMenu`, `SearchExpand`, `HashDecodeText`, and `RollingNumber`) with full `prefers-reduced-motion` support.

* Includes a discreet, toggleable **Demo & Time-Warp Dock** (hidden by default) for loading 6-language sample audio clips and fast-forwarding statutory clocks (`+25h`, `+73h`, `+15d`, `+91d`) or simulating officer refusal.

## 📜 Statutory & Legal Framework

| Legal Instrument | Provision | Statutory Mandate / SLA | NyayaVoice Enforcement | 
| ----- | ----- | ----- | ----- | 
| **BNSS, 2023** | Sec. 173(1) | Zero FIR regardless of jurisdiction; 24h transfer | Auto-routed to `BNSS_EFIR` with 24h active SLA | 
| **BNSS, 2023** | Sec. 173(1)(ii) | 72-hour informant signature window for e-FIR | Starts in `DRAFT_UNSIGNED`; Hold-to-Sign → `REGISTERED` or `SIGNATURE_EXPIRED` | 
| **BNSS, 2023** | Sec. 173(1) Proviso | Woman officer recording for specified offences | Auto-flags `is_woman_victim` & displays Woman Officer assurance | 
| **BNSS, 2023** | Sec. 173(3) | 14-day preliminary enquiry (requires DSP permission) | Transition to `PRELIM_ENQUIRY_14D` blocked unless `dsp_approved=true` | 
| **BNSS, 2023** | Sec. 173(4) | Escalation to Superintendent of Police on refusal | `officer_refused=true` → `ESCALATED_SP` + downloadable SP Dossier | 
| **BSA, 2023** | Sec. 63(4)(c) | Electronic record hash certification | Pre-ASR SHA-256 seal + `/forensics` integrity verification | 
| **POSH Act, 2013** | Sec. 9, 11(4), 13, 16 | 7d notice / 10d reply / 90d inquiry / 10d report / 60d action + Sec. 16 privacy | Strict PII masking + auto-escalation to `ESCALATED_L2` past 90 days | 
| **UGC Regulations, 2009** | Reg. 3, 6.3, 7 | Mandatory Police FIR within 24 hours of ragging report | Immediate `REGISTERED` with 24h SLA → `ESCALATED_L2` on breach | 

## 🏗 System Architecture

```mermaid
flowchart LR
    subgraph Client ["Frontend (React + Vite + Tailwind)"]
        A[Home Landing] --> B[File Report\nMic / Upload / Text]
        B --> C[Track My Case\nPrivate ID Lookup]
        D[Authority Portal\nPasscode-Gated] --> E[Time-Warp Dock\nSLA Simulation]
    end

    subgraph API ["FastAPI Backend (8 REST Endpoints)"]
        F[POST /api/complaints] --> G[bsa_forensics.py\nSHA-256 Seal]
        G --> H[asr_engine.py\nOpenVINO Arc GPU / PyAV]
        H --> I[classifier.py\nDeterministic Rules]
        I --> J[pii_masker.py\nStandard & Strict Sec. 16]
        J --> K[legal_rules.py\n7-State SLA Machine]
    end

    subgraph Storage ["Persistence (SQLite + SQLAlchemy)"]
        L[(complaints)]
        M[(audit_logs\nAppend-Only)]
    end

    B -->|Vite /api proxy| F
    D -->|Vite /api proxy| K
    K --> L
    K --> M
```

## 🚀 Quick Start

### Prerequisites

* **Python 3.10+** (tested up to Python 3.14)

* **Node.js 18+** & **npm**

* *(Optional)* **Intel Core Ultra / Arc GPU** for local OpenVINO GPU acceleration

### 1. Clone & Set Up the Python Environment

```bash
git clone https://github.com/<your-username>/nyayavoice.git
cd nyayavoice

# Create and activate virtual environment
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# Install backend dependencies
pip install -r requirements.txt
```

### 2. Download the Local OpenVINO Whisper Model *(Optional — Recommended for Real Voice ASR)*

```bash
# Optional: set HF_TOKEN for faster Hugging Face downloads
python -c "import huggingface_hub as hf; hf.snapshot_download('OpenVINO/whisper-large-v3-turbo-int8-ov', local_dir='models/whisper-large-v3-turbo-int8-ov'); print('Model ready!')"
```

> **Tip:** Want to try the app immediately without downloading model weights? Run the backend with `MOCK_ASR=1` (PowerShell: `$env:MOCK_ASR="1"`).

### 3. Generate 6-Language Sample Audio Clips *(Optional)*

```bash
python sample_audio/generate_samples.py
```

### 4. Start the Backend & Frontend

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**

```bash
uvicorn backend.main:app --reload
```

**Terminal 2 — React + Vite Frontend (`http://localhost:5173`):**

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser.

* Click **Demo** in the top-right header to toggle the floating **Sample Voice Clips** picker (in *File Report*) or the **Time-Warp SLA Dock** (in *Authority*).

* Default demo passcode for the **Authority Access Gate**: `1234`.

## 🔌 API Reference

| Method | Endpoint | Description | 
| ----- | ----- | ----- | 
| `GET` | `/health` | System health, DB status, supported languages, tracks, and statuses | 
| `POST` | `/api/complaints` | Multipart voice or text intake → BSA seal → ASR → classify → PII mask → draft | 
| `GET` | `/api/complaints` | List complaints with optional `track`, `status`, `limit`, and `offset` filters | 
| `GET` | `/api/complaints/{id}` | Retrieve full complaint dossier, BSA certificate, and append-only audit logs | 
| `POST` | `/api/complaints/{id}/sign` | Sign a `DRAFT_UNSIGNED` BNSS e-FIR within the 72-hour statutory window | 
| `POST` | `/api/complaints/{id}/transition` | Execute role-gated transitions (`PRELIM_ENQUIRY_14D`, `ESCALATED_SP`, `RESOLVED`) | 
| `POST` | `/api/sla/tick` | Advance simulated elapsed hours and auto-escalate breached SLAs | 
| `GET` | `/api/complaints/{id}/forensics` | Retrieve BSA Sec. 63(4)(c) certificate and verify an `expected_hash` | 

Interactive Swagger documentation is available at `http://127.0.0.1:8000/docs` when the backend is running.

## 🧪 Testing & Benchmarks

### Run the Automated Test Suite (Offline)

```powershell
# PowerShell
$env:MOCK_ASR="1"
pytest -v
```

```bash
# macOS / Linux
MOCK_ASR=1 pytest -v
```

### Run the 12-Case Multilingual Benchmark

With FastAPI running on port `8000`:

```bash
python evaluation/run_benchmark.py
```

| Benchmark Metric | Result (`MOCK_ASR=1`) | Coverage | 
| ----- | ----- | ----- | 
| Track Classification Accuracy | **100.00%** (`12 / 12`) | `BNSS_EFIR`, `POSH`, `RAGGING` across 6 languages | 
| Escalation Trigger Accuracy | **100.00%** (`12 / 12`) | 72h expiry, 14d DSP, SP refusal, 24h UGC, 90d POSH | 
| BSA Sec. 63(4)(c) SHA-256 Integrity | **100.00%** (`12 / 12`) | Exact match verified + tampered hash rejected | 
| PII Masking Accuracy | **100.00%** (`12 / 12`) | Standard + Strict POSH Sec. 16 redaction | 
| Mean Intake Latency | **10.31 ms** | FastAPI + SQLite end-to-end | 

## ⚙️ Environment Variables

| Variable | Default | Description | 
| ----- | ----- | ----- | 
| `MOCK_ASR` | `0` | Set to `1` for deterministic offline ASR without model weights | 
| `OV_WHISPER_MODEL_PATH` | `models/whisper-large-v3-turbo-int8-ov` | Local path to OpenVINO Whisper IR weights | 
| `OV_WHISPER_DEVICE` | `GPU` (fallback `CPU`) | Target OpenVINO device (`GPU`, `NPU`, or `CPU`) | 
| `OV_CACHE_DIR` | `ov_cache` | Directory for compiled OpenVINO GPU kernel cache | 
| `WHISPER_MODEL_SIZE` | `small` | Fallback `faster-whisper` model size | 
| `NYAYAVOICE_DB_URL` | `sqlite:///./nyayavoice.db` | SQLAlchemy database connection URL | 

## 📁 Project Structure

```text
nyayavoice/
├── backend/
│   ├── asr_engine.py        # OpenVINO GenAI GPU + PyAV + faster-whisper + Indic guards
│   ├── bsa_forensics.py     # BSA Sec. 63(4)(c) SHA-256 sealing & verification
│   ├── classifier.py        # Deterministic multilingual statutory classifier
│   ├── database.py          # SQLAlchemy models + append-only AuditLog hooks
│   ├── legal_rules.py       # 7-state statutory workflow, SLA timers & draft generator
│   ├── main.py              # FastAPI app & 8 REST endpoints
│   ├── pii_masker.py        # Dual-tier regex PII masker (Standard + Strict Sec. 16)
│   ├── rules_config.json    # Multilingual keywords, regex rules & statutory SLAs
│   └── schemas.py           # Pydantic v2 DTOs & enums
├── frontend/
│   ├── public/sample_audio/ # 6-language sample clips & manifest.json
│   └── src/
│       ├── api/client.js    # Typed Fetch wrapper via Vite /api proxy
│       ├── components/      # LandingView, CitizenView, AuthorityPortal, TrackCaseModal, etc.
│       │   └── motion/      # 10 GPU-composited tactile motion primitives
│       └── utils/statutes.js# Plain-language status mappers, SLA countdowns & dossier export
├── evaluation/
│   ├── test_cases.json      # 12 multilingual statutory test cases
│   └── run_benchmark.py     # Automated FastAPI benchmark runner
├── sample_audio/
│   └── generate_samples.py  # gTTS 6-language audio generator
└── tests/
    ├── test_api.py          # End-to-end FastAPI integration tests
    └── test_legal_rules.py  # Statutory rule & state-machine unit tests
```

## ⚠️ Disclaimer

NyayaVoice is a civic-technology prototype designed to demonstrate multilingual legal intake, cryptographic evidence sealing, and statutory SLA tracking. It does **not** constitute legal advice and is not an official government police or Internal Complaints Committee portal.

## 📄 License

This project is dual-licensed under either of the following, at your option:

* **Apache License, Version 2.0** — see [LICENSE-APACHE](LICENSE-APACHE)
* **GNU General Public License v3.0 (GPL-3.0)** — see [LICENSE-GPL](LICENSE-GPL)

SPDX-License-Identifier: `Apache-2.0 OR GPL-3.0-only`