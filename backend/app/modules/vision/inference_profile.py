"""Phase 8F — configurable inference profiles (no retraining).

Profiles post-filter YOLO outputs: global/class confidence, NMS IoU,
duplicate suppression, and an uncertain review band. Detection class is
never treated as confirmed component identity.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app.modules.vision.evaluation.metrics import iou_box
from app.modules.vision.schemas import PCB_CLASSES

PROFILES_DIR_NAME = "inference_profiles"
DEFAULT_PROFILE_NAME = "precision_v1"
BASELINE_PROFILE_NAME = "baseline_v1"


@dataclass
class InferenceProfile:
    """Operating-point configuration selected on validation (never on test)."""

    name: str = BASELINE_PROFILE_NAME
    description: str = "Default global confidence / NMS"
    # Model predict floor (keep low so review-band candidates exist)
    model_conf_floor: float = 0.01
    # Inference image size (Phase 8H: 640 selected on val for coverage)
    imgsz: int = 416
    # Global accept threshold (overridden per-class when set)
    global_confidence: float = 0.25
    class_confidence: dict[str, float] = field(default_factory=dict)
    nms_iou: float = 0.45
    # Suppress near-duplicate boxes of the same class after NMS
    duplicate_iou: float = 0.85
    # Uncertain band: model_conf_floor <= conf < class_threshold → review
    preserve_uncertain_for_review: bool = True
    review_conf_floor: float = 0.15
    # Optional min normalized box area (filters speckles); 0 = disabled
    min_box_area_norm: float = 0.0
    # Selection metadata (filled by Phase 8F sweep)
    selected_on: str = "validation"
    selection_criterion: str = ""
    provenance: dict[str, Any] = field(default_factory=dict)

    def threshold_for(self, class_name: str) -> float:
        return float(self.class_confidence.get(class_name, self.global_confidence))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InferenceProfile:
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        payload = {k: v for k, v in data.items() if k in known}
        if "class_confidence" in payload and payload["class_confidence"] is None:
            payload["class_confidence"] = {}
        return cls(**payload)


def baseline_profile() -> InferenceProfile:
    return InferenceProfile(
        name=BASELINE_PROFILE_NAME,
        description="Phase 8D-era defaults (conf=0.25, iou=0.45)",
        model_conf_floor=0.01,
        global_confidence=0.25,
        class_confidence={},
        nms_iou=0.45,
        duplicate_iou=0.85,
        preserve_uncertain_for_review=True,
        review_conf_floor=0.15,
        selection_criterion="legacy_default",
    )


def profiles_dir(vision_dataset_dir: Path | str) -> Path:
    return Path(vision_dataset_dir) / PROFILES_DIR_NAME


def resolve_profile_path(vision_dataset_dir: Path | str, name: str) -> Path:
    return profiles_dir(vision_dataset_dir) / f"{name}.json"


def load_profile(vision_dataset_dir: Path | str, name: str | None) -> InferenceProfile:
    """Load named profile JSON, else baseline defaults."""
    if not name or name.strip() in {"", "baseline", BASELINE_PROFILE_NAME}:
        path = resolve_profile_path(vision_dataset_dir, BASELINE_PROFILE_NAME)
        if path.is_file():
            return InferenceProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))
        return baseline_profile()
    path = resolve_profile_path(vision_dataset_dir, name.strip())
    if not path.is_file():
        # Fall back to repo-root data/vision when cwd is backend/
        repo = Path(__file__).resolve().parents[4] / "data" / "vision"
        alt = resolve_profile_path(repo, name.strip())
        if alt.is_file():
            path = alt
        else:
            return baseline_profile()
    return InferenceProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))


def save_profile(vision_dataset_dir: Path | str, profile: InferenceProfile) -> Path:
    out = resolve_profile_path(vision_dataset_dir, profile.name)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")
    return out


def _nms_class_aware(preds: list[dict[str, Any]], iou_thr: float) -> list[dict[str, Any]]:
    """Greedy class-aware NMS on normalized xyxy boxes."""
    kept: list[dict[str, Any]] = []
    for pred in sorted(preds, key=lambda p: float(p.get("confidence") or 0), reverse=True):
        suppress = False
        for other in kept:
            if pred.get("class") != other.get("class"):
                continue
            if iou_box(pred["box"], other["box"]) >= iou_thr:
                suppress = True
                break
        if not suppress:
            kept.append(pred)
    return kept


def _suppress_duplicates(preds: list[dict[str, Any]], iou_thr: float) -> list[dict[str, Any]]:
    """Stronger same-class near-duplicate collapse (after primary NMS)."""
    return _nms_class_aware(preds, iou_thr)


def apply_profile(
    predictions: list[dict[str, Any]],
    profile: InferenceProfile,
) -> dict[str, list[dict[str, Any]]]:
    """Split raw predictions into accepted + uncertain review lists.

    Each pred dict: class, box [x1,y1,x2,y2] normalized or absolute (consistent),
    confidence. Adds display_tier: accepted | review.

    Warning: NMS runs across the whole list. For multi-image batches, prefer
    ``apply_profile_per_image`` so normalized boxes from different images cannot
    suppress each other (Phase 8J).
    """
    # Area filter
    filtered: list[dict[str, Any]] = []
    for p in predictions:
        box = p.get("box") or [0, 0, 0, 0]
        area = max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])
        if profile.min_box_area_norm > 0 and area < profile.min_box_area_norm:
            continue
        filtered.append(p)

    # NMS then duplicate suppression
    nmsed = _nms_class_aware(filtered, profile.nms_iou)
    nmsed = _suppress_duplicates(nmsed, profile.duplicate_iou)

    accepted: list[dict[str, Any]] = []
    review: list[dict[str, Any]] = []
    for p in nmsed:
        cls = str(p.get("class") or "other")
        conf = float(p.get("confidence") or 0.0)
        thr = profile.threshold_for(cls)
        row = {**p, "class": cls, "confidence": conf, "threshold_applied": thr}
        if conf >= thr:
            row["display_tier"] = "accepted"
            accepted.append(row)
        elif profile.preserve_uncertain_for_review and conf >= profile.review_conf_floor:
            row["display_tier"] = "review"
            review.append(row)
    accepted.sort(key=lambda x: x["confidence"], reverse=True)
    review.sort(key=lambda x: x["confidence"], reverse=True)
    return {"accepted": accepted, "review": review}


def apply_profile_per_image(
    predictions: list[dict[str, Any]],
    profile: InferenceProfile,
    *,
    image_key: str = "image_id",
) -> dict[str, list[dict[str, Any]]]:
    """Apply profile NMS/thresholds separately per image_id (Phase 8J)."""
    by_img: dict[str, list[dict[str, Any]]] = {}
    orphan: list[dict[str, Any]] = []
    for p in predictions:
        iid = p.get(image_key)
        if iid is None or str(iid).strip() == "":
            orphan.append(p)
            continue
        by_img.setdefault(str(iid), []).append(p)
    accepted: list[dict[str, Any]] = []
    review: list[dict[str, Any]] = []
    for plist in by_img.values():
        split = apply_profile(plist, profile)
        accepted.extend(split["accepted"])
        review.extend(split["review"])
    if orphan:
        split = apply_profile(orphan, profile)
        accepted.extend(split["accepted"])
        review.extend(split["review"])
    accepted.sort(key=lambda x: x["confidence"], reverse=True)
    review.sort(key=lambda x: x["confidence"], reverse=True)
    return {"accepted": accepted, "review": review}


def ensure_default_profile_files(vision_dataset_dir: Path | str) -> None:
    """Write baseline JSON if missing (does not overwrite precision_v1)."""
    root = Path(vision_dataset_dir)
    # Also try repo vision root
    candidates = [root]
    repo = Path(__file__).resolve().parents[4] / "data" / "vision"
    if repo not in candidates:
        candidates.append(repo)
    for base in candidates:
        if not base.exists() and base != repo:
            continue
        path = resolve_profile_path(base if base.exists() else repo, BASELINE_PROFILE_NAME)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file():
            save_profile(path.parent.parent, baseline_profile())
        break
