# Vision–Component Integration — Phase 4B

## Purpose

Connect Phase 4A detections/OCR to Phase 2 component intelligence, with human review, then build a Visual BOM and optionally transfer confirmed rows into Phase 3.

## Flow

```text
PCBImageAnalysis → ComponentDetection + OCRResult
        → VisionMatchingService (Phase 2 search/identify)
        → VisionComponentMatch candidates
        → VisionReview (human confirm/reject/OCR correct)
        → VisualBOM / VisualBOMLine
        → (optional) BOMAnalysis / BOMLine  [Phase 3]
```

## Statuses

`DETECTED` · `OCR_AVAILABLE` · `IDENTIFICATION_CANDIDATE` · `IDENTIFIED` · `AMBIGUOUS` · `UNIDENTIFIED` · `REQUIRES_REVIEW`

Automatic `IDENTIFIED` only for a **unique exact part-number** match with strong OCR confidence; still labelled `match_source=automatic`. Human confirm uses `match_source=human_reviewed`.

## Confidence dimensions (never fused)

1. Detection confidence  
2. OCR confidence  
3. Identification match score / confidence  

## Non-claims

- Detected IC ≠ specific IC without evidence  
- Detected resistor ≠ known ohmic value  
- OCR text ≠ confirmed MPN without matching  
- Identified component ≠ material composition (Phase 2/3 declarations only)  
