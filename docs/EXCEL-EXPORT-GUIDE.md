# Excel Export Guide — Phase 6A

Library: **openpyxl** (already used for BOM import).

## Worksheets

1. **Executive Summary** — title, schema, source IDs, indicators, warnings  
2. **BOM Components** — rows, part numbers, quantities (unit = count), ID/validation status  
3. **Visual Detections** — detections + Visual BOM lines (detection-count note)  
4. **Material Inventory** — verified / declared / estimated grams in separate columns + unit `g`  
5. **CRM-SRM-Precious** — classified subset  
6. **Evidence and Sources** — BOM sources + material provenance snippets  
7. **Coverage and Limitations** — Phase 5 coverage metrics + warnings  
8. **Methodology** — `recyclai-report-v1` methodology block  

## Formatting

- Teal header row, white bold text  
- Frozen header (`freeze_panes = A2`)  
- AutoFilter enabled  
- Column autosize (capped)  
- Highlight: estimated (amber), verified (green), unknown/invalid (red)  

## Notes

- Unavailable sections get a single “not available — not fabricated” row.  
- No formulas invent material mass; displayed values come from stored analysis results.  
- Original DB rows are never overwritten by export.
