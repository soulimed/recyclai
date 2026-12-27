# Phase 8H — Identity verification & high-resolution inference

## Part A — Mandatory human identity verification

**Change:** OCR exact-match no longer sets `IDENTIFIED`.

- Associate → `REQUIRES_REVIEW` + `match_source=ocr_exact_pending_review`
- Only `review_detection(action=confirm)` with authenticated user → `IDENTIFIED` + `human_reviewed`
- Review snapshot stores reviewer, timestamp, decision, evidence
- BOM transfer and material estimation require `review_status=human_reviewed`

## Part B — Coverage without training

**Selected (full val):** full-frame **imgsz=640** + existing `precision_v1` thresholds.

| Config | Val usable% | Test usable% | Test P | Test R |
|---|---:|---:|---:|---:|
| full 416 + precision_v1 | 3.07 | 3.23 | 0.66 | 0.036 |
| **full 640 + precision_v1** | **4.15** | **5.23** | 0.62 | 0.057 |
| tiled 416 (exploratory n=20) | 4.70* | — | — | — |

\*Exploratory subset only — not promoted (precision dropped vs full-frame on subset).

`precision_v1.json` now sets `"imgsz": 640`. Checkpoints unchanged.

## Artifacts

- `qa-reports/phase8h/IDENTITY-VERIFICATION-AUDIT.md`
- `qa-reports/phase8h/INFERENCE-COVERAGE-INVESTIGATION.md`
- `qa-reports/phase8h/benchmark-results.json`

## Remaining limits

- Missed components still ≈89% at best tested operating point
- Tiled inference costly on CPU; exploratory only
- No external-board generalization claim
- Do not start training without approval
