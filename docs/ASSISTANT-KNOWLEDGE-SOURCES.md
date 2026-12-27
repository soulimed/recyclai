# Assistant Knowledge Sources — Phase 6B

| Phase | Source | Tool(s) |
|---|---|---|
| 1B | Materials, aliases, CRM/SRM/precious, regulatory sources | `search_materials`, `get_material_details` |
| 2 | Components, manufacturers, declarations, evidence | `search_components`, `get_component_details` |
| 3 | BOM analyses, lines, validation, snapshots | `get_bom_summary`, `compare_bom_analyses` |
| 4B | Visual BOMs, detections/OCR caveats | `get_visual_bom` |
| 5 | Mass/composition evidence, runs, coverage, provenance | `get_material_inventory`, `get_estimation_provenance`, `get_coverage_metrics`, `search_evidence` |
| 6A | Generated reports / snapshots / warnings | `get_report_details`, `list_analysis_context` |

Retrieval prefers structured service/API data over free text. Existing calculation logic is never reimplemented inside the assistant.
