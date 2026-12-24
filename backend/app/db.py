"""SQLite persistence for uploads and inspection history."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads (
    id TEXT PRIMARY KEY,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    content_type TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inspections (
    id TEXT PRIMARY KEY,
    source_kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    reference_kind TEXT,
    reference_id TEXT,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    inspected_area_px INTEGER NOT NULL,
    defect_area_px INTEGER NOT NULL,
    defect_percent REAL NOT NULL,
    disposition TEXT NOT NULL,
    finding_count INTEGER NOT NULL,
    findings_json TEXT NOT NULL,
    params_json TEXT NOT NULL,
    overlay_name TEXT NOT NULL,
    experimental INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ensure_data_dirs() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    config.OVERLAY_DIR.mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    ensure_data_dirs()
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def session() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with session() as conn:
        conn.executescript(SCHEMA)


def insert_upload(record: dict[str, Any]) -> None:
    with session() as conn:
        conn.execute(
            """
            INSERT INTO uploads (
                id, original_name, stored_name, content_type, byte_size,
                width, height, sha256, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["original_name"],
                record["stored_name"],
                record["content_type"],
                record["byte_size"],
                record["width"],
                record["height"],
                record["sha256"],
                record["created_at"],
            ),
        )


def get_upload(upload_id: str) -> dict[str, Any] | None:
    with session() as conn:
        row = conn.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
    return dict(row) if row else None


def insert_inspection(record: dict[str, Any]) -> None:
    with session() as conn:
        conn.execute(
            """
            INSERT INTO inspections (
                id, source_kind, source_id, source_name, reference_kind, reference_id,
                width, height, inspected_area_px, defect_area_px, defect_percent,
                disposition, finding_count, findings_json, params_json, overlay_name,
                experimental, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["source_kind"],
                record["source_id"],
                record["source_name"],
                record.get("reference_kind"),
                record.get("reference_id"),
                record["width"],
                record["height"],
                record["inspected_area_px"],
                record["defect_area_px"],
                record["defect_percent"],
                record["disposition"],
                record["finding_count"],
                json.dumps(record["findings"]),
                json.dumps(record["params"]),
                record["overlay_name"],
                1,
                record["created_at"],
            ),
        )


def _inspection_from_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["findings"] = json.loads(data.pop("findings_json"))
    data["params"] = json.loads(data.pop("params_json"))
    data["experimental"] = bool(data["experimental"])
    return data


def get_inspection(inspection_id: str) -> dict[str, Any] | None:
    with session() as conn:
        row = conn.execute(
            "SELECT * FROM inspections WHERE id = ?", (inspection_id,)
        ).fetchone()
    return _inspection_from_row(row) if row else None


def list_inspections(limit: int = 100) -> list[dict[str, Any]]:
    with session() as conn:
        rows = conn.execute(
            "SELECT * FROM inspections ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_inspection_from_row(row) for row in rows]


def upload_path(stored_name: str) -> Path:
    return config.UPLOAD_DIR / stored_name
