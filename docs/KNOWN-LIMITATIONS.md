# Known Limitations — Phase 8C / 8D

## Scientific / data

- Kaggle consolidated PCB corpus **imported** (897 images); quality gates **passed**.
- Aggregator license Apache 2.0 on Kaggle card — **upstream licenses not fully cleared** (FICS-PCB, Kuo, …).
- 22→8 class remap collapses LED/battery/switch/etc. into `other`.
- Board ids are filename-inferred; publisher train/val/test were repaired for anti-leakage.
- Phase 8C baseline YOLO trained from scratch (3 epochs, 25% data, imgsz 256, CPU) — held-out mAP≈0.0005; smoke test only.
- Phase 8D warm-start (30 epochs, full data, imgsz 416, CPU) improved held-out mAP50 to ≈**0.066** — measurable vs 8C, **still not** a production accuracy claim. Minority classes (inductor/diode/connector) remain weak.
- Phase 8F inference profile (`precision_v1`, conf=0.40) raises held-out precision ≈**0.51→0.66** with a recall trade-off; uncertain boxes kept as `REQUIRES_REVIEW`. Not a generalization claim.
- No hub pretrained `yolov8n.pt` downloaded (policy); GPU + longer schedule still needed for stronger detection.
- DeepPCB is defect-oriented — not a component-detection substitute.
- Datasheet extraction remains candidate/`extracted_unverified` until human review.
- Mass never inferred from package dimensions; estimates never auto-verified.
- CRM/SRM still from regulatory KB only.
- Visual detection class ≠ component identity; material composition is never inferred from an image alone.

## Platform

- Compose/Postgres/Playwright validated in Phase 8A on this workstation.
- TLS / reverse-proxy hardening remains operator-owned.
- SQLite local development preserved.
- Training/inference are CPU-only on this workstation (Intel UHD; no CUDA).

## Security

- AUTH-001 resolved. Datasheet extract requires ADMIN/ANALYST/REVIEWER (VIEWER denied).
- Tokens in `localStorage` — XSS risk.
- Never commit `.env` secrets.

## Evaluation

- Training refused while `RECYCLAI_REQUIRE_DATASET_GATES=1` and gates fail.
- Do not claim general PCB detection accuracy from small/biased data.
- Phase 8C baseline checkpoint retained for comparison even after 8D promotion.
