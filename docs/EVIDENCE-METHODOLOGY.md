# Evidence Methodology — Phase 2

## Principle

Every component identity claim and material composition claim must carry evidence. Estimates are never presented as manufacturer-confirmed composition.

## Evidence categories (`EvidenceType`)

| Code | Meaning |
|---|---|
| `OFFICIAL_MANUFACTURER_DECLARATION` | Manufacturer substance/material declaration |
| `IPC_1752A_DECLARATION` | IPC-1752A structured declaration |
| `MANUFACTURER_DATASHEET` | Datasheet-linked claim (specs ≠ composition) |
| `VERIFIED_DATASET` | Curated/verified dataset or labelled synthetic fixture |
| `TECHNICAL_REFERENCE` | Secondary technical literature |
| `ESTIMATED_COMPONENT_FAMILY` | Family-level estimate with documented assumption |
| `UNVERIFIED` | Insufficient provenance |

## Claim verification levels (`ClaimVerificationLevel`)

| Level | Meaning |
|---|---|
| `VERIFIED` | Directly supported by an authoritative source |
| `PARTIALLY_VERIFIED` | Some fields supported; important gaps remain |
| `ESTIMATED` | Derived from documented assumptions / family data |
| `UNRESOLVED` | Insufficient evidence or unmatched material name |

## Confidence scores

Phase 2 does **not** emit arbitrary percentages. Optional numeric scores appear only as KB match scores (`0.7` partial / `1.0` exact) used for mapping thresholds — not as “composition confidence %”.

## Manual review

Review actions (`confirm`, `reject`, `select_candidate`, `needs_review`) write `component_reviews` with previous/new status and optional notes. Original extracted rows remain; reviews are append-only audit history.
