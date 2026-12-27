# Phase 8H — Identity verification audit

**Generated:** 2026-12-19  
**Constraint:** No training; checkpoints unchanged.

## Required behavior (implemented)

| Rule | Implementation |
|---|---|
| OCR exact match ≠ IDENTIFIED | `VisionMatchingService.associate_detection` → `REQUIRES_REVIEW` + `match_source=ocr_exact_pending_review` |
| Datasheet / manufacturer matches = evidence only | Candidates stored on `VisionComponentMatch`; detection not IDENTIFIED |
| Only human confirm → IDENTIFIED | `VisionIntegrationService.review_detection(action=confirm)` sets `match_source=human_reviewed` |
| Reviewer / timestamp / evidence recorded | `VisionReview.snapshot`: reviewer_id, reviewer_email, reviewed_at, verification_decision, evidence |
| Unverified cannot enter verified BOM | `transfer_to_phase3(only_confirmed=True)` requires `review_status=human_reviewed` **and** `IDENTIFIED` |
| Unverified cannot drive materials | `MaterialEstimationService._lines_from_visual` requires `review_status=human_reviewed` |
| API records actor | `POST /detections/{id}/review` passes `CurrentUser` into review snapshot |

## Paths inspected (no bypass found)

| Path | Result |
|---|---|
| `matching.associate_detection` | Never sets IDENTIFIED (assert + status rewrite guard) |
| `matching.associate_analysis` | Calls associate_detection only |
| `integration.review_detection` | Sole writer of human IDENTIFIED |
| `integration.generate_visual_bom` | Groups by human-verified identity only |
| `integration.transfer_to_phase3` | Skips non-human-reviewed lines |
| `mass_estimation._lines_from_visual` | Skips unless human_reviewed |
| Frontend `PcbVisionPage` | Confirmed UI only if `IDENTIFIED` + `match_source=human_reviewed` |
| Phase 2 component identify (non-vision) | Unchanged — separate from vision detection identity |

## Legacy note

Any historical `match_source=automatic` rows (pre-8H) are labeled `legacy_automatic_untrusted` in Visual BOM and **do not** pass `only_confirmed` transfer or materials gates.

## Tests

- `tests/qa/test_phase8h_identity.py` — OCR pending review, human confirm audit, reject, transfer skip
- `tests/test_vision_integration.py` — updated OCR exact-match expectation
- `tests/qa/test_phase8g_reliability.py` — BOM skip for non-confirmed still passes
