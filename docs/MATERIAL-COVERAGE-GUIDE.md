# Material Coverage Guide — Phase 5

Every estimation run stores a `coverage` object:

| Metric | Meaning |
|---|---|
| `total_component_quantity` | Sum of BOM (or Visual BOM) quantities used |
| `identified_component_quantity` | Same as total for lines that enter estimation |
| `components_with_known_mass_qty` | Qty with active normalized component mass |
| `components_with_known_composition_qty` | Qty with usable composition evidence |
| `components_with_mass_and_composition_qty` | Qty with both (calculable absolute mass path) |
| `components_with_partial_composition_qty` | Qty with some presence-only / incomplete rows |
| `components_with_unknown_composition_qty` | Qty with no composition evidence |

## UI expectations

- Show coverage before or beside inventory totals.
- Separate verified / declared / estimated gram columns.
- Surface UNKNOWN and PARTIALLY_KNOWN rows explicitly.
- Allow drill-down from a result to provenance (BOM line, mass evidence id, composition evidence id, formula).

## Ranges

When sources provide ranges, preserve lower and upper bounds. Do not invent statistical intervals.
