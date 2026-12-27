# Access Control — Phase 7B

Backend-enforced RBAC. Frontend nav filtering is **not** the security boundary.

## Roles

| Role | Capabilities |
|---|---|
| **ADMIN** | User management, material import, all project operations |
| **ANALYST** | Upload, analyse, report, assistant write, review |
| **REVIEWER** | Read analyses, perform reviews, read reports/assistant |
| **VIEWER** | Read authorized project data and reports; no writes |

Permission keys live in `app/core/roles.py` (`PERMISSIONS`).

## Project isolation

- Each user gets a personal workspace project on bootstrap/create.
- Access = project **owner** or `project_members` row (ADMIN sees all).
- Analyses / uploads scoped via `project_id`.
- Reports: `created_by_user_id` and/or linked BOM project.
- Assistant conversations: `owner_user_id` (non-admins see only own).

## Tested isolation

Automated tests cover cross-user report and conversation denial, viewer upload denial, and unauthorized Bearer rejection.

**Claim boundary:** isolation is validated for these paths. Full multi-tenant certification across every BOM/vision ID is not claimed beyond AUTH + project ownership model.
