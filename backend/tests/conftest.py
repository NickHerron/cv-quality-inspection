from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CVQI_DATA_DIR", str(data_dir))
    # Reload config-dependent modules against the temp data directory.
    import importlib

    import app.config as config
    import app.db as db
    import app.evaluate as evaluate
    import app.images as images
    import app.inspect_service as inspect_service
    import app.main as main

    importlib.reload(config)
    importlib.reload(db)
    importlib.reload(images)
    importlib.reload(inspect_service)
    importlib.reload(evaluate)
    importlib.reload(main)
    db.init_db()
    with TestClient(main.app) as test_client:
        yield test_client
