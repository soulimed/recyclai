# Material Estimation Methodology — Phase 5

**Version:** `recyclai-estimation-v1`  
**Scope:** Evidence-based material inventory from confirmed components.  
**Not scientific validation:** Synthetic fixtures prove software behaviour only.

## Formula

For a component with known mass and a material mass fraction:

```text
Material mass (g) = BOM quantity × Component mass (g) × Material mass fraction
```

When the source supplies an absolute material mass per component instance:

```text
Material mass (g) = BOM quantity × Absolute material mass (g)
```

Ranges (when declared as low–high fraction):

```text
[qty × mass_g × f_low, qty × mass_g × f_high]
```

## Inputs

| Input | Source |
|---|---|
| Quantity | Phase 3 BOM line or Phase 4B Visual BOM (detection counts / transferred BOM) |
| Component mass | Phase 5 `component_mass_evidence` (manufacturer, datasheet, verified, labelled estimate) |
| Composition | Phase 5 `material_composition_evidence` and/or imported Phase 2 `component_materials` |

## Result status rules

| Status | Meaning |
|---|---|
| `VERIFIED` | Mass and composition both verified |
| `SOURCE_DECLARED` | Declared/source values without full verification |
| `ESTIMATED` | Any estimated input → result stays estimated |
| `PARTIALLY_KNOWN` | Incomplete composition or missing absolute mass |
| `UNKNOWN` | Missing mass and/or composition; no fabricated quantity |
| `REQUIRES_REVIEW` | Conflicting or review-flagged evidence |

Estimated inputs never silently become verified. Missing values are never treated as zero.

## Aggregation

Results aggregate by mapped material (KB `material_id` when available). CRM/SRM/precious flags come from Phase 1B `MaterialKnowledgeInterface`. Verified, declared, and estimated gram totals are stored in separate columns.

## Explicit non-goals

- No component mass from PCB images
- No invented compositions
- No single fused “confidence score” across unrelated evidence dimensions
- No statistical confidence intervals unless the source supplies a range
