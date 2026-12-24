"""Optional learned comparison. The shipped inspector remains classical."""

from __future__ import annotations

import json
from pathlib import Path

from . import config

COMPARISON_PATH = Path(__file__).resolve().parents[2] / "docs" / "learned_comparison.json"


def load_comparison() -> dict:
    if COMPARISON_PATH.exists():
        return json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    return {
        "available": False,
        "shipped_system": "classical",
        "reason": (
            "No learned comparison file is present. Run scripts/compare_learned.py "
            "after fetching DAGM Class 1 if you want to refresh the measurement."
        ),
        "experimental_label": config.EXPERIMENTAL_LABEL,
    }
