# Architectural decisions

## ADR-001 — Modular monolith (Phase 0)

**Decision:** Single FastAPI service with internal module packages A–J.  
**Why:** Academic team of three; avoids premature microservices.  
**Status:** Accepted.

## ADR-002 — Repository layout

**Decision:** `backend/` + `frontend/` at repository root.  
**Why:** Clear ownership and independent tooling.  
**Status:** Accepted.

## ADR-003 — PostgreSQL + SQLAlchemy 2 + Alembic

**Decision:** PostgreSQL 16 via Docker Compose; SQLAlchemy 2.x; Alembic for migrations.  
**Why:** Required stack; migrations keep schema traceable.  
**Status:** Accepted. Full entity set arrives in later phases; Phase 0 includes User/Project/Analysis/UploadedFile.

## ADR-004 — Frontend dashboard kit

**Decision:** Tailwind CSS + custom layout (no heavy UI kit locked yet).  
**Why:** Fast Phase 0 shell; can adopt shadcn/ui later without rewrite.  
**Status:** Accepted for Phase 0.

## ADR-005 — AI models not bundled in Phase 0

**Decision:** No YOLO/OCR/LLM downloads in foundation. Module stubs only.  
**Why:** Reproducible bootstrap; avoid large binaries and false “AI complete” claims.  
**Status:** Accepted.

## ADR-006 — GitHub collaboration home

**Decision:** Host under `soulimed/recyclai` (private by default) for team access.  
**Why:** Single shared remote for three developers.  
**Status:** Proposed / deferred until explicit push.

## ADR-007 — Phase 1A MIME sniffing without libmagic

**Decision:** Validate uploads with extension allow-list + magic-byte sniffing in pure Python.  
**Why:** Avoid `python-magic` / libmagic Windows install friction for the academic team.  
**Status:** Accepted.

## ADR-008 — SQLite for automated ingestion tests

**Decision:** Pytest uses isolated SQLite; production remains PostgreSQL via Compose.  
**Why:** Tests must pass without Docker. Schema uses portable UUID/JSON/string enums.  
**Status:** Accepted.

## ADR-009 — CRM/SRM from Regulation (EU) 2024/1252 only

**Decision:** Seed classifications from Annex I/II of the CRM Act; precious metals are a separate non-annex category.  
**Why:** Avoid inventing regulatory status; gold/silver are precious but not CRM/SRM in the annexes.  
**Status:** Accepted.

## ADR-010 — Expand named REE/PGM elements for searchability

**Decision:** Keep annex group rows and also seed named magnet REEs and individual PGMs with notes linking to annex items.  
**Why:** Electronics recovery workflows search by element symbol (Nd, Pd), not only group labels.  
**Status:** Accepted. Counts of CRM-flagged rows therefore exceed the literal 34 annex labels.

## ADR-011 — Provider adapters over a single component API

**Decision:** Component identification uses pluggable providers (local DB, optional manufacturer/DB/datasheet adapters, labelled synthetic catalog).  
**Why:** Avoid locking the academic stack to one paid API; local mode must work offline.  
**Status:** Accepted for Phase 2.

## ADR-012 — Verification levels instead of fake confidence %

**Decision:** Material/component claims use categorical `ClaimVerificationLevel` + `EvidenceType`; KB match scores are mapping thresholds only.  
**Why:** Arbitrary percentages would imply calibrated scientific certainty we do not have.  
**Status:** Accepted.

## ADR-013 — Unresolved materials stay unresolved

**Decision:** When KB lookup is ambiguous or empty, keep the original material name and `unresolved=true`.  
**Why:** Forced mappings create false CRM/SRM claims.  
**Status:** Accepted.

## ADR-014 — BOM analysis is a first-class board workflow

**Decision:** Add `Board` / `BOMAnalysis` / `BOMLine` rather than overloading Phase 1A `Analysis` alone.  
**Why:** Board inventory needs line-level validation, identification, and aggregation snapshots distinct from generic uploads.  
**Status:** Accepted for Phase 3. Uploads still create `uploaded_files` for file traceability.

## ADR-015 — Partial BOM success

**Decision:** Analysis completes as `partial` when some lines identify and others do not; never abort the whole run for one bad row.  
**Why:** Real BOMs always contain unknowns; usable CRM/SRM inventory for the known subset is still valuable.  
**Status:** Accepted.

## ADR-016 — Absolute mass only when mass_value+unit exist

**Decision:** Aggregation multiplies quantity × absolute mass; mass fractions without board/component weight remain presence/unknown.  
**Why:** Converting fraction→grams would invent component mass.  
**Status:** Accepted.

## ADR-017 — Demo vision returns zero detections without PCB weights

**Decision:** Without local `VISION_YOLO_WEIGHTS`, run preprocessing/persistence in demo mode and return no boxes. Do not run generic COCO YOLO as “PCB detection”.  
**Why:** Invented or mislabelled detections would pollute identification.  
**Status:** Accepted.

