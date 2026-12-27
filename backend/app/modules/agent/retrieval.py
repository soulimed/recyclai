"""Intent → tool plan → structured retrieval (prioritize exact records)."""

from __future__ import annotations

from typing import Any

from app.modules.agent.context import AssistantContext
from app.modules.agent.intent import IntentResult
from app.modules.agent.tools import AssistantTools


def plan_tools(intent: str, entities: dict, ctx: AssistantContext) -> list[tuple[str, dict[str, Any]]]:
    """Return ordered (tool_name, kwargs) calls."""
    calls: list[tuple[str, dict[str, Any]]] = []
    material_names = entities.get("material_names") or []
    part = entities.get("part_number")
    ids = entities.get("ids") or []

    if intent == "MATERIAL_LOOKUP":
        q = material_names[0] if material_names else part or ""
        if q:
            calls.append(("search_materials", {"query": q}))
        else:
            calls.append(("search_materials", {"query": ""}))
    elif intent == "CRM_SRM_ANALYSIS":
        if "precious" in (material_names or []) or True:
            # Prefer inventory if estimation selected
            if ctx.estimation_run_id:
                calls.append(("get_material_inventory", {"estimation_run_id": str(ctx.estimation_run_id)}))
            calls.append(("search_materials", {"classification": "CRM"}))
            calls.append(("search_materials", {"classification": "SRM"}))
            calls.append(("search_materials", {"classification": "PRECIOUS"}))
    elif intent == "COMPONENT_LOOKUP":
        calls.append(("search_components", {"query": part or (material_names[0] if material_names else "")}))
        if ids:
            calls.append(("get_component_details", {"component_id": ids[0]}))
    elif intent == "BOM_ANALYSIS":
        bom_id = str(ctx.bom_analysis_id) if ctx.bom_analysis_id else (ids[0] if ids else None)
        if bom_id:
            calls.append(("get_bom_summary", {"bom_analysis_id": bom_id}))
    elif intent == "MATERIAL_INVENTORY":
        run_id = str(ctx.estimation_run_id) if ctx.estimation_run_id else None
        if run_id:
            calls.append(("get_material_inventory", {"estimation_run_id": run_id}))
        elif ctx.bom_analysis_id:
            calls.append(("get_bom_summary", {"bom_analysis_id": str(ctx.bom_analysis_id)}))
    elif intent == "VISUAL_ANALYSIS":
        vid = str(ctx.visual_bom_id) if ctx.visual_bom_id else (ids[0] if ids else None)
        if vid:
            calls.append(("get_visual_bom", {"visual_bom_id": vid}))
    elif intent == "EVIDENCE_LOOKUP":
        kwargs: dict[str, Any] = {}
        if ctx.estimation_run_id:
            kwargs["estimation_run_id"] = str(ctx.estimation_run_id)
        if material_names:
            kwargs["material_name"] = material_names[0]
        if ids:
            kwargs["component_id"] = ids[0]
        calls.append(("search_evidence", kwargs))
    elif intent == "ESTIMATION_EXPLANATION":
        if ctx.estimation_run_id:
            name = material_names[0] if material_names else None
            calls.append(
                (
                    "get_estimation_provenance",
                    {"estimation_run_id": str(ctx.estimation_run_id), "material_name": name},
                )
            )
    elif intent == "COVERAGE_ANALYSIS":
        if ctx.estimation_run_id:
            calls.append(("get_coverage_metrics", {"estimation_run_id": str(ctx.estimation_run_id)}))
            calls.append(("get_material_inventory", {"estimation_run_id": str(ctx.estimation_run_id)}))
        if ctx.bom_analysis_id:
            calls.append(("get_bom_summary", {"bom_analysis_id": str(ctx.bom_analysis_id)}))
    elif intent == "BOM_COMPARISON":
        a = str(ctx.bom_analysis_id) if ctx.bom_analysis_id else (ids[0] if ids else None)
        b = str(ctx.compare_bom_b_id) if ctx.compare_bom_b_id else (ids[1] if len(ids) > 1 else None)
        if a and b:
            calls.append(("compare_bom_analyses", {"bom_a_id": a, "bom_b_id": b}))
    elif intent == "REPORT_EXPLANATION":
        if ids:
            calls.append(("get_report_details", {"report_id": ids[0]}))
        else:
            calls.append(("list_analysis_context", {}))
    elif intent == "GENERAL_PROJECT_QUESTION":
        calls.append(("list_analysis_context", {}))
    else:
        calls.append(("list_analysis_context", {}))

    return calls


def execute_plan(tools: AssistantTools, plan: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    results = []
    for name, kwargs in plan:
        # Drop None kwargs
        clean = {k: v for k, v in kwargs.items() if v is not None}
        out = tools.run(name, **clean)
        out["tool"] = name
        results.append(out)
    return results
