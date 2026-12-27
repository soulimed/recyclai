"""MODULE F — Material composition engine (Phase 2 extraction/mapping)."""

from app.modules.composition.material_extraction import map_and_persist_materials, parse_declaration_rows

__all__ = ["map_and_persist_materials", "parse_declaration_rows", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "composition", "status": "active", "phase": "2"}
