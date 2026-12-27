# Component Matching Methodology — Phase 4B

## Inputs

- OCR `raw_text` (immutable machine output)  
- Optional `corrected_ocr_text` on the detection (human)  
- Normalized candidate string via `normalize_marking_text` / `normalize_part_number`  
- Existing Phase 2 `ElectronicComponent` registry + identify/search  

## Stages

1. **Normalize** OCR without altering stored raw text  
2. **Exact** `normalized_part_number` equality → score `1.0`, method `exact_part_number`  
3. **Phase 2 identify** (no auto-register) → method `phase2_identify`  
4. **Search** markings / partial PN / aliases → `markings_or_alias` / `partial_part_number`  
5. **Manufacturer prefix heuristic** (TI/ST/ADI aliases only) → `manufacturer_prefix` (always uncertain)  

Multiple candidates → `AMBIGUOUS` or `IDENTIFICATION_CANDIDATE`.  
No candidates with OCR → `UNIDENTIFIED`.  
No OCR → `DETECTED`.

## Auto vs human

| Event | `match_source` | Status |
|---|---|---|
| Unique exact PN + OCR conf ≥ 0.75 | `automatic` | `IDENTIFIED` |
| Unique exact PN + weak OCR | — | `REQUIRES_REVIEW` |
| Human confirm | `human_reviewed` | `IDENTIFIED` |
| Human reject | `human_reviewed` | `UNIDENTIFIED` |

## Evidence payload

Every candidate stores OCR raw/normalized/confidence, method, and uncertainty reason. Detection confidence is recorded separately and **not** multiplied into the match score as a fused “truth” metric.

## Limitations

- No scientific claim without labelled OCR/detection sets  
- Prefix manufacturer inference is heuristic only  
- Partial matches require review  
- Demo vision (no weights) yields empty detections → empty Visual BOM lines  
