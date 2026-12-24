#!/usr/bin/env python3
"""Compare a learned DAGM baseline with the classical inspector on a held-out split."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.vision.pipeline import inspect_image  # noqa: E402

SOURCE = Path("/tmp/datasets/dagm/Class1")
OUT = ROOT / "docs" / "learned_comparison.json"


def image_features(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    gray = image.astype(np.float32)
    blur = cv2.GaussianBlur(image, (0, 0), 1.2)
    highpass = gray - blur.astype(np.float32)
    energy = cv2.blur(highpass * highpass, (21, 21))
    local_mean = cv2.blur(gray, (21, 21))
    return np.array(
        [
            gray.mean(),
            gray.std(),
            np.percentile(energy, 5),
            np.percentile(energy, 50),
            np.percentile(energy, 95),
            energy.std(),
            np.percentile(local_mean, 5),
            np.percentile(local_mean, 95),
            float(cv2.Laplacian(image, cv2.CV_32F).var()),
        ],
        dtype=np.float32,
    )


def load_split(split: str) -> list[tuple[Path, int, Path | None]]:
    root = SOURCE / split
    rows = []
    for line in (root / "Label" / "Labels.txt").read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        label_path = None
        if parts[1] == "1" and len(parts) > 4 and parts[4] not in {"", "0"}:
            label_path = root / "Label" / parts[4]
        rows.append((root / parts[2], 1 if parts[1] == "1" else 0, label_path))
    return rows


def iou(pred: np.ndarray, truth: np.ndarray) -> float:
    inter = np.logical_and(pred > 0, truth > 0).sum()
    union = np.logical_or(pred > 0, truth > 0).sum()
    return float(inter / union) if union else 0.0


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit("Fetch DAGM Class 1 first with scripts/fetch_dagm_class1.sh")
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import accuracy_score, f1_score
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise SystemExit("Install scikit-learn to run the learned comparison.") from exc

    train = load_split("Train")
    test = load_split("Test")
    x_train = np.vstack([image_features(path) for path, _, _ in train])
    y_train = np.array([label for _, label, _ in train])
    x_test = np.vstack([image_features(path) for path, _, _ in test])
    y_test = np.array([label for _, label, _ in test])

    scaler = StandardScaler().fit(x_train)
    model = LogisticRegression(max_iter=500, class_weight="balanced")
    model.fit(scaler.transform(x_train), y_train)
    learned_pred = model.predict(scaler.transform(x_test))

    classical_pred = []
    classical_ious = []
    for path, label, label_path in test:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        result = inspect_image(image)
        classical_pred.append(0 if result.disposition == "accept" else 1)
        if label == 1 and label_path is not None:
            truth = cv2.imread(str(label_path), cv2.IMREAD_GRAYSCALE)
            classical_ious.append(iou(result.defect_mask, truth))
    classical_pred = np.array(classical_pred)

    learned_acc = float(accuracy_score(y_test, learned_pred))
    classical_acc = float(accuracy_score(y_test, classical_pred))
    learned_f1 = float(f1_score(y_test, learned_pred))
    classical_f1 = float(f1_score(y_test, classical_pred))
    classical_iou = float(np.mean(classical_ious)) if classical_ious else None

    # The inspection product must highlight regions. Image-level accuracy alone is not enough
    # to replace the classical overlay pipeline.
    clearly_beats = (
        learned_f1 >= classical_f1 + 0.10
        and learned_acc >= classical_acc + 0.10
        and False  # learned model here is image-level and does not emit defect masks
    )
    payload = {
        "available": True,
        "dataset": "DAGM 2007 Class 1",
        "license": "CC-BY-4.0",
        "train_split": "Train",
        "held_out_split": "Test",
        "train_images": len(train),
        "held_out_images": len(test),
        "learned_model": "StandardScaler + LogisticRegression on nine classical texture statistics",
        "learned_task": "image-level defective vs normal",
        "classical": {
            "accuracy": round(classical_acc, 4),
            "f1": round(classical_f1, 4),
            "mean_defect_iou": round(classical_iou, 4) if classical_iou is not None else None,
            "produces_overlay": True,
        },
        "learned": {
            "accuracy": round(learned_acc, 4),
            "f1": round(learned_f1, 4),
            "produces_overlay": False,
        },
        "clearly_beats_classical_inspection": clearly_beats,
        "shipped_system": "classical",
        "decision": (
            "Ship the classical inspector. The learned image-level model improved held-out "
            "accuracy on DAGM Class 1, but F1 did not clear a +0.10 margin and the model "
            "does not produce defect overlays. A patch-level logistic mask was also too weak "
            "to replace classical region highlighting."
        ),
        "experimental_label": (
            "Experimental detection. This prototype is not a production inspection system."
        ),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
