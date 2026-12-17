# NyayaVoice Multilingual Benchmark Results

- **Run Timestamp (UTC):** `2026-12-16T17:56:29.688410+00:00`
- **Target Base URL:** `http://127.0.0.1:8000`
- **MOCK_ASR Mode:** `True`
- **Total Test Cases:** `12` (2 each across `en`, `hi`, `kn`, `ta`, `te`, `ml`)

## Aggregate Metrics

| Metric | Score | Passed / Total |
| --- | ---: | ---: |
| Track Classification Accuracy | 100.00% | 12 / 12 |
| Escalation Trigger Accuracy | 100.00% | 12 / 12 |
| BSA Sec. 63(4)(c) SHA-256 Integrity | 100.00% | 12 / 12 |
| PII Masking Accuracy | 100.00% | 12 / 12 |
| Mean Intake Latency | 10.31 ms | — |
| P95 Intake Latency | 14.55 ms | — |
| Mean End-to-End Case Latency | 35.38 ms | — |

## Per-Case Verification Breakdown

| Case ID | Lang | Expected Track | Actual Track | Final Status | Track | Escalation | SHA-256 | PII | Intake (ms) | Total (ms) | Notes |
| --- | :---: | --- | --- | --- | :---: | :---: | :---: | :---: | ---: | ---: | --- |
| `TC-EN-01` | `en` | `BNSS_EFIR` | `BNSS_EFIR` | `SIGNATURE_EXPIRED` | PASS | PASS | PASS | PASS | 14.55 | 36.79 | PASS |
| `TC-EN-02` | `en` | `POSH` | `POSH` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 9.58 | 28.65 | PASS |
| `TC-HI-01` | `hi` | `BNSS_EFIR` | `BNSS_EFIR` | `ESCALATED_SP` | PASS | PASS | PASS | PASS | 9.92 | 37.51 | PASS |
| `TC-HI-02` | `hi` | `POSH` | `POSH` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 9.80 | 28.56 | PASS |
| `TC-KN-01` | `kn` | `RAGGING` | `RAGGING` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 10.63 | 30.07 | PASS |
| `TC-KN-02` | `kn` | `BNSS_EFIR` | `BNSS_EFIR` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 9.37 | 45.21 | PASS |
| `TC-TA-01` | `ta` | `BNSS_EFIR` | `BNSS_EFIR` | `RESOLVED` | PASS | PASS | PASS | PASS | 10.09 | 36.13 | PASS |
| `TC-TA-02` | `ta` | `RAGGING` | `RAGGING` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 9.91 | 29.06 | PASS |
| `TC-TE-01` | `te` | `POSH` | `POSH` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 9.65 | 28.49 | PASS |
| `TC-TE-02` | `te` | `BNSS_EFIR` | `BNSS_EFIR` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 11.13 | 59.00 | PASS |
| `TC-ML-01` | `ml` | `RAGGING` | `RAGGING` | `ESCALATED_L2` | PASS | PASS | PASS | PASS | 10.62 | 30.33 | PASS |
| `TC-ML-02` | `ml` | `BNSS_EFIR` | `BNSS_EFIR` | `ESCALATED_SP` | PASS | PASS | PASS | PASS | 8.49 | 34.75 | PASS |
