# Phase 8H — Inference coverage investigation

**Generated:** 2026-12-19T12:27:57.850075+00:00
**No training.** Checkpoints unchanged. Profile: `precision_v1`.

## Selection (validation, full-frame only)

Selected: **val_full_640_precision_v1**
Criterion: max usable_coverage among full-val configs with precision>=0.6209; tie-break F1

| Run | Scope | Usable% | P | R | F1 | s/img |
|---|---|---:|---:|---:|---:|---:|
| val_full_416_precision_v1 | validation_full | 3.07 | 0.689873417721519 | 0.032781954887218044 | 0.06258972150445019 | 0.11 |
| val_full_640_precision_v1 | validation_full | 4.15 | 0.6460176991150443 | 0.043909774436090225 | 0.0822303576457336 | 0.14 |
| val_tiled_416_tile640_ov20_EXPLORATORY | validation_exploratory_subset | 4.70 | 0.41975308641975306 | 0.04843304843304843 | 0.08684546615581099 | 1.60 |
| val_tiled_640_tile640_ov20_EXPLORATORY | validation_exploratory_subset | 1.54 | 0.136986301369863 | 0.016246953696181964 | 0.02904865649963689 | 3.70 |
| val_full_416_on_exploratory_subset | validation_exploratory_subset | 1.50 | 0.5384615384615384 | 0.014957264957264958 | 0.02910602910602911 | 0.10 |
| val_full_640_on_exploratory_subset | validation_exploratory_subset | 2.99 | 0.5384615384615384 | 0.029914529914529916 | 0.05668016194331984 | 0.14 |
| test_full_416_precision_v1 | test_once | 3.23 | 0.6571428571428571 | 0.03619197482297404 | 0.0686055182699478 | 0.11 |
| test_full_640_precision_v1_SELECTED | test_once | 5.23 | 0.6180257510729614 | 0.05664830841856806 | 0.10378378378378379 | 0.14 |

## Exploratory tiled (subset — not used for promotion without full-val confirmation)

Subset size: 20 (and 10 for 640-tiled). Compare only against `*_on_exploratory_subset` rows.

## Held-out test (once)

| Run | Usable% | Missed% | P | R | F1 |
|---|---:|---:|---:|---:|---:|
| test_full_416_precision_v1 | 3.23 | 93.43 | 0.6571428571428571 | 0.03619197482297404 | 0.0686055182699478 |
| test_full_640_precision_v1_SELECTED | 5.23 | 88.83 | 0.6180257510729614 | 0.05664830841856806 | 0.10378378378378379 |

**Coverage improved vs 416 on test:** YES

## Limitations

- Tiled results on a subset are **exploratory** only.
- CPU runtime grows roughly with tiles × images; 640-tiled is expensive.
- precision_v1 still suppresses low-conf boxes — coverage gains may be capped.
- No claim of external generalization.
