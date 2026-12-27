# Material Knowledge Base — Phase 1B

Central versioned reference for CRM, SRM, and precious materials.

## Components

| Piece | Location |
|---|---|
| Models | `backend/app/db/models.py` (`Material`, aliases, classifications, sources, regulatory versions) |
| Service | `backend/app/modules/crm_srm/material_classification_service.py` |
| Import | `backend/app/modules/crm_srm/import_materials.py` + `backend/scripts/import_materials.py` |
| Future facade | `backend/app/modules/crm_srm/knowledge_interface.py` |
| Seed data | `data/reference/materials_eu_2024_1252.json` |

## Classification rules

- Classifications are **database rows**, never hardcoded Python dicts in business logic.
- A material may be CRM and SRM simultaneously.
- PRECIOUS is independent (e.g. gold/silver are precious but not CRM/SRM under Annexes I/II).
- Historical rows keep `effective_until`; active rows have `effective_until = null`.
- Manually verified materials (`manually_verified=true`) are not overwritten by re-import.

## Import

```bash
cd backend
python scripts/import_materials.py
# or
POST /api/v1/materials/import
```

Safe to re-run: duplicate materials/classifications for the same regulatory version are skipped.

## Search behaviour

- Exact name / alias / symbol preferred.
- Partial matches returned with lower score.
- Multiple hits are returned as an ambiguous set (no silent single pick).