## ADR-018 — Separate detection, OCR, and identification confidence

**Decision:** Never fuse vision scores into a single arbitrary confidence for material claims.  
**Why:** Different error processes; chemical ID remains Phase 2/1B.  
**Status:** Accepted.

## ADR-019 — No silent model downloads

**Decision:** Application code never auto-downloads YOLO/Paddle weights; training is an explicit CLI script.  
**Why:** Reproducibility, licensing, and disk/network control for the academic team.  
**Status:** Accepted.

## ADR-020 — Visual BOM quantities are detection counts

**Decision:** Visual BOM `quantity` equals the number of distinct detections in a group.  
**Why:** Appearance cannot prove physical stock or mass.  
**Status:** Accepted.

## ADR-021 — Human review distinct from automatic matches

**Decision:** Store `match_source=human_reviewed|automatic` and append-only `vision_reviews`; never overwrite OCR rows on correction.  
**Why:** Auditability and separation of machine vs human evidence.  
**Status:** Accepted.

## ADR-022 — Phase 3 transfer is opt-in and idempotent per Visual BOM

**Decision:** Transfer confirmed Visual BOM lines once; reject repeat transfers; reuse Phase 3 aggregation without inventing masses.  
**Why:** Prevent duplicate BOM pollution and false material totals.  
**Status:** Accepted.

## ADR-023 — Separate verified, declared, and estimated material masses

**Decision:** Store `verified_mass_g`, `declared_mass_g`, and `estimated_mass_g` as distinct columns; never fuse into one total without labels.  
**Why:** Mixing estimate and verified mass misleads recycling and academic reporting.  
**Status:** Accepted.

## ADR-024 — Missing mass/composition is UNKNOWN, never zero

**Decision:** If component mass or material composition is absent, emit UNKNOWN / PARTIALLY_KNOWN and omit fabricated gram quantities.  
**Why:** Treating gaps as zero understates CRM/SRM and invents inventory.  
**Status:** Accepted.

## ADR-025 — No component mass from PCB imagery

**Decision:** Phase 5 mass evidence comes from declarations, datasheets, verified weighing, or labelled estimates — never from vision crops.  
**Why:** Image scale and packaging do not yield trustworthy component mass.  
**Status:** Accepted.

## ADR-026 — Stable recyclai-report-v1 export schema

**Decision:** All XLSX/PDF/JSON exports render from one versioned payload; unavailable sections are explicit empty envelopes.  
**Why:** Reproducibility and prevention of fabricated report content.  
**Status:** Accepted.

## ADR-027 — Report files are derived artifacts, not source of truth

**Decision:** Store generated reports under `upload_dir/reports/` with history metadata; never overwrite analysis tables from exports.  
**Why:** Exports must remain audit-friendly and non-destructive.  
**Status:** Accepted.

## ADR-028 — Assistant is retrieval-first and read-only by default

**Decision:** Phase 6B answers come from deterministic tool retrieval over Phases 1B–6A; LLM is optional polish only.  
**Why:** Prevent fabricated materials, masses, and citations.  
**Status:** Accepted.

## ADR-029 — No silent LLM / embedding activation

**Decision:** `llm_provider` defaults to `none`; keys via env; no auto downloads; no vector DB required for 6B.  
**Why:** Reproducibility, cost control, and academic integrity.  
**Status:** Accepted.

## ADR-030 — Clarification over arbitrary analysis selection

**Decision:** When multiple analyses could apply and none is selected, ask the user.  
**Why:** Silent context choice would mis-attribute evidence.  
**Status:** Accepted.

## ADR-031 — Phase 7A validates without rebuilding modules

**Decision:** Platform QA adds tests, a unified runner, and documentation only; product modules and scientific methodology stay unchanged unless a real bug is proven.  
**Why:** Prevent “fix by rewriting” and fabricated green builds.  
**Status:** Accepted.

## ADR-032 — Explicit AUTH-001 rather than fake auth middleware

**Decision:** Document missing API authentication as AUTH-001; do not ship placeholder JWT gates that imply production security.  
**Why:** Honesty for academic/local use; false controls are worse than a clear gap.  
**Status:** Accepted (remediation deferred past 7A).

## ADR-033 — Hand-checked scientific fixtures independent of SUT helpers for expected values

**Decision:** Expected arithmetic in `tests/qa/fixtures_scientific.py` is manually derived; engine output is compared to those expectations.  
**Why:** Avoid circular validation of material mass/fraction logic.  
**Status:** Accepted.

## ADR-034 — Dual deployment profiles; SQLite remains for local/dev tests

**Decision:** Shared deployment uses Docker Compose + PostgreSQL; local Windows development may use SQLite and does not require Docker.  
**Why:** Preserve academic developer velocity while enabling shared-server ops.  
**Status:** Accepted.

## ADR-035 — JWT access + DB-backed refresh sessions (AUTH-001)

