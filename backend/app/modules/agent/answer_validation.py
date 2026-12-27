"""Validate assistant answers against retrieved evidence — block fabrication."""

from __future__ import annotations

from typing import Any


FORBIDDEN_CLAIMS = [
    "inferred from the image",
    "inferred from the pcb photo",
    "assumed mass",
    "assumed composition",
    "treated as zero",
    "missing values as zero",
]


def validate_answer(
    *,
    answer: str,
    evidence: list[dict[str, Any]],
    tool_results: list[dict[str, Any]],
    intent: str,
) -> tuple[str, list[str], bool]:
    """Return (answer, warnings, ok)."""
    warnings: list[str] = []
    text = answer or ""
    lower = text.lower()

    for phrase in FORBIDDEN_CLAIMS:
        if phrase in lower:
            warnings.append(f"Removed unsafe claim pattern: {phrase}")
            text = text.replace(phrase, "[redacted unsafe claim]")
            text = text.replace(phrase.title(), "[redacted unsafe claim]")

    # If factual analysis intent but no evidence and tools returned nothing useful
    analysis_intents = {
        "BOM_ANALYSIS",
        "MATERIAL_INVENTORY",
        "CRM_SRM_ANALYSIS",
        "ESTIMATION_EXPLANATION",
        "EVIDENCE_LOOKUP",
        "COVERAGE_ANALYSIS",
        "VISUAL_ANALYSIS",
        "REPORT_EXPLANATION",
        "BOM_COMPARISON",
    }
    if intent in analysis_intents and not evidence:
        any_ok = any(r.get("ok") and r.get("data") for r in tool_results)
        if not any_ok:
            warnings.append("No supporting RECYCLAI records found for this question")
            if "no supporting" not in lower:
                text = (
                    text.rstrip()
                    + "\n\nNo supporting evidence was found in stored RECYCLAI records for this claim."
                )

    # Ensure unknown/missing messaging when coverage shows unknowns
    for result in tool_results:
        cov = (result.get("data") or {}).get("coverage") or {}
        unk = cov.get("components_with_unknown_composition_qty")
        if unk and "unknown" not in lower:
            warnings.append("Coverage indicates unknown composition quantities")
            text += (
                f"\n\nCoverage note: {unk} component quantity has unknown composition "
                "(not treated as zero)."
            )
            break

    return text.strip(), warnings, True
