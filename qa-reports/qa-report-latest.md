# RECYCLAI QA Report — Phase 7C

**Generated:** 2026-12-18T19:52:39.128808+00:00
**Overall:** `passed`

## Steps

### backend_pytest: `passed`
- passed=175 failed=0 skipped=1
- elapsed=37.401s

### alembic_chain: `passed`
- alembic head=`0011_phase7b` revisions=11

### frontend_build: `passed`
- elapsed=5.168s

### frontend_lint: `passed`
- elapsed=2.525s

### vision_evaluation: `passed`
- elapsed=3.128s

### estimation_validation: `passed`
- elapsed=7.72s

### deployment_validation: `passed`
- elapsed=1.776s

### performance_baseline: `passed`
- elapsed=10.848s

## Findings

- **AUTH-001** (info): JWT + RBAC enforced; public routes limited to health/auth bootstrap/login.
- **VISION-001** (info): Without YOLO weights, vision eval uses labelled synthetic fixtures only — not PCB field accuracy.
- **FE-001** (low): Some frontend routes remain placeholders (Results, PCB Viewer, Settings).
- **E2E-001** (info): Playwright specs present; live browser run is opt-in via RECYCLAI_E2E=1.

## Not yet validated

- Real labelled PCB dataset field accuracy with trained weights
- Live Docker Compose E2E when engine unavailable
- Playwright full journey suite without RECYCLAI_E2E
- LLM polish path with live provider