**Decision:** bcrypt password hashes; short-lived JWT access tokens; opaque refresh tokens hashed in `auth_sessions` for revocation.  
**Why:** Logout/invalidation without a distributed JWT denylist; no fake auth middleware.  
**Status:** Accepted.

## ADR-036 — Bootstrap-only first ADMIN; no default production credentials

**Decision:** `POST /auth/bootstrap` works only when zero login-capable users exist; Compose requires operator secrets.  
**Why:** Avoid shipped default passwords.  
**Status:** Accepted.

## ADR-037 — Backend RBAC is authoritative

**Decision:** ADMIN/ANALYST/REVIEWER/VIEWER permissions enforced in FastAPI dependencies; frontend nav is advisory.  
**Why:** UI checks are not a security boundary.  
**Status:** Accepted.

## ADR-038 — Phase 7C evaluates without changing scientific methodology

**Decision:** Expand fixtures, metrics, and reports only; do not alter mass/composition formulas to improve scores.  
**Why:** Academic integrity and reproducibility.  
**Status:** Accepted.

## ADR-039 — Accuracy claims require labelled data; otherwise report unavailable

**Decision:** Vision/assistant metrics on empty or synthetic fixtures must state limitations; never fabricate detections or claim field PCB accuracy without weights + labelled test set.  
**Why:** Prevent unsupported scientific claims.  
**Status:** Accepted.

## ADR-040 — Honest blocked status for Docker / Playwright when unavailable

**Decision:** Deployment and browser E2E validators emit `blocked`/`gated` rather than false greens.  
**Why:** Operators must not confuse missing infrastructure with validated production readiness.  
**Status:** Accepted.

## ADR-041 — Isolated sandbox for disaster-recovery tests

**Decision:** Phase 7D DR exercises copy SQLite + uploads under `qa-reports/phase7d/` only; never overwrite the primary development `DATABASE_URL` or `data/uploads`.  
**Why:** Prove restore mechanics without risking the working developer database.  
**Status:** Accepted.

## ADR-042 — Frontend readiness via existing APIs only

**Decision:** Wire Results, PCB Viewer, and Settings to existing BOM/reports/vision/health/module endpoints; defer redesign and duplicate workflows.  
**Why:** Close placeholder gaps without rebuilding Phases 0–7C product surfaces.  
**Status:** Accepted.

## ADR-043 — Real PCB metrics require local labelled data + weights

**Decision:** Emit `blocked` with a preparation procedure when labelled images or `.pt` weights are absent; never invent accuracy or silently download models.  
**Why:** Academic integrity of field-accuracy claims.  
**Status:** Accepted.

## ADR-044 — Docker build contexts exclude local toolchains

**Decision:** Ship `backend/.dockerignore` and `frontend/.dockerignore` excluding `.venv` and `node_modules`.  
**Why:** Phase 8A builds failed with context EOF when sending ~100MB+ local trees into BuildKit.  
**Status:** Accepted.

## ADR-045 — CORS must list both localhost and 127.0.0.1 origins

**Decision:** Shared deployment `CORS_ORIGINS` includes `http://localhost:8080` and `http://127.0.0.1:8080` (and Vite ports).  
**Why:** Browser E2E against `127.0.0.1` failed with `Failed to fetch` when only `localhost` was allowed.  
**Status:** Accepted.

## ADR-046 — PostgreSQL DR restore uses an isolated database name

**Decision:** Phase 8A restore validation targets `recyclai_dr_8a`, never the primary `recyclai` database.  
**Why:** Prove restore mechanics without risking the live Compose primary.  
**Status:** Accepted.

## ADR-047 — Datasheet extraction is candidate-only until review

**Decision:** Phase 8B PDF/text field extraction stores `extracted_unverified` / `inferred` / `missing` tiers; mass only from explicit weight wording.  
**Why:** Prevent false manufacturer declarations and mass invented from package geometry.  
**Status:** Accepted.

## ADR-048 — Real PCB metrics require labelled test set + local weights + provenance

**Decision:** `phase8b_vision_evaluation.py` reports `blocked` until paired labels, test images, and an existing local `.pt` are present; never silent download.  
**Why:** Academic integrity of field-accuracy claims.  
**Status:** Accepted.

## ADR-049 — Evidence quality buckets separate estimates from declarations

**Decision:** Expose evidence-quality reports and review history without auto-promoting estimates to verified.  
**Why:** Preserve CRM/SRM regulatory honesty and reviewer accountability.  
**Status:** Accepted.

## ADR-050 — No automatic dataset download; license review before import

**Decision:** Phase 8C only documents sources and supports controlled local import with an import ledger and required `--license-name`.  
**Why:** Public mirrors can misstate upstream rights; academic integrity requires operator attestation.  
**Status:** Accepted.

## ADR-051 — Dataset quality gates block training by default

**Decision:** `RECYCLAI_REQUIRE_DATASET_GATES=1` (default) makes `vision_train.py` refuse to run when gates fail.  
**Why:** Prevent training/evaluation claims on empty or leaking corpora.  
**Status:** Accepted.
