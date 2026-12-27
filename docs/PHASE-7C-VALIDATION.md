# Phase 7C Validation Overview

Scientific evaluation, reliability, and deployment honesty for RECYCLAI after Phases 0–7B.

## Pillars

1. **Vision evaluation** — labelled metrics only; synthetic fixtures when weights/data absent  
2. **Material estimation validation** — hand-checked fixtures; methodology unchanged  
3. **Assistant evaluation** — fixture-scoped metrics; evidence-first preserved  
4. **Browser E2E** — Playwright specs gated by `RECYCLAI_E2E=1`  
5. **Deployment validation** — live Compose only when Docker engine is up  
6. **Performance baselines** — measured smoke timings, soft budgets  

## Commands

```bash
python scripts/run_qa.py
python backend/scripts/run_vision_evaluation.py
python scripts/run_estimation_validation.py
python scripts/validate_deployment.py
python scripts/run_performance_baseline.py
```

Reports land under `qa-reports/{vision,estimation,deployment,performance,e2e}/`.

## Non-claims

- No fabricated detections, masses, or compositions  
- No field PCB accuracy without labelled data + weights  
- No general AI accuracy from synthetic assistant fixtures alone  
- No live deployment success when Docker is unavailable  
