# Architecture — RECYCLAI

## Style

**Modular monolith.** One FastAPI process; clear internal packages for modules A–J. React SPA consumes the HTTP API.

```text
[ React / Vite ] ──HTTP──▶ [ FastAPI ]
                              │
                              ├── modules/* (domain logic)
                              ├── db (SQLAlchemy)
                              └── PostgreSQL
```

## Modules

| ID | Package | Responsibility |
|---|---|---|
| A | `ingestion` | Unified input (refs, BOM, images) |
| B | `vision` | PCB CV / YOLO / OCR + Visual BOM (**Phase 4B active**) |
| C | `identification` | Part/manufacturer resolution (**Phase 2 active**) |
| D | `documents` | Datasheets, IPC-1752A, RAG |
| E | `crm_srm` | Versioned CRM/SRM/precious KB (**Phase 1B active**) |
| F | `composition` | Declared vs estimated materials (**Phase 2 active**) |
| G | `mass_estimation` | Evidence-based mass × composition estimation (**Phase 5 active**) |
| H | `agent` | Evidence-grounded assistant (**Phase 6B active**) |
| I | `reporting` | Professional XLSX/PDF export + history (**Phase 6A active**) |
| J | `recycling` | Advisory recommendations |

**Also:** `modules/bom` — BOM import/validate/resolve/aggregate orchestrator (Phase 3).

**Active:** A (1A), E (1B), C+F (2), BOM (3), B vision + Visual BOM (4B), G material estimation (5), I reporting (6A), H assistant (6B). Documents/recycling remain stubs.

**Phase 7A QA:** Cross-cutting validation only (`backend/tests/qa/`, `scripts/run_qa.py`). No new product modules; no boundary changes.

**Phase 7B ops/security:** Auth module (`modules/auth`, `core/security`, `core/roles`, `core/access`, `core/deps`), Compose Postgres + persistent volumes, readiness probes. Product modules A–J unchanged scientifically.

**Phase 7C evaluation:** Expanded vision metrics (`vision/evaluation/metrics.py`), dataset leakage/near-dup checks, estimation/assistant validation reports, gated Playwright, deployment/performance validators. No product-module rebuild; no methodology change.

**Phase 7D validation:** Deployment/DR/E2E/PCB/multi-user validators under `scripts/phase7d_*.py` and `scripts/disaster_recovery_test.py`; Results/PCB Viewer/Settings SPA pages consume existing BOM/reports/vision/health APIs. No product-module rebuild; no methodology change; SQLite local + Compose Postgres dual profile unchanged.

**Phase 8A ops:** Live Compose + PostgreSQL + Playwright activation (deployment validation). Scientific data gaps unchanged.

**Phase 8B data intelligence:** Documents module gains datasheet text-field extraction; vision dataset provenance/integrity helpers + 8B eval gates; material evidence-quality reporting; assistant tools for evidence/uncertainty. Still **no** in-repo labelled PCB corpus or weights. Module D status: active (8B). Recycling remains stub.

**Phase 8C acquisition gates:** Local-only import ledger, dataset quality gates (BLOCKED until licensed labelled data), training readiness probes, manufacturer evidence coverage. No automatic dataset/model downloads; training refused while gates fail.

Knowledge facade: `MaterialKnowledgeInterface`.  
Providers: `identification/providers/*`.  
BOM: reuses ingestion file kinds, Phase 2 identification, Phase 1B KB.

## Traceability

Every material claim must eventually link:

`Analysis → Board → Component → Material → EvidenceSource`

## Non-goals (Phase 0)

- Trained PCB YOLO as production truth
- Invented compositions or datasheets
- Microservices
