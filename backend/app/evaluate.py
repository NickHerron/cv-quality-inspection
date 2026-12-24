"""Evaluate the classical inspector on documented sample packs."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from . import config, samples
from .vision.pipeline import inspect_image


def _iou(pred: np.ndarray, truth: np.ndarray) -> float:
    pred_b = pred > 0
    truth_b = truth > 0
    union = np.logical_or(pred_b, truth_b).sum()
    if union == 0:
        return 1.0
    return float(np.logical_and(pred_b, truth_b).sum() / union)


def evaluate_pack() -> dict:
    rows = []
    for sample in samples.list_samples():
        if sample["split"] not in {"holdout", "demo"}:
            continue
        _, path = samples.resolve_sample(sample["id"])
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        reference = None
        if sample["family"] == "synthetic-coupon":
            _, ref_path = samples.resolve_sample("coupon-good-ref")
            reference = cv2.imread(str(ref_path), cv2.IMREAD_COLOR)
        result = inspect_image(image, reference_bgr=reference)
        predicted_defective = result.disposition != "accept"
        expected_defective = sample.get("expected_disposition") not in {None, "accept"}
        mask_path = samples.sample_mask_path(sample["id"])
        iou = None
        if mask_path is not None:
            truth = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
            if truth is not None:
                if truth.shape != result.defect_mask.shape:
                    truth = cv2.resize(truth, (result.width, result.height), interpolation=cv2.INTER_NEAREST)
                iou = round(_iou(result.defect_mask, truth), 4)
        failure = predicted_defective != expected_defective
        if expected_defective and iou is not None and iou < 0.15:
            failure = True
        rows.append(
            {
                "id": sample["id"],
                "title": sample["title"],
                "family": sample["family"],
                "split": sample["split"],
                "expected_disposition": sample.get("expected_disposition"),
                "predicted_disposition": result.disposition,
                "defect_percent": result.defect_percent,
                "categories": result.categories,
                "finding_count": len(result.regions),
                "iou": iou,
                "failure": failure,
                "image_url": sample["image_url"],
                "width": result.width,
                "height": result.height,
            }
        )

    holdout = [row for row in rows if row["split"] == "holdout"]
    dagm = [row for row in holdout if row["family"] == "dagm-class1"]
    coupons = [row for row in rows if row["family"] == "synthetic-coupon"]

    def _rates(items: list[dict]) -> dict:
        if not items:
            return {"count": 0}
        tp = sum(1 for row in items if row["expected_disposition"] != "accept" and row["predicted_disposition"] != "accept")
        tn = sum(1 for row in items if row["expected_disposition"] == "accept" and row["predicted_disposition"] == "accept")
        fp = sum(1 for row in items if row["expected_disposition"] == "accept" and row["predicted_disposition"] != "accept")
        fn = sum(1 for row in items if row["expected_disposition"] != "accept" and row["predicted_disposition"] == "accept")
        ious = [row["iou"] for row in items if row["iou"] is not None and row["expected_disposition"] != "accept"]
        return {
            "count": len(items),
            "tp": tp,
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "accuracy": round((tp + tn) / len(items), 4),
            "mean_defect_iou": round(float(np.mean(ious)), 4) if ious else None,
            "failures": sum(1 for row in items if row["failure"]),
        }

    summary = {
        "experimental": True,
        "experimental_label": config.EXPERIMENTAL_LABEL,
        "coupon": _rates(coupons),
        "dagm_holdout": _rates(dagm),
        "holdout": _rates(holdout),
        "rows": rows,
        "notes": [
            "Coupon images are original synthetic samples with known masks and are compared with the accepted coupon reference.",
            "A missing hole is invisible to residual checks unless a reference image is supplied.",
            "DAGM Class 1 defects are subtle texture changes. Classical residuals often fire on normal texture or miss the labeled ellipse.",
            "Failure rows stay visible. They are part of the evaluation, not filtered out.",
        ],
    }
    out = config.DATA_DIR / "evaluation.json"
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
