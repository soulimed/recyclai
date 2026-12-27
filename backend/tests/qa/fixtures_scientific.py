"""Independently checked scientific fixtures for Phase 7A.

These expected values were computed by hand from the stated inputs.
They validate software arithmetic only — not laboratory chemical accuracy.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MassCase:
    value: float
    unit: str
    expected_g: float


@dataclass(frozen=True)
class FractionCase:
    value: float
    unit: str
    expected_fraction: float


@dataclass(frozen=True)
class AbsoluteCalcCase:
    quantity: float
    component_mass_g: float
    fraction: float
    expected_material_g: float


@dataclass(frozen=True)
class RangeCalcCase:
    quantity: float
    component_mass_g: float
    low: float
    high: float
    expected_low_g: float
    expected_high_g: float


# Hand-checked: 1 kg = 1000 g; 500 mg = 0.5 g; 2 µg = 2e-6 g
MASS_CASES = [
    MassCase(1.0, "kg", 1000.0),
    MassCase(500.0, "mg", 0.5),
    MassCase(2.0, "g", 2.0),
    MassCase(2.0, "ug", 2e-6),
]

# Hand-checked percentages and fractions
FRACTION_CASES = [
    FractionCase(25.0, "%", 0.25),
    FractionCase(0.02, "fraction", 0.02),
    FractionCase(10.0, "", 0.10),  # ambiguous bare >1 treated as percent
]

# qty × mass × fraction
# 3 × 10 g × 0.02 = 0.6 g
# 4 × 2.5 g absolute copper equivalent via fraction 1.0 → 10 g
ABSOLUTE_CALC_CASES = [
    AbsoluteCalcCase(3.0, 10.0, 0.02, 0.6),
    AbsoluteCalcCase(4.0, 2.5, 1.0, 10.0),
    AbsoluteCalcCase(1.0, 100.0, 0.0, 0.0),
]

# 1 × 100 g × [0.01, 0.03] = [1.0, 3.0] g
RANGE_CALC_CASES = [
    RangeCalcCase(1.0, 100.0, 0.01, 0.03, 1.0, 3.0),
    RangeCalcCase(2.0, 50.0, 0.1, 0.2, 10.0, 20.0),
]

# Aggregation: two lines of same material must sum, not double-count wrongly
# Line A: 2 × 5 g × 0.1 Au = 1.0 g
# Line B: 3 × 5 g × 0.1 Au = 1.5 g
# Total Au = 2.5 g
AGGREGATION_EXPECTED_AU_G = 2.5

# Phase 7C — additional hand-checked cases (synthetic labelled fixtures)
# Partial composition: fractions 0.3 + 0.2 = 0.5 remaining unknown (not coerced to zero)
PARTIAL_COMPOSITION_SUM = 0.5
PARTIAL_UNKNOWN_REMAINDER = 0.5

# Conflicting declarations must not be silently averaged in fixtures expectations:
# Verified 0.1 Au vs estimated 0.5 Au → reported separately (verified wins for verified totals)
CONFLICT_VERIFIED_AU_FRACTION = 0.1
CONFLICT_ESTIMATED_AU_FRACTION = 0.5

# Absolute declaration: 250 mg copper absolute on qty 2 → 0.5 g total Cu
# (if treated as absolute per component × qty)
ABSOLUTE_CU_MG = 250.0
ABSOLUTE_CU_QTY = 2.0
ABSOLUTE_CU_EXPECTED_G = 0.5  # 250mg * 2 = 500mg = 0.5g

# Percentage normalization: 12.5% of 8 g × qty 1 = 1.0 g
PCT_CASE_EXPECTED_G = 1.0
