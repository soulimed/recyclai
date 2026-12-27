# Visual BOM Guide — Phase 4B

## What it is

A board-level inventory built from image detections (not a purchased BOM file).

Each line ties to a detection ID, OCR text, identification status, optional component reference, and evidence.

## Quantity rule

**Quantity = number of distinct detections** sharing a group (usually the same confirmed component).

It is **not** an inferred reel/stock quantity and **not** mass.

## Generate

1. Run `/vision` analysis  
2. Associate components (OCR → Phase 2 candidates)  
3. Review / confirm  
4. **Generate Visual BOM**  
5. Open `/vision/bom/{id}`  

## Transfer to Phase 3

Transfers **confirmed** (`IDENTIFIED`) lines into a new `BOMAnalysis`.

- Duplicate transfer of the same Visual BOM is rejected  
- One Phase 3 BOM line per component (detection IDs listed for traceability)  
- Material aggregation uses existing Phase 2 declarations only — **no image-derived masses**

## Unidentified rows

Remain visible in the Visual BOM with status and OCR evidence.
