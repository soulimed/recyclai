# Material Aggregation — Phase 3

## Formula

For each BOM line with an identified component:

```text
line_contribution = BOM_quantity × per_component_material_mass
```

Only when `mass_value` and `unit` are present on the component material row.

Board total for a material **within one unit**:

```text
declared_total[unit] = Σ line_contribution  (declared / verified rows)
estimated_total[unit] = Σ line_contribution (estimated rows)
```

## Rules

1. **Never merge incompatible units** — `g` and `mg` stay separate lists.
2. **Never invent percentages or board weights** — mass fraction alone cannot produce absolute mass.
3. **Unknown ≠ zero** — if mass cannot be calculated, set `unknown_quantity=true` and explain why.
4. **Declared vs estimated stay separate** — estimates never inflate declared totals.
5. **Quantity aware** — duplicate part numbers on different lines multiply by each line’s quantity.
6. **Evidence preserved** — aggregation references BOM line IDs, component IDs, evidence types, and verification levels.

## Declared vs estimated

A component material row is treated as **declared** when:

- `estimation_status` is not `estimated`, and
- `confidence` is `VERIFIED` or `PARTIALLY_VERIFIED`.

Otherwise absolute mass (if any) goes to **estimated**.

## Presence-only case

Synthetic Phase 2 fixtures often store `mass_fraction` without absolute mass. Aggregation still lists the material (CRM/SRM/precious flags included) with unknown absolute quantity.
