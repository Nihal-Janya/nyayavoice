"""Multilingual end-to-end benchmark runner for NyayaVoice FastAPI backend.

Tests all 12 statutory cases in evaluation/test_cases.json against a running
FastAPI server (default http://127.0.0.1:8000) and records:
- Track Classification Accuracy (%)
- Escalation Trigger Accuracy (%)
- BSA Sec. 63(4)(c) SHA-256 Integrity (%)
- PII Masking Accuracy (%)
- End-to-End & Intake Latency (ms)

Outputs:
- evaluation/benchmark_results.md
- evaluation/benchmark_results.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CASES_PATH = ROOT_DIR / "evaluation" / "test_cases.json"
DEFAULT_MD_PATH = ROOT_DIR / "evaluation" / "benchmark_results.md"
DEFAULT_CSV_PATH = ROOT_DIR / "evaluation" / "benchmark_results.csv"
SAMPLE_AUDIO_DIR = ROOT_DIR / "sample_audio"


def _synthesize_wav_bytes(case_id: str) -> bytes:
    """Create deterministic non-empty WAV-like bytes when MP3 sample is unavailable."""
    payload = f"NYAYAVOICE-BENCHMARK-{case_id}".encode("utf-8") * 64
    return b"RIFF\x00\x00\x00\x00WAVEfmt " + payload


def _load_audio_payload(case: dict[str, Any]) -> tuple[str, bytes, str]:
    filename = case.get("sample_audio_filename") or f"{case['id'].lower()}.wav"
    sample_path = SAMPLE_AUDIO_DIR / filename
    if sample_path.is_file():
        mime = "audio/mpeg" if sample_path.suffix.lower() == ".mp3" else "audio/wav"
        return filename, sample_path.read_bytes(), mime
    fallback_name = f"{case['id'].lower()}.wav"
    return fallback_name, _synthesize_wav_bytes(case["id"]), "audio/wav"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return ordered[idx]


def run_single_case(
    client: httpx.Client,
    case: dict[str, Any],
    *,
    mock_asr: bool,
) -> dict[str, Any]:
    """Execute one test case against the FastAPI server and verify all assertions."""
    case_id = case["id"]
    audio_name, audio_bytes, mime_type = _load_audio_payload(case)
    expected_sha256 = hashlib.sha256(audio_bytes).hexdigest()

    form_data: dict[str, str] = {
        "language": case["language"],
        "source_device": case.get("source_device", "benchmark-harness"),
        "informant_name": case.get("informant_name", "Informant"),
        "is_woman_victim": "true" if case.get("is_woman_victim") else "false",
        "is_efir_signed": "true" if case.get("is_efir_signed") else "false",
    }
    if mock_asr:
        # Under MOCK_ASR=1 (backend/asr_engine.py lines 169-173), passing text_hint
        # supplies the exact translated narrative to classifier.py and pii_masker.py.
        form_data["text"] = case["english_text"]

    t_total_start = time.perf_counter()
    t_intake_start = time.perf_counter()
    create_resp = client.post(
        "/api/complaints",
        data=form_data,
        files={"audio": (audio_name, audio_bytes, mime_type)},
    )
    intake_ms = (time.perf_counter() - t_intake_start) * 1000.0

    if create_resp.status_code != 201:
        total_ms = (time.perf_counter() - t_total_start) * 1000.0
        return {
            "case_id": case_id,
            "language": case["language"],
            "title": case["title"],
            "complaint_id": "",
            "expected_track": case["expected_track"],
            "actual_track": "HTTP_ERROR",
            "track_ok": False,
            "expected_final_status": case["expected_final_status"],
            "actual_final_status": f"HTTP_{create_resp.status_code}",
            "escalation_ok": False,
            "bsa_sha256_ok": False,
            "pii_masking_ok": False,
            "woman_proviso_ok": False,
            "intake_ms": round(intake_ms, 2),
            "total_ms": round(total_ms, 2),
            "notes": f"Intake failed ({create_resp.status_code}): {create_resp.text[:160]}",
        }

    created = create_resp.json()
    summary = created["complaint"]
    cid = summary["id"]

    # 1. Track Accuracy
    actual_track = summary["statutory_track"]
    track_ok = actual_track == case["expected_track"]

    # 2. BSA Sec. 63(4)(c) SHA-256 Integrity
    returned_hash = (summary.get("audio_sha256") or "").lower()
    forensic_match = client.get(
        f"/api/complaints/{cid}/forensics",
        params={"expected_hash": expected_sha256},
    )
    forensic_tamper = client.get(
        f"/api/complaints/{cid}/forensics",
        params={"expected_hash": "0" * 64},
    )
    bsa_sha256_ok = (
        returned_hash == expected_sha256.lower()
        and forensic_match.status_code == 200
        and forensic_match.json().get("verified") is True
        and forensic_tamper.status_code == 200
        and forensic_tamper.json().get("verified") is False
    )

    # 3. PII Masking Accuracy
    masked_text = created.get("masked_text", "")
    pii_cfg = case.get("pii_assertions", {})
    missing_redactions = [
        sub for sub in pii_cfg.get("expected_redacted_substrings", []) if sub in masked_text
    ]
    missing_placeholders = [
        ph for ph in pii_cfg.get("expected_placeholders", []) if ph not in masked_text
    ]
    pii_masking_ok = len(missing_redactions) == 0 and len(missing_placeholders) == 0

    # 4. Initial status + woman-officer proviso check
    detail_init = client.get(f"/api/complaints/{cid}")
    detail_init_json = detail_init.json() if detail_init.status_code == 200 else {}
    initial_ok = summary["status"] == case["expected_initial_status"]
    woman_proviso_ok = (
        detail_init.status_code == 200
        and bool(detail_init_json.get("is_woman_victim")) == bool(case["expected_woman_officer_required"])
    )

    # 5. Escalation Workflow execution
    workflow_errors: list[str] = []
    if not initial_ok:
        workflow_errors.append(
            f"initial_status={summary['status']} != {case['expected_initial_status']}"
        )

    for idx, step in enumerate(case.get("escalation_workflow", []), start=1):
        action = step["action"]
        if action == "sign":
            resp = client.post(
                f"/api/complaints/{cid}/sign",
                json={
                    "informant_name": step.get("informant_name", case.get("informant_name")),
                    "signature_method": step.get("signature_method", "aadhaar_esign_mock"),
                },
            )
            if resp.status_code != 200:
                workflow_errors.append(f"step {idx} sign HTTP {resp.status_code}: {resp.text[:100]}")
            elif resp.json().get("status") != step["expected_status"]:
                workflow_errors.append(
                    f"step {idx} sign status={resp.json().get('status')} != {step['expected_status']}"
                )
        elif action == "transition":
            resp = client.post(
                f"/api/complaints/{cid}/transition",
                json={
                    "target_status": step["target_status"],
                    "actor": step.get("actor", "officer"),
                    "reason": step.get("reason", "Benchmark transition"),
                    "dsp_approved": bool(step.get("dsp_approved", False)),
                    "officer_refused": bool(step.get("officer_refused", False)),
                },
            )
            if resp.status_code != 200:
                workflow_errors.append(f"step {idx} transition HTTP {resp.status_code}: {resp.text[:100]}")
            elif resp.json().get("status") != step["expected_status"]:
                workflow_errors.append(
                    f"step {idx} transition status={resp.json().get('status')} != {step['expected_status']}"
                )
        elif action == "sla_tick":
            resp = client.post(
                "/api/sla/tick",
                json={
                    "hours_elapsed": float(step["hours_elapsed"]),
                    "complaint_id": cid,
                },
            )
            if resp.status_code != 200:
                workflow_errors.append(f"step {idx} sla_tick HTTP {resp.status_code}: {resp.text[:100]}")
            else:
                after = client.get(f"/api/complaints/{cid}")
                actual_after = after.json()["complaint"]["status"] if after.status_code == 200 else "ERR"
                if actual_after != step["expected_status"]:
                    workflow_errors.append(
                        f"step {idx} sla_tick(+{step['hours_elapsed']}h) status={actual_after} != {step['expected_status']}"
                    )
        else:
            workflow_errors.append(f"step {idx} unknown action {action}")

    final_detail = client.get(f"/api/complaints/{cid}")
    actual_final_status = (
        final_detail.json()["complaint"]["status"]
        if final_detail.status_code == 200
        else "HTTP_ERROR"
    )
    audit_count = len(final_detail.json().get("audit_logs", [])) if final_detail.status_code == 200 else 0
    escalation_ok = (
        len(workflow_errors) == 0
        and actual_final_status == case["expected_final_status"]
        and woman_proviso_ok
        and audit_count >= 1
    )

    total_ms = (time.perf_counter() - t_total_start) * 1000.0

    notes_parts: list[str] = []
    if not track_ok:
        notes_parts.append(f"track {actual_track}!={case['expected_track']}")
    if not bsa_sha256_ok:
        notes_parts.append("sha256 mismatch/verify fail")
    if missing_redactions:
        notes_parts.append(f"unmasked={missing_redactions}")
    if missing_placeholders:
        notes_parts.append(f"missing_ph={missing_placeholders}")
    if not woman_proviso_ok:
        notes_parts.append("woman_proviso mismatch")
    notes_parts.extend(workflow_errors)

    return {
        "case_id": case_id,
        "language": case["language"],
        "title": case["title"],
        "complaint_id": cid,
        "expected_track": case["expected_track"],
        "actual_track": actual_track,
        "track_ok": track_ok,
        "expected_final_status": case["expected_final_status"],
        "actual_final_status": actual_final_status,
        "escalation_ok": escalation_ok,
        "bsa_sha256_ok": bsa_sha256_ok,
        "pii_masking_ok": pii_masking_ok,
        "woman_proviso_ok": woman_proviso_ok,
        "intake_ms": round(intake_ms, 2),
        "total_ms": round(total_ms, 2),
        "notes": "; ".join(notes_parts) if notes_parts else "PASS",
    }


def write_csv(rows: list[dict[str, Any]], output_csv: Path) -> None:
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "case_id",
        "language",
        "title",
        "complaint_id",
        "expected_track",
        "actual_track",
        "track_ok",
        "expected_final_status",
        "actual_final_status",
        "escalation_ok",
        "bsa_sha256_ok",
        "pii_masking_ok",
        "woman_proviso_ok",
        "intake_ms",
        "total_ms",
        "notes",
    ]
    with output_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    output_md: Path,
) -> None:
    output_md.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# NyayaVoice Multilingual Benchmark Results",
        "",
        f"- **Run Timestamp (UTC):** `{summary['timestamp_utc']}`",
        f"- **Target Base URL:** `{summary['base_url']}`",
        f"- **MOCK_ASR Mode:** `{summary['mock_asr']}`",
        f"- **Total Test Cases:** `{summary['total_cases']}` (2 each across `en`, `hi`, `kn`, `ta`, `te`, `ml`)",
        "",
        "## Aggregate Metrics",
        "",
        "| Metric | Score | Passed / Total |",
        "| --- | ---: | ---: |",
        f"| Track Classification Accuracy | {summary['track_accuracy_pct']:.2f}% | {summary['track_passed']} / {summary['total_cases']} |",
        f"| Escalation Trigger Accuracy | {summary['escalation_accuracy_pct']:.2f}% | {summary['escalation_passed']} / {summary['total_cases']} |",
        f"| BSA Sec. 63(4)(c) SHA-256 Integrity | {summary['bsa_integrity_pct']:.2f}% | {summary['bsa_passed']} / {summary['total_cases']} |",
        f"| PII Masking Accuracy | {summary['pii_masking_accuracy_pct']:.2f}% | {summary['pii_passed']} / {summary['total_cases']} |",
        f"| Mean Intake Latency | {summary['mean_intake_ms']:.2f} ms | — |",
        f"| P95 Intake Latency | {summary['p95_intake_ms']:.2f} ms | — |",
        f"| Mean End-to-End Case Latency | {summary['mean_total_ms']:.2f} ms | — |",
        "",
        "## Per-Case Verification Breakdown",
        "",
        "| Case ID | Lang | Expected Track | Actual Track | Final Status | Track | Escalation | SHA-256 | PII | Intake (ms) | Total (ms) | Notes |",
        "| --- | :---: | --- | --- | --- | :---: | :---: | :---: | :---: | ---: | ---: | --- |",
    ]
    for r in rows:
        lines.append(
            f"| `{r['case_id']}` | `{r['language']}` | `{r['expected_track']}` | `{r['actual_track']}` | "
            f"`{r['actual_final_status']}` | "
            f"{'PASS' if r['track_ok'] else 'FAIL'} | "
            f"{'PASS' if r['escalation_ok'] else 'FAIL'} | "
            f"{'PASS' if r['bsa_sha256_ok'] else 'FAIL'} | "
            f"{'PASS' if r['pii_masking_ok'] else 'FAIL'} | "
            f"{r['intake_ms']:.2f} | {r['total_ms']:.2f} | {r['notes']} |"
        )
    lines.append("")
    output_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NyayaVoice 12-case multilingual benchmark.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="FastAPI base URL")
    parser.add_argument("--cases", default=str(DEFAULT_CASES_PATH), help="Path to test_cases.json")
    parser.add_argument("--output-md", default=str(DEFAULT_MD_PATH), help="Path to output markdown report")
    parser.add_argument("--output-csv", default=str(DEFAULT_CSV_PATH), help="Path to output CSV report")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP request timeout in seconds")
    args = parser.parse_args()

    cases_path = Path(args.cases)
    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = payload["cases"]

    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=args.timeout) as client:
        health_resp = client.get("/health")
        health_resp.raise_for_status()
        health = health_resp.json()
        mock_asr = bool(health.get("mock_asr", True))

        rows = [run_single_case(client, case, mock_asr=mock_asr) for case in cases]

    total = len(rows)
    track_passed = sum(1 for r in rows if r["track_ok"])
    escalation_passed = sum(1 for r in rows if r["escalation_ok"])
    bsa_passed = sum(1 for r in rows if r["bsa_sha256_ok"])
    pii_passed = sum(1 for r in rows if r["pii_masking_ok"])
    intake_latencies = [r["intake_ms"] for r in rows]
    total_latencies = [r["total_ms"] for r in rows]

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url.rstrip("/"),
        "mock_asr": mock_asr,
        "total_cases": total,
        "track_passed": track_passed,
        "track_accuracy_pct": (track_passed / total) * 100.0 if total else 0.0,
        "escalation_passed": escalation_passed,
        "escalation_accuracy_pct": (escalation_passed / total) * 100.0 if total else 0.0,
        "bsa_passed": bsa_passed,
        "bsa_integrity_pct": (bsa_passed / total) * 100.0 if total else 0.0,
        "pii_passed": pii_passed,
        "pii_masking_accuracy_pct": (pii_passed / total) * 100.0 if total else 0.0,
        "mean_intake_ms": statistics.mean(intake_latencies) if intake_latencies else 0.0,
        "p95_intake_ms": _percentile(intake_latencies, 95.0),
        "mean_total_ms": statistics.mean(total_latencies) if total_latencies else 0.0,
    }

    write_csv(rows, Path(args.output_csv))
    write_markdown(rows, summary, Path(args.output_md))

    print(
        f"NyayaVoice Benchmark ({total} cases, mock_asr={mock_asr}): "
        f"Track={summary['track_accuracy_pct']:.1f}%, "
        f"Escalation={summary['escalation_accuracy_pct']:.1f}%, "
        f"BSA-SHA256={summary['bsa_integrity_pct']:.1f}%, "
        f"PII={summary['pii_masking_accuracy_pct']:.1f}%, "
        f"MeanIntake={summary['mean_intake_ms']:.1f}ms"
    )
    all_passed = (
        track_passed == total
        and escalation_passed == total
        and bsa_passed == total
        and pii_passed == total
    )
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
