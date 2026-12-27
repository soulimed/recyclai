# Material Evidence Guide — Phase 5

## Evidence categories

| Category | Typical use |
|---|---|
| `MANUFACTURER_MATERIAL_DECLARATION` | IPC / manufacturer material declarations |
| `MANUFACTURER_DATASHEET` | Datasheet-derived mass or composition |
| `VERIFIED_COMPONENT_WEIGHT` | Manually or lab-verified component mass |
| `MATERIAL_COMPOSITION_DOCUMENT` | Composition tables / SDS-style docs |
| `REGULATORY_MATERIAL_REFERENCE` | Regulatory lists (identity, not mass) |
| `MANUALLY_VERIFIED_TECHNICAL` | Human-verified technical note |
| `EXPLICITLY_LABELLED_ESTIMATE` | Estimate that must remain labelled |

## Required fields per input

- Source document or reference
- Source type
- Original value + unit
- Normalized value (grams or [0,1] fraction)
- Verification status
- Applicable component (and material when mapped)
- Extraction / verification method
- Provenance / date when available

## Composition kinds

- `absolute_mass` — material mass per component instance
- `mass_fraction` / `percentage` — normalized to [0,1]
- `range` — low–high fraction retained
- `presence_only` — known present, quantity unknown
- `unknown` — composition not known

## Rules

1. Never treat an unverified source as verified.
2. Never convert an estimate into a verified value.
3. Preserve original strings alongside normalized numbers.
4. Incomplete declarations do not imply zero for missing materials.
