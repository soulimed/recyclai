# Security Review — Phase 7B

Shared-local / academic shared-server posture. **Not** a penetration-test clearance or compliance certification.

## Findings

| ID | Area | Severity | Status |
|---|---|---|---|
| AUTH-001 | API authentication / authorization | Was critical | **Resolved** — JWT + RBAC; public routes documented |
| AUTH-002 | Cross-user report/conversation access | High | **Mitigated** — ownership checks + tests |
| CORS | Default localhost origins (not `*`) | Low | OK for academic localhost |
| Upload | Extension + size + MIME sniff | Medium mitigated | Partial — not antivirus |
| Path | Upload/report path traversal | Medium mitigated | Rejected in sanitize + report storage |
| SQL | SQLAlchemy ORM | Low | Parameterized |
| Secrets | `.env` / empty key defaults | Medium | Placeholders in `.env.example`; Compose requires secrets |
| Logs | Correlation IDs; no password logging | Low | Structured access logs |
| JWT | Dev fallback secret | Medium | Allowed only in development/test/local |
| Exec | No shell of uploads | OK | |

## Explicit remaining gaps

- Not a hardened internet-facing production system (TLS termination, WAF, rate limits, SSO).
- BOM/vision/estimation ID isolation relies on project membership model; expand audits as needed.
- Refresh tokens in browser `localStorage` (XSS risk if script injection occurs).
- No MFA.

## Verified in automated tests

`tests/test_auth_security.py` + `tests/qa/test_security_review.py`:

- Login success/failure, disabled accounts, logout revocation
- Password hashing (bcrypt, not plaintext)
- Role permission matrix
- Unauthorized Bearer → 401
- Viewer cannot upload
- Cross-user report / conversation denial
- Path traversal rejection
- Secrets empty in defaults

## Do not claim

- Production hardening complete
- SOC2 / ISO / GDPR control attestation
- Absolute multi-tenant isolation for every endpoint without further audit
