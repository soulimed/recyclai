# Reference data

## `materials_eu_2024_1252.json`

Version-controlled seed for Phase 1B.

- Regulation (EU) 2024/1252 Annex I (SRM) and Annex II (CRM)
- Separate PRECIOUS classifications for Au, Ag, and PGM individuals/group
- Retrieval date and EUR-Lex / RMIS URLs embedded in `meta` and `sources`

Import via:

```bash
cd backend
python scripts/import_materials.py
```

or `POST /api/v1/materials/import`.

Do not edit production classifications only in the database without updating this file (or a successor versioned dataset).
