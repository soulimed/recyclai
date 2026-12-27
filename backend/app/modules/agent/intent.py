"""Natural-language intent detection (rule-based; no invented facts)."""

from __future__ import annotations

import re
from dataclasses import dataclass

INTENTS = [
    "MATERIAL_LOOKUP",
    "COMPONENT_LOOKUP",
    "BOM_ANALYSIS",
    "MATERIAL_INVENTORY",
    "CRM_SRM_ANALYSIS",
    "VISUAL_ANALYSIS",
    "EVIDENCE_LOOKUP",
    "ESTIMATION_EXPLANATION",
    "COVERAGE_ANALYSIS",
    "BOM_COMPARISON",
    "REPORT_EXPLANATION",
    "GENERAL_PROJECT_QUESTION",
    "UNSUPPORTED",
]


@dataclass
class IntentResult:
    intent: str
    confidence: float
    entities: dict
    needs_clarification: bool = False
    clarification_prompt: str | None = None


_PATTERNS: list[tuple[str, list[str]]] = [
    ("BOM_COMPARISON", [r"\bcompar(e|ison)\b", r"\bdifference\b.*\bbom\b", r"\btwo\s+bom"]),
    (
        "MATERIAL_LOOKUP",
        [
            r"\bclassified as\b",
            r"\bwhy is\b.*(gold|copper|tin|silver|palladium|platinum)",
            r"\blook\s*up\b.*(cu|au|ag|gold|copper|material)",
            r"\bmaterial\b.*(definition|symbol|alias)",
        ],
    ),
    ("CRM_SRM_ANALYSIS", [r"\bcrm\b", r"\bsrm\b", r"\bprecious\b", r"critical.?raw"]),
    (
        "COVERAGE_ANALYSIS",
        [
            r"\bcoverage\b",
            r"\bincomplete\b",
            r"\bwhat prevents\b",
            r"\bmissing evidence\b",
            r"\bunknown composition\b",
            r"\bno verified composition\b",
            r"\bwithout.*(composition|mass)\b",
        ],
    ),
    ("ESTIMATION_EXPLANATION", [r"\bestimat(e|ion|ed)\b", r"\bhow.*(calculat|derived|computed)\b", r"\bprovenance\b", r"\bwhy.*(mass|quantity)\b"]),
    ("EVIDENCE_LOOKUP", [r"\bevidence\b", r"\bsource(s)?\b", r"\bdeclaration\b", r"\bsupporting\b", r"\bcitation"]),
    ("MATERIAL_INVENTORY", [r"\binventory\b", r"\bmaterial quant", r"\bhow much\b.*(copper|gold|tin|silver|material)"]),
    ("VISUAL_ANALYSIS", [r"\bvisual\s*bom\b", r"\bdetection\b", r"\bocr\b", r"\bpcb\s*(image|vision|analysis)\b"]),
    ("REPORT_EXPLANATION", [r"\breport\b", r"\bxlsx\b", r"\bpdf\b", r"\bexport\b"]),
    ("BOM_ANALYSIS", [r"\bbom\b", r"\bunidentified\b", r"\bidentified component", r"\bboard\b.*(component|line)"]),
    ("COMPONENT_LOOKUP", [r"\bcomponent\b", r"\bpart\s*number\b", r"\bmpn\b", r"\bmanufacturer\b"]),
    ("GENERAL_PROJECT_QUESTION", [r"\bwhat can you\b", r"\bcapabilities\b", r"\bhow (do|does) recyclai\b", r"\bhelp\b"]),
]


def detect_intent(question: str, *, has_bom: bool, has_estimation: bool, has_visual: bool) -> IntentResult:
    text = (question or "").strip().lower()
    entities: dict = {}

    # Extract simple material/name tokens
    for name in ("gold", "copper", "tin", "silver", "palladium", "platinum", "neodymium", "tantalum"):
        if name in text:
            entities.setdefault("material_names", []).append(name)

    mpn = re.search(r"\b([A-Z0-9][A-Z0-9\-]{3,})\b", question or "")
    if mpn and mpn.group(1).upper() not in {"CRM", "SRM", "BOM", "OCR", "PDF", "XLSX", "UUID"}:
        entities["part_number"] = mpn.group(1)

    # UUID hints
    uuids = re.findall(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        (question or "").lower(),
    )
    if uuids:
        entities["ids"] = uuids

    best_intent = "UNSUPPORTED"
    best_score = 0.0
    for intent, patterns in _PATTERNS:
        hits = sum(1 for p in patterns if re.search(p, text, re.I))
        if hits:
            score = min(1.0, 0.45 + 0.25 * hits)
            if score > best_score:
                best_score = score
                best_intent = intent

    if best_intent == "UNSUPPORTED" and entities.get("material_names"):
        best_intent, best_score = "MATERIAL_LOOKUP", 0.55
    if best_intent == "UNSUPPORTED" and entities.get("part_number"):
        best_intent, best_score = "COMPONENT_LOOKUP", 0.55

    needs = False
    prompt = None
    # CRM/SRM with a named material can be answered from the KB without a BOM
    if best_intent == "CRM_SRM_ANALYSIS" and entities.get("material_names") and not has_estimation and not has_bom:
        best_intent = "MATERIAL_LOOKUP"
        best_score = max(best_score, 0.7)

    if best_intent == "VISUAL_ANALYSIS" and not has_visual and not entities.get("ids"):
        needs, prompt = True, "Please select a Visual BOM or PCB analysis, or paste its ID."
    elif best_intent in {
        "BOM_ANALYSIS",
        "MATERIAL_INVENTORY",
        "CRM_SRM_ANALYSIS",
        "ESTIMATION_EXPLANATION",
        "COVERAGE_ANALYSIS",
        "EVIDENCE_LOOKUP",
    } and not has_bom and not has_estimation and not entities.get("ids"):
        needs, prompt = (
            True,
            "Please select a BOM analysis and/or material estimation run so I can ground the answer.",
        )
    elif best_intent == "REPORT_EXPLANATION" and not entities.get("ids"):
        # Can list report catalogue without clarification
        pass
    if best_intent == "BOM_COMPARISON":
        # Need two BOM ids — conversation context may hold one; ask if unclear
        if len(entities.get("ids") or []) < 2 and not has_bom:
            needs, prompt = True, "Please provide two BOM analysis IDs to compare."

    return IntentResult(
        intent=best_intent,
        confidence=best_score,
        entities=entities,
        needs_clarification=needs,
        clarification_prompt=prompt,
    )
