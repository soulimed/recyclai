# Material Validation — Phase 5

Validation **rejects** invalid source data; it does not silently repair it.

## Checks

| Check | Behaviour |
|---|---|
| Negative mass | Reject |
| Invalid / unsupported unit | Reject |
| Mass fraction outside [0,1] after normalization | Reject |
| Invalid range (non-numeric, low > high, out of [0,1]) | Reject |
| Missing value for fraction/absolute kinds | Reject |
| Presence-only / unknown | Allowed without numeric value |
| Missing source on API create | Caller must supply `source_type` |
| Incompatible units | Reject at conversion |
| Estimated vs verified | Status propagation only; no auto-upgrade |
| Missing mass or composition | Result UNKNOWN / PARTIALLY_KNOWN; no fabricated grams |

## Duplicate / conflict policy

- New active component mass deactivates prior active mass for that component (history retained).
- Multiple composition rows for different materials are allowed.
- Conflicting same-material declarations are not auto-merged; reconciliation requires an explicit rule (not implemented as silent average). Prefer review (`REQUIRES_REVIEW`) over inventing a blend.

## Messages

API returns HTTP 400 with a clear `detail` string listing validation issue messages.
