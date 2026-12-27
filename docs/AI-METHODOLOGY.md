# AI methodology — RECYCLAI

## Principles

1. **Evidence first** — every material claim cites a source or is marked estimated/unknown.
2. **No invention** — no fabricated datasheets, percentages, or manufacturer declarations.
3. **Separate demo from validated** — untrained vision models must be labeled demonstration mode.
4. **Declared ≠ estimated** — composition engine keeps them distinct.
5. **CRM ≠ precious metals** — classifications come from versioned regulatory data (e.g. EU CRM Act / Regulation (EU) 2024/1252 lists), not hard-coded assumptions.

## Phase 0

No YOLO, PaddleOCR, RAG, or LLM tool-calling is active. Module stubs only.

## Planned stack (later phases)

- Ultralytics YOLO (custom PCB classes; train/eval/infer separated)
- OpenCV preprocessing
- PaddleOCR markings
- Configurable LLM + tool-calling agent
- Embeddings + pgvector RAG over ingested documents

## Evaluation

Benchmarks will measure detection P/R, OCR accuracy, identification accuracy, material extraction accuracy, CRM/SRM correctness, and mass error vs ground truth — using synthetic fixtures until licensed datasets are approved.
