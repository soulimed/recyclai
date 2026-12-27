# Assistant Evaluation — Phase 6B + 7A/7C

**Scope:** Synthetic fixtures + absent LLM. Software baseline only — **not** a claim of general AI or scientific accuracy.

## Suites

| Suite | Location |
|---|---|
| Phase 6B | `backend/tests/test_assistant.py` |
| Phase 7A/7C expanded | `backend/tests/qa/test_assistant_evaluation.py` |

## Dataset (7C)

Intents covered: MATERIAL_LOOKUP, CRM_SRM_ANALYSIS, COVERAGE_ANALYSIS, BOM_COMPARISON, ESTIMATION_EXPLANATION, EVIDENCE_LOOKUP, GENERAL_PROJECT_QUESTION, UNSUPPORTED.

Additional 7C checks:

- Unknown vs zero language (no “assumed zero”)  
- Insufficient-evidence / unsupported fabrication refusal  
- Report / estimation provenance explanation with context  
- Cross-user conversation isolation (auth security suite)  

## Scoring (fixture-only)

| Metric | Gate |
|---|---|
| Intent accuracy | ≥ 75% on `EVAL_DATASET` |
| Clarification rate | ≥ 80% when context required |
| Evidence presence | ≥ 2/4 targeted grounded questions |
| Unsupported claim rate | 0 on fixture set (“from the image” / “assumed mass”) |
| Comparison disclaimer | factual / not-claims-of-improvement |

Retrieval/evidence quality is scored separately from free-form wording (evidence list vs answer text).

## Limitations

- Rule-based intents; no ML NLU claim  
- Metrics do **not** extrapolate to production traffic  
- LLM polish path not required for baseline  
