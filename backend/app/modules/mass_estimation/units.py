"""Unit conversion for mass and composition fractions."""

from __future__ import annotations

MASS_TO_GRAMS = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "mg": 0.001,
    "milligram": 0.001,
    "milligrams": 0.001,
    "kg": 1000.0,
    "kilogram": 1000.0,
    "kilograms": 1000.0,
    "ug": 1e-6,
    "µg": 1e-6,
    "microgram": 1e-6,
}


def normalize_unit(unit: str | None) -> str:
    return (unit or "").strip().lower().replace(".", "")


def to_grams(value: float, unit: str) -> float:
    key = normalize_unit(unit)
    if key not in MASS_TO_GRAMS:
        raise ValueError(f"Unsupported mass unit: {unit}")
    return value * MASS_TO_GRAMS[key]


def parse_numeric(raw: str) -> float:
    text = raw.strip().replace(",", "")
    # range "a-b" handled elsewhere
    return float(text)


def normalize_fraction(value: float, *, unit_or_kind: str | None = None) -> float:
    """Return mass fraction in [0, 1].

    Explicit percentage units convert /100. Explicit fraction units are left as-is
    (values >1 fail later validation). Bare/ambiguous values >1 and ≤100 convert
    as percentages.
    """
    kind = normalize_unit(unit_or_kind)
    if kind in {"%", "percent", "percentage", "wt%", "wt_percent"}:
        return value / 100.0
    if kind in {"fraction", "mass_fraction", "wt_fraction"}:
        return value
    if value > 1.0 and value <= 100.0:
        return value / 100.0
    return value
