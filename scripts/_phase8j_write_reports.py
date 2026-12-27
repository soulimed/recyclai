"""One-shot: regenerate Phase 8J markdown from phase8j-metrics.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase8j"
m = json.loads((OUT / "phase8j-metrics.json").read_text(encoding="utf-8"))
generated = m["generated_at"]
source_audit = m["source_audit"]
pp = m["preprocessing_comparison"]
small = m["small_object"]
taxonomy = m["taxonomy"]
eval_corr = m["evaluation_correction"]
blueprint = m["blueprint"]
figures = m.get("figures") or []
hashes = m["artifact_hashes"]


def write_md(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


fam_sections: list[str] = []
for fam, info in source_audit["families"].items():
    fam_sections += [
        f"### `{fam}`",
        "",
        f"- Likely upstream: {info['likely_upstream']}",
        f"- Images: {info['images']}; boards: {info['boards']}; boxes: {info['boxes']}",
        (
            f"- Objects/image median: {info['objects_per_image']['median']:.1f} "
            f"(mean {info['objects_per_image']['mean']:.1f}, max {info['objects_per_image']['max']})"
        ),
        f"- Class counts: `{json.dumps(info['class_counts'])}`",
        f"- Splits: `{json.dumps(info['splits'])}`",
        f"- Flagged images (heuristic): {info['n_flagged_images']}",
        (
            f"- **Recommendation:** `{info['classification']['recommendation']}` "
            f"(confidence {info['classification']['confidence']})"
        ),
        f"- Rationale: {info['classification']['rationale']}",
        f"- Supports full-board detection: {info['classification']['supports_full_board_detection']}",
        "",
    ]

write_md(
    OUT / "DATASET-SOURCE-QUALITY.md",
    [
        "# Phase 8J — Dataset source-quality audit",
        "",
        f"**Generated:** {generated}",
        "**Note:** Classifications are recommendations only. Original dataset untouched.",
        "",
        source_audit["note"],
        "",
        (
            f"Totals: {source_audit['totals']['images']} images, "
            f"{source_audit['totals']['boxes']} boxes, {source_audit['totals']['boards']} boards."
        ),
        "",
        "## Per-source family",
        "",
        *fam_sections,
        "## Visual samples",
        "",
        *[f"- `{p}`" for p in figures],
        "",
        "## Which sources can support full-board detection?",
        "",
        "- **Best candidate now:** `pcba` (APPROVED_FOR_TRAINING with small-object caveats).",
        "- **Not until relabel:** `pcb_vision`, `oriented_class_crop`.",
        "- **Not until license (+ quality):** `fics_tiled`, `fics_named_board`, `kuo_s_series`.",
        "",
    ],
)

write_md(
    OUT / "PREPROCESSING-CONSISTENCY.md",
    [
        "# Phase 8J — Preprocessing consistency",
        "",
        f"**Generated:** {generated}",
        "",
        "## Current paths",
        "",
        "| Stage | Pipeline |",
        "|---|---|",
        "| Training (8C/8D) | Ultralytics loads file → internal letterbox @ imgsz; **no** MedianFilter/contrast/sharpen |",
        "| Val/test eval scripts | Raw dataset images → YOLO letterbox |",
        "| Production (`VisionService`) | `preprocess_image`: EXIF→RGB→max_side 2048→MedianFilter→contrast 1.15→sharpen 1.05 → YOLO letterbox |",
        "",
        "## Val-only comparison (precision_v1)",
        "",
        (
            f"- Images (raw): {pp.get('n_images_raw')}; processed: {pp.get('n_images_processed')}; "
            f"skipped tiny: {pp.get('skipped_tiny_lt32px')}"
        ),
        (
            f"- Raw F1 / P / R / usable%: {pp['raw'].get('f1')} / {pp['raw'].get('precision')} / "
            f"{pp['raw'].get('recall')} / {pp['raw'].get('usable_pct')}"
        ),
        (
            f"- Processed F1 / P / R / usable%: {pp['production_processed'].get('f1')} / "
            f"{pp['production_processed'].get('precision')} / {pp['production_processed'].get('recall')} / "
            f"{pp['production_processed'].get('usable_pct')}"
        ),
        f"- **Selected for shared spec:** `{pp['selected_for_shared_spec']}`",
        f"- Production default changed: **{pp['production_default_changed']}**",
        "",
        "## Shared specification",
        "",
        "Written to `data/vision/preprocessing_spec_v1.json` (proposed). "
        "Adopt in production only after approval — prefer raw RGB+EXIF for detection.",
        "",
    ],
)

write_md(
    OUT / "SMALL-OBJECT-STRATEGY.md",
    [
        "# Phase 8J — Small-object strategy",
        "",
        f"**Generated:** {generated}",
        "",
        "## Object size after letterbox (validation)",
        "",
        "```json",
        json.dumps(small["object_size_after_letterbox_val"], indent=2),
        "```",
        "",
        "## Tile cost model",
        "",
        "```json",
        json.dumps(small["tile_cost_model"], indent=2),
        "```",
        "",
        "## Exploratory runtime probe (subset — not for promotion)",
        "",
        "```json",
        json.dumps(small["exploratory_runtime_probe"], indent=2, default=str),
        "```",
        "",
        "## Recommendation",
        "",
        "```json",
        json.dumps(small["recommendation"], indent=2),
        "```",
        "",
    ],
)

write_md(
    OUT / "CLASS-TAXONOMY-REVIEW.md",
    [
        "# Phase 8J — Class taxonomy review",
        "",
        f"**Generated:** {generated}",
        "",
        f"Current counts: `{json.dumps(taxonomy['counts'])}`",
        "",
        f"`other` collapsed from: {', '.join(taxonomy['other_collapsed_from'])}",
        "",
        "## Findings",
        "",
        *[f"- **{f['issue']}** ({f['severity']}): {f['detail']}" for f in taxonomy["findings"]],
        "",
        "## Proposed taxonomy (labels NOT modified)",
        "",
        "```json",
        json.dumps(taxonomy["proposed_taxonomy"], indent=2),
        "```",
        "",
        taxonomy["do_not"],
        "",
    ],
)

write_md(
    OUT / "EVALUATION-CORRECTION.md",
    [
        "# Phase 8J — Evaluation correction",
        "",
        f"**Generated:** {generated}",
        "",
        f"**Bug:** {eval_corr['bug']}",
        "",
        f"**Fix:** {eval_corr['fix']}",
        "",
        "## Definitions",
        "",
        "```json",
        json.dumps(eval_corr.get("definitions"), indent=2),
        "```",
        "",
        "## Validation (corrected)",
        "",
        f"- image_id_enforced: {eval_corr['validation_corrected']['image_id_enforced']}",
        (
            f"- P/R/F1: {eval_corr['validation_corrected'].get('precision')} / "
            f"{eval_corr['validation_corrected'].get('recall')} / "
            f"{eval_corr['validation_corrected'].get('f1')}"
        ),
        f"- usable%: {eval_corr['validation_corrected'].get('usable_pct')}",
        (
            f"- TP/FP/FN: {eval_corr['validation_corrected']['metrics'].get('tp')} / "
            f"{eval_corr['validation_corrected']['metrics'].get('fp')} / "
            f"{eval_corr['validation_corrected']['metrics'].get('fn')}"
        ),
        "",
        "## Legacy comparison (IDs stripped)",
        "",
        (
            f"- P/R: {eval_corr['validation_legacy_no_image_id']['metrics'].get('precision')} / "
            f"{eval_corr['validation_legacy_no_image_id']['metrics'].get('recall')}"
        ),
        "",
        "## Historical Phase 8H test (as published)",
        "",
        "```json",
        json.dumps(eval_corr["historical_8h_test_as_published"], indent=2),
        "```",
        "",
        "## Retrospective test (if cache available)",
        "",
        "```json",
        json.dumps(eval_corr.get("retrospective_test"), indent=2, default=str),
        "```",
        "",
        "Test metrics were **not** used to select thresholds or models.",
        "",
    ],
)

write_md(
    OUT / "PROPOSED-TRAINING-BLUEPRINT.md",
    [
        "# Phase 8J — Proposed training blueprint (not executed)",
        "",
        f"**Generated:** {generated}",
        "",
        "```json",
        json.dumps(blueprint, indent=2),
        "```",
        "",
        "**Do not download weights or start training until explicit approval.**",
        "",
    ],
)

write_md(
    OUT / "TRAINING-READINESS-REPORT.md",
    [
        "# Phase 8J — Training readiness report",
        "",
        f"**Generated:** {generated}",
        "",
        "## Verdict",
        "",
        "**Not ready to train yet.** Foundations improved (evaluator fixed, preprocess spec proposed, "
        "source allow-list drafted, taxonomy proposal, small-object plan). Blocking items remain: "
        "license clearances, annotation review for incomplete sources, approved pretrained weights.",
        "",
        f"Checkpoints/dataset unchanged: **{hashes.get('unchanged')}**",
        "",
        "## Recommended training foundation (pending approval)",
        "",
        "1. Train only on **APPROVED_FOR_TRAINING** families (currently `pcba`) plus any sources cleared after review.",
        "2. Use shared preprocess `detection_preprocess_v1` (raw RGB+EXIF) for train/eval/serve.",
        "3. Prefer authorized pretrained backbone — not 8C scratch weights.",
        "4. Target small objects via imgsz≥640 + mosaic/multi-scale; tiled infer later.",
        "5. Adopt hierarchical taxonomy proposal or keep 8-class with `other` out of primary KPI.",
        "6. Evaluate with image_id-aware metrics + per-image NMS only.",
        "7. Require an external never-seen board set before any generalization claim.",
        "",
        "## Completion checklist",
        "",
        "- [x] Per-source quality assessed",
        "- [x] Incomplete annotations identified (heuristics + visuals)",
        "- [x] Preprocessing differences documented + val comparison",
        "- [x] Evaluation methodology corrected",
        "- [x] Small-object strategy proposed",
        "- [x] Training blueprint available",
        "- [x] Checkpoints/original data unchanged",
        "",
        "**Awaiting explicit approval before Phase 9 / any training.**",
        "",
    ],
)

print("ok", pp["selected_for_shared_spec"], eval_corr["validation_corrected"].get("usable_pct"))
