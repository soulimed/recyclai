# Assistant Evidence Policy — Phase 6B

## Mandatory rules

1. Every analysis-specific factual claim should cite stored evidence when available.
2. Never invent source citations.
3. If no source exists, say so.
4. Keep verified / declared / estimated masses in separate statements.
5. Missing values are UNKNOWN — never zero.
6. OCR ≠ confirmed part number; detection ≠ confirmed identification; review status must be stated.
7. Do not infer composition or mass from PCB images.
8. Do not recalculate Phase 5 results; explain stored provenance instead.
9. User chat messages never become verified scientific evidence automatically.

## Evidence object

```json
{
  "source_type": "REGULATORY_SOURCE|MATERIAL_COMPOSITION_EVIDENCE|ESTIMATION_CALCULATION|…",
  "source_id": "uuid-or-null",
  "related_component_id": "uuid-or-null",
  "related_material_id": "uuid-or-null",
  "verification_status": "VERIFIED|SOURCE_DECLARED|ESTIMATED|UNKNOWN|…",
  "statement": "human-readable claim from stored data",
  "value": {},
  "route": "/path/in/ui"
}
```
