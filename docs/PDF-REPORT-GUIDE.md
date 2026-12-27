# PDF Report Guide — Phase 6A

Library: **reportlab** (Platypus).

## Structure

1. Title page — RECYCLAI branding, report title, schema, source IDs, disclaimer  
2. Executive summary — indicators + warnings  
3. BOM overview — summary line + component table (truncated at 200 rows; full list in XLSX)  
4. Visual PCB analysis — detection counts + table  
5. Material inventory — coverage text + status-coloured table  
6. CRM / SRM / precious breakdown  
7. Unknown / partially known materials (when present)  
8. Coverage, evidence & methodology  

## Integrity

- Estimated rows highlighted; never labelled as verified.  
- Missing sections print “not available — not fabricated”.  
- Long tables paginate via Platypus `repeatRows`.  
- No charts unless backed by stored results (none invented in 6A).

## Disclaimer (every PDF)

Estimated values are never presented as verified facts. Missing material quantities are UNKNOWN and must not be read as zero.
