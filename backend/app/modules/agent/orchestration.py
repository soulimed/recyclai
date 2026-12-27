"""Assistant orchestration pipeline."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.agent.answer_validation import validate_answer
from app.modules.agent.context import AssistantContext
from app.modules.agent.intent import detect_intent
from app.modules.agent.prompts import SYSTEM_POLISH, polish_user_prompt
from app.modules.agent.providers.registry import get_provider
from app.modules.agent.retrieval import execute_plan, plan_tools
from app.modules.agent.tools import AssistantTools


def _fmt_mass(row: dict) -> str:
    parts = []
    if row.get("verified_mass_g") is not None:
        parts.append(f"verified={row['verified_mass_g']} g")
    if row.get("declared_mass_g") is not None:
        parts.append(f"declared={row['declared_mass_g']} g")
    if row.get("estimated_mass_g") is not None:
        parts.append(f"estimated={row['estimated_mass_g']} g")
    if row.get("unknown"):
        parts.append("UNKNOWN quantity")
    if not parts:
        parts.append("no absolute mass recorded (not zero)")
    return ", ".join(parts)


def _build_deterministic_answer(
    *,
    intent: str,
    question: str,
    tool_results: list[dict[str, Any]],
    clarification: str | None = None,
) -> str:
    if clarification:
        return clarification

    lines: list[str] = []
    if intent == "UNSUPPORTED":
        return (
            "I can help with material lookups, component identification, BOM summaries, "
            "material inventories, CRM/SRM/precious questions, estimation provenance, "
            "coverage gaps, Visual BOMs, report metadata, and BOM comparisons — grounded in "
            "stored RECYCLAI records only. Please rephrase or select an analysis context."
        )

    if intent == "GENERAL_PROJECT_QUESTION":
        ctx = next((r for r in tool_results if r.get("tool") == "list_analysis_context"), None)
        data = (ctx or {}).get("data") or {}
        lines.append(
            "RECYCLAI Assistant answers from stored analyses only. "
            "LLM polishing is optional and never invents facts."
        )
        lines.append(
            f"Available now: {len(data.get('bom_analyses') or [])} BOMs, "
            f"{len(data.get('estimation_runs') or [])} estimation runs, "
            f"{len(data.get('visual_boms') or [])} Visual BOMs, "
            f"{len(data.get('reports') or [])} reports."
        )
        lines.append(
            "Suggested: “Which CRM materials are in this estimation run?” "
            "or “What prevents this analysis from being complete?”"
        )
        return "\n".join(lines)

    for result in tool_results:
        if not result.get("ok"):
            if result.get("error"):
                lines.append(f"Tool note: {result['error']}")
            continue
        tool = result.get("tool")
        data = result.get("data") or {}

        if tool == "search_materials":
            if "matches" in data:
                if not data["matches"]:
                    lines.append("No materials matched that query in the knowledge base.")
                else:
                    lines.append("Material knowledge matches:")
                    for m in data["matches"][:10]:
                        lines.append(
                            f"- {m.get('name')} ({m.get('symbol')}): "
                            f"CRM={m.get('crm')} SRM={m.get('srm')} precious={m.get('precious')} "
                            f"[/knowledge/{m.get('material_id')}]"
                        )
            if "materials" in data:
                label = "Listed materials"
                lines.append(f"{label} ({len(data['materials'])} shown):")
                for m in data["materials"][:15]:
                    lines.append(f"- {m.get('name')} ({m.get('symbol')})")

        elif tool == "get_material_details":
            meta = data.get("metadata") or {}
            cls = data.get("classification") or {}
            lines.append(
                f"{meta.get('standardized_name')} ({meta.get('chemical_symbol')}): "
                f"CRM={cls.get('crm')} SRM={cls.get('srm')} precious={cls.get('precious')}."
            )
            hist = cls.get("history") or []
            if hist:
                lines.append(f"Classification history entries: {len(hist)} (see evidence).")
            else:
                lines.append("No classification history rows were returned.")

        elif tool == "search_components":
            comps = data.get("components") or []
            if not comps:
                lines.append("No components matched.")
            else:
                lines.append("Components:")
                for c in comps[:15]:
                    lines.append(
                        f"- {c.get('part_number')} ({c.get('manufacturer')}) [/components/{c.get('component_id')}]"
                    )

        elif tool == "get_component_details":
            lines.append(
                f"Component {data.get('part_number')} ({data.get('manufacturer')}). "
                f"Active mass: {data.get('active_mass_g') if data.get('active_mass_g') is not None else 'UNKNOWN'} g."
            )
            mats = data.get("phase2_materials") or []
            if not mats:
                lines.append("No verified composition declarations are stored for this component.")
            else:
                lines.append("Declared/estimated material rows:")
                for m in mats:
                    lines.append(
                        f"- {m.get('name')}: value={m.get('mass_value')} fraction={m.get('mass_fraction')} "
                        f"unit={m.get('unit')} status={m.get('verification_status')}/{m.get('estimation_status')}"
                    )

        elif tool == "get_bom_summary":
            lines.append(
                f"BOM {data.get('bom_analysis_id')} ({data.get('board_name')}): "
                f"status={data.get('status')}, rows={data.get('total_rows')}, "
                f"identified={data.get('identified_components')}, "
                f"unidentified={data.get('unidentified_components')}, "
                f"invalid={data.get('invalid_rows')}."
            )
            unk = data.get("unidentified_lines") or []
            if unk:
                lines.append("Sample unidentified / unresolved lines:")
                for u in unk[:8]:
                    lines.append(f"- row {u.get('row')}: {u.get('part_number')} ({u.get('status')})")

        elif tool == "get_material_inventory":
            lines.append(
                f"Estimation run {data.get('run_id')} methodology={data.get('methodology_version')}."
            )
            lines.append(str(data.get("note") or ""))
            inv = data.get("inventory") or []
            crm = [r for r in inv if r.get("crm")]
            if "crm" in question.lower() or "precious" in question.lower() or "srm" in question.lower():
                subset = inv
                if "precious" in question.lower():
                    subset = [r for r in inv if r.get("precious")]
                elif "srm" in question.lower():
                    subset = [r for r in inv if r.get("srm")]
                elif "crm" in question.lower():
                    subset = crm
                lines.append(f"Matching inventory rows ({len(subset)}):")
                for r in subset[:20]:
                    lines.append(
                        f"- {r.get('material_name')} [{r.get('result_status')}]: {_fmt_mass(r)}"
                    )
            else:
                lines.append(f"Materials in inventory: {len(inv)}")
                for r in inv[:15]:
                    lines.append(
                        f"- {r.get('material_name')} [{r.get('result_status')}]: {_fmt_mass(r)}"
                    )
            cov = data.get("coverage") or {}
            if cov:
                lines.append(f"Coverage: {json.dumps(cov)}")

        elif tool == "get_estimation_provenance":
            rows = data.get("rows") or []
            lines.append(f"Estimation provenance (methodology {data.get('methodology_version')}):")
            if not rows:
                lines.append("No matching material rows in this run.")
            for r in rows[:10]:
                lines.append(f"- {r.get('material_name')} [{r.get('result_status')}]: {_fmt_mass(r)}")

        elif tool == "get_coverage_metrics":
            cov = data.get("coverage") or {}
            lines.append("What prevents completeness (from stored coverage):")
            for k, v in cov.items():
                lines.append(f"- {k}: {v}")
            lines.append("Missing composition/mass is UNKNOWN — never interpreted as zero.")
            unk_qty = cov.get("components_with_unknown_composition_qty")
            if unk_qty:
                lines.append(
                    f"Components with unknown composition (quantity): {unk_qty}."
                )

        elif tool == "get_visual_bom":
            lines.append(
                f"Visual BOM {data.get('visual_bom_id')} status={data.get('status')}. "
                f"{data.get('caveat')}"
            )
            for line in (data.get("lines") or [])[:15]:
                lines.append(
                    f"- {line.get('part_number') or line.get('ocr_text') or '—'} "
                    f"id_status={line.get('identification_status')} "
                    f"review={line.get('review_status')} qty={line.get('quantity')} (detection count)"
                )

        elif tool == "compare_bom_analyses":
            lines.append("BOM comparison (factual deltas, not improvement claims):")
            lines.append(f"A: {data.get('bom_a')}")
            lines.append(f"B: {data.get('bom_b')}")
            lines.append(f"Deltas: {data.get('deltas')}")
            for w in data.get("warnings") or []:
                lines.append(f"Warning: {w}")
            if data.get("estimation_compare"):
                lines.append("Estimation material compare available in tool data / evidence.")

        elif tool == "get_report_details":
            lines.append(
                f"Report {data.get('id')}: type={data.get('report_type')} format={data.get('format')} "
                f"status={data.get('status')} schema={data.get('schema_version')}."
            )
            if data.get("warnings"):
                lines.append(f"Report warnings: {data.get('warnings')}")

        elif tool == "search_evidence":
            if data.get("message"):
                lines.append(data["message"])
            else:
                lines.append("Evidence retrieved from stored records (see citations).")

        elif tool == "list_analysis_context":
            lines.append(
                f"Context catalogue: BOMs={len(data.get('bom_analyses') or [])}, "
                f"runs={len(data.get('estimation_runs') or [])}, "
                f"visual={len(data.get('visual_boms') or [])}."
            )

    if not lines:
        return (
            "I could not assemble an evidence-backed answer from stored RECYCLAI records. "
            "Select a BOM/estimation/Visual BOM context or refine the question."
        )
    return "\n".join(lines)


class AssistantOrchestrator:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.tools = AssistantTools(db)
        self.settings = get_settings()

    def handle(self, *, question: str, ctx: AssistantContext) -> dict[str, Any]:
        intent = detect_intent(
            question,
            has_bom=ctx.has_bom,
            has_estimation=ctx.has_estimation,
            has_visual=ctx.has_visual,
        )

        # Attach second BOM id from entities for comparison
        ids = intent.entities.get("ids") or []
        if intent.intent == "BOM_COMPARISON" and len(ids) >= 2:
            try:
                from uuid import UUID

                if not ctx.bom_analysis_id:
                    ctx.bom_analysis_id = UUID(ids[0])
                ctx.compare_bom_b_id = UUID(ids[1])
                intent.needs_clarification = False
                intent.clarification_prompt = None
            except ValueError:
                pass

        if intent.needs_clarification and intent.clarification_prompt:
            answer = intent.clarification_prompt
            return {
                "intent": intent.intent,
                "confidence": intent.confidence,
                "answer": answer,
                "evidence": [],
                "tool_calls": [],
                "clarification_needed": True,
                "warnings": ["Clarification required — no arbitrary analysis was selected"],
                "provider_meta": {"mode": "deterministic", "provider": "none"},
            }

        plan = plan_tools(intent.intent, intent.entities, ctx)
        tool_results = execute_plan(self.tools, plan)
        evidence: list[dict[str, Any]] = []
        for r in tool_results:
            evidence.extend(r.get("evidence") or [])

        draft = _build_deterministic_answer(
            intent=intent.intent,
            question=question,
            tool_results=tool_results,
        )
        answer, warnings, _ok = validate_answer(
            answer=draft,
            evidence=evidence,
            tool_results=tool_results,
            intent=intent.intent,
        )

        provider_meta: dict[str, Any] = {
            "mode": "deterministic",
            "provider": "none",
            "model": None,
        }
        if self.settings.assistant_enable_llm_polish:
            provider = get_provider(self.settings)
            if provider.available():
                polished = provider.generate(system=SYSTEM_POLISH, user=polish_user_prompt(answer))
                provider_meta = {
                    "mode": "deterministic+llm_polish",
                    "provider": polished.provider,
                    "model": polished.model,
                    "error": polished.error,
                    "metadata": polished.metadata,
                }
                if polished.text and not polished.error:
                    # Re-validate after polish
                    answer, extra_warnings, _ = validate_answer(
                        answer=polished.text,
                        evidence=evidence,
                        tool_results=tool_results,
                        intent=intent.intent,
                    )
                    warnings.extend(extra_warnings)
                elif polished.error:
                    warnings.append(f"LLM polish skipped: {polished.error}")

        return {
            "intent": intent.intent,
            "confidence": intent.confidence,
            "answer": answer,
            "evidence": evidence,
            "tool_calls": [
                {"tool": r.get("tool"), "ok": r.get("ok"), "error": r.get("error")} for r in tool_results
            ],
            "clarification_needed": False,
            "warnings": warnings,
            "provider_meta": provider_meta,
            "entities": intent.entities,
        }
