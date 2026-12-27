# Scientific Validation — Phase 7A

## Principle

Independent fixtures with **manually verified** expected results. Calculation code is the system under test — fixtures are not derived from the same helper under test for the expected numbers (hand arithmetic documented in fixture comments).

## Fixture pack

`backend/tests/qa/fixtures_scientific.py` + `test_scientific_fixtures.py`

| Case | Checks |
|---|---|
| Mass conversions | g ↔ mg ↔ kg consistency |
| Material fractions | sum ≤ 1; partial composition |
| Absolute quantities | mass × fraction × quantity |
| Repeated components | qty multiplier |
| Missing composition | unknown vs zero |
| Ranges | min/max aggregation |
| CRM/SRM/precious | category rollups |
| Estimated vs verified | confidence / source flags |
| Units | incompatible unit rejection / normalisation |

## Rules

- Do **not** change methodology solely to make tests pass.
- Double-counting must fail the fixture if product logic would inflate totals.
- Unknown must not be coerced to zero silently when the product promises “unknown vs zero” distinction.

## Scope

Validates **platform arithmetic consistency** for material estimation paths used by BOM analysis / reporting. Does not certify lab-grade metrology or supplier datasheet truth.
