# Material Estimation Validation — Phase 7C

## Principle

Independent hand-checked fixtures. **Do not** change Phase 5 methodology to green-wash tests.

Fixtures: `backend/tests/qa/fixtures_scientific.py`  
Tests: `backend/tests/qa/test_scientific_fixtures.py`  
Report: `python scripts/run_estimation_validation.py` → `qa-reports/estimation/`

## Coverage

| Topic | Status |
|---|---|
| Unit conversion | Hand-checked |
| Fraction / % normalization | Hand-checked |
| qty × mass × fraction | Hand-checked |
| Range low/high | Hand-checked |
| Unknown vs zero | Validated (presence/unknown not coerced) |
| Verified vs estimated | Separate result channels |
| Aggregation (Au) | Engine vs 2.5 g hand total |
| Absolute mg × qty | Hand-checked |
| Partial composition remainder | Documented unknown ≠ 0 |
| Conflicting fractions | Not silently averaged (documented) |
| Run reproducibility | Same inputs → same totals |

## Explicit non-goals

- No promotion of estimates to verified  
- No composition inference from PCB images  
- No silent conflict resolution  
- Synthetic fixtures are labelled — not lab assays  
