# End-to-End Testing — Phase 7A

Automated coverage lives in `backend/tests/qa/test_e2e_workflows.py` (in-memory SQLite + FastAPI TestClient).

## Workflow A — Document → BOM

Upload CSV BOM → validate → parse → identify (exact MPN) → analyze → summary.

Also: incomplete rows (warnings) and empty file (HTTP 400).

## Workflow B — PCB image → Visual BOM

Upload PNG → vision run (synthetic when weights absent) → detections → OCR → identify → review confirm → Visual BOM create.

Also: empty fixture (HTTP 400).

## Workflow C — Visual BOM → material analysis

Transfer confirmed → analyze → evidence → estimate → coverage inspect.

Also: re-transfer blocked (HTTP 409).

## Workflow D — Analysis → report

Inventory → preview → Excel → PDF → history list.

## Workflow E — Assistant

Context select → material Q → evidence → compare → coverage → citations.

Also: empty question (HTTP 400).

## Fixtures

- Synthetic vision detections are labelled (`result_status=synthetic`, fixture notes).
- No live YOLO required for CI/local QA.

## Manual verification (optional)

1. Start API + Vite.
2. Walk Upload → Analysis → Visual BOM → Reports → Assistant in the UI.
3. Confirm empty demo vision results show “synthetic/demo”, not “real inference”.
