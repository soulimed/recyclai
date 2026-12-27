# Authentication Guide — Phase 7B

## Mechanism

- **Passwords:** bcrypt (cost 12); never stored plaintext.
- **Access token:** JWT (`HS256`), short-lived (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 30).
- **Refresh token:** opaque random token; only SHA-256 hash stored in `auth_sessions`.
- **Logout:** revokes refresh session (`revoked_at`). Access tokens expire naturally.
- **Disabled accounts:** `is_active=false` blocks login and API use.

## Public endpoints

- `GET /health`, `GET /ready`
- `GET /api/v1/health`, `GET /api/v1/ready`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/bootstrap` (only when no login-capable users exist)
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`

All other `/api/v1/*` routes require `Authorization: Bearer <access_token>`.

## Bootstrap

Creates the first **ADMIN**. Rejected once any user with a password hash exists. No default production password is shipped.

## Password policy

Minimum 10 characters with upper, lower, and digit.

## Configuration

| Variable | Notes |
|---|---|
| `JWT_SECRET` | Required for `ENVIRONMENT` outside development/test/local |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access JWT lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh session lifetime |
