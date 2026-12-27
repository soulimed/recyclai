"""Validation for mass and composition evidence — never silently repairs invalid data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.modules.mass_estimation.units import normalize_fraction, normalize_unit, parse_numeric, to_grams


@dataclass
class ValidationIssue:
    code: str
    message: str
    field: str | None = None


@dataclass
class ValidationResult:
    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    normalized: dict[str, Any] = field(default_factory=dict)

    def raise_if_invalid(self) -> None:
        if not self.ok:
            raise ValueError("; ".join(i.message for i in self.issues))


def validate_mass_input(original_value: str, original_unit: str) -> ValidationResult:
    issues: list[ValidationIssue] = []
    normalized: dict[str, Any] = {}
    try:
        value = parse_numeric(original_value)
    except ValueError:
        return ValidationResult(
            False, [ValidationIssue("invalid_mass", f"Non-numeric mass: {original_value}", "original_value")]
        )
    if value < 0:
        issues.append(ValidationIssue("negative_mass", f"Negative mass not allowed: {value}", "original_value"))
    unit = normalize_unit(original_unit)
    if unit not in {"g", "gram", "grams", "mg", "milligram", "milligrams", "kg", "kilogram", "kilograms", "ug", "µg", "microgram"}:
        issues.append(ValidationIssue("invalid_unit", f"Unsupported or missing mass unit: {original_unit}", "original_unit"))
    else:
        try:
            normalized["normalized_value_g"] = to_grams(value, unit)
        except ValueError as exc:
            issues.append(ValidationIssue("unit_conversion", str(exc), "original_unit"))
    return ValidationResult(ok=len(issues) == 0, issues=issues, normalized=normalized)


def validate_composition_input(
    *,
    composition_kind: str,
    original_value: str | None,
    original_unit: str | None,
) -> ValidationResult:
    issues: list[ValidationIssue] = []
    normalized: dict[str, Any] = {"composition_kind": composition_kind}
    kind = composition_kind.strip().lower()

    if kind == "presence_only":
        normalized.update({"normalized_fraction": None, "absolute_mass_g": None})
        return ValidationResult(True, [], normalized)
    if kind == "unknown":
        return ValidationResult(True, [], {"composition_kind": "unknown"})

    if not original_value or not str(original_value).strip():
        issues.append(ValidationIssue("missing_value", "Composition value required for this kind", "original_value"))
        return ValidationResult(False, issues, normalized)

    raw = str(original_value).strip()

    if kind == "range":
        parts = raw.replace("–", "-").split("-")
        if len(parts) != 2:
            issues.append(ValidationIssue("invalid_range", f"Range must be low-high: {raw}", "original_value"))
            return ValidationResult(False, issues, normalized)
        try:
            low = normalize_fraction(parse_numeric(parts[0]), unit_or_kind=original_unit)
            high = normalize_fraction(parse_numeric(parts[1]), unit_or_kind=original_unit)
        except ValueError:
            issues.append(ValidationIssue("invalid_range", f"Non-numeric range: {raw}", "original_value"))
            return ValidationResult(False, issues, normalized)
        if low < 0 or high < 0 or low > 1 or high > 1 or low > high:
            issues.append(ValidationIssue("fraction_range", f"Fraction range invalid: {low}-{high}", "original_value"))
        normalized.update({"range_low_fraction": low, "range_high_fraction": high, "normalized_fraction": None})
        return ValidationResult(ok=len(issues) == 0, issues=issues, normalized=normalized)

    try:
        value = parse_numeric(raw)
    except ValueError:
        issues.append(ValidationIssue("invalid_value", f"Non-numeric composition: {raw}", "original_value"))
        return ValidationResult(False, issues, normalized)

    if kind == "absolute_mass":
        if value < 0:
            issues.append(ValidationIssue("negative_mass", "Negative absolute mass", "original_value"))
        try:
            grams = to_grams(value, original_unit or "g")
            normalized["absolute_mass_g"] = grams
        except ValueError as exc:
            issues.append(ValidationIssue("invalid_unit", str(exc), "original_unit"))
        return ValidationResult(ok=len(issues) == 0, issues=issues, normalized=normalized)

    # mass_fraction or percentage
    frac = normalize_fraction(value, unit_or_kind=original_unit if kind == "percentage" else (original_unit or "fraction"))
    if kind == "percentage":
        frac = normalize_fraction(value, unit_or_kind="%")
    if frac < 0 or frac > 1:
        issues.append(
            ValidationIssue("fraction_out_of_range", f"Mass fraction must be in [0,1], got {frac}", "original_value")
        )
    normalized["normalized_fraction"] = frac
    return ValidationResult(ok=len(issues) == 0, issues=issues, normalized=normalized)


VERIFIED_STATUSES = {"VERIFIED", "MANUALLY_VERIFIED"}
DECLARED_STATUSES = {"SOURCE_DECLARED", "DECLARED", "UNVERIFIED"}
ESTIMATED_STATUSES = {"ESTIMATED", "LABELLED_ESTIMATE"}
