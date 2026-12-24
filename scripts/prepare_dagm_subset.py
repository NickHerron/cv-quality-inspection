#!/usr/bin/env python3
"""Copy a small documented DAGM 2007 Class 1 subset into samples/dagm-class1."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path("/tmp/datasets/dagm/Class1")
OUT = ROOT / "samples" / "dagm-class1"

# Held-out test images plus a few train normals. Filenames come from Labels.txt.
SUBSET = [
    {"split_dir": "Train", "file": "0576.PNG", "role": "reference", "split": "train"},
    {"split_dir": "Train", "file": "0577.PNG", "role": "acceptable", "split": "train"},
    {"split_dir": "Train", "file": "0595.PNG", "role": "defective", "split": "train"},
    {"split_dir": "Test", "file": "0001.PNG", "role": "acceptable", "split": "holdout"},
    {"split_dir": "Test", "file": "0003.PNG", "role": "acceptable", "split": "holdout"},
    {"split_dir": "Test", "file": "0004.PNG", "role": "acceptable", "split": "holdout"},
    {"split_dir": "Test", "file": "0005.PNG", "role": "acceptable", "split": "holdout"},
    {"split_dir": "Test", "file": "0002.PNG", "role": "defective", "split": "holdout"},
    {"split_dir": "Test", "file": "0010.PNG", "role": "defective", "split": "holdout"},
    {"split_dir": "Test", "file": "0021.PNG", "role": "defective", "split": "holdout"},
    {"split_dir": "Test", "file": "0027.PNG", "role": "defective", "split": "holdout"},
    {"split_dir": "Test", "file": "0082.PNG", "role": "defective", "split": "holdout"},
    {"split_dir": "Test", "file": "0188.PNG", "role": "defective", "split": "holdout"},
]


def label_map(split_dir: Path) -> dict[str, dict]:
    rows = {}
    for line in (split_dir / "Label" / "Labels.txt").read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        rows[parts[2]] = {
            "defective": parts[1] == "1",
            "label_file": parts[4] if len(parts) > 4 and parts[4] not in {"", "0"} else None,
        }
    return rows


def main(source: Path = DEFAULT_SOURCE) -> None:
    if not source.exists():
        raise SystemExit(
            f"DAGM Class1 not found at {source}. Download Class1.zip from "
            "https://zenodo.org/records/12750201 and extract it first."
        )
    image_dir = OUT / "images"
    mask_dir = OUT / "masks"
    image_dir.mkdir(parents=True, exist_ok=True)
    mask_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for item in SUBSET:
        split_dir = source / item["split_dir"]
        labels = label_map(split_dir)
        meta = labels[item["file"]]
        sample_id = f"dagm-c1-{item['split_dir'].lower()}-{Path(item['file']).stem}"
        dest_name = f"{sample_id}.png"
        shutil.copy2(split_dir / item["file"], image_dir / dest_name)
        mask_name = None
        if meta["label_file"]:
            mask_name = dest_name
            shutil.copy2(split_dir / "Label" / meta["label_file"], mask_dir / mask_name)
        records.append(
            {
                "id": sample_id,
                "filename": dest_name,
                "mask": mask_name,
                "title": f"DAGM Class 1 {item['split_dir']} {item['file']}",
                "role": "defective" if meta["defective"] else item["role"],
                "split": item["split"],
                "source_split": item["split_dir"],
                "source_file": item["file"],
                "expected_disposition": "reject" if meta["defective"] else "accept",
                "expected_categories": ["surface_anomaly"] if meta["defective"] else [],
                "width": 512,
                "height": 512,
                "family": "dagm-class1",
                "license": "CC-BY-4.0",
            }
        )
    manifest = {
        "name": "DAGM 2007 Class 1 subset",
        "dataset": "Weakly Supervised Learning for Industrial Optical Inspection (DAGM 2007)",
        "license": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_url": "https://zenodo.org/records/12750201",
        "citation": (
            "Wieler, Matthias; Hahn, Tobias; Hamprecht, Fred A. "
            "Weakly Supervised Learning for Industrial Optical Inspection. DAGM 2007."
        ),
        "subset_rule": (
            "Class 1 only. Three Train images for reference/tuning context and ten Test "
            "images held out for evaluation. The full 2.9 GB corpus is not committed."
        ),
        "samples": records,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(records)} DAGM samples to {OUT}")


if __name__ == "__main__":
    main()
