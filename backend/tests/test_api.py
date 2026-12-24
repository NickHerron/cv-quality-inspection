from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "coupons" / "images"


def test_rejects_wrong_type(client):
    response = client.post(
        "/api/uploads",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_rejects_corrupt_image(client):
    payload = b"\x89PNG\r\n\x1a\n" + b"corrupt-bytes"
    response = client.post(
        "/api/uploads",
        files={"file": ("broken.png", payload, "image/png")},
    )
    assert response.status_code == 400
    assert "decoded" in response.json()["detail"] or "readable" in response.json()["detail"]


def test_rejects_oversized_file(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 128)
    image = cv2.imread(str(SAMPLES / "coupon-good.png"))
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    response = client.post(
        "/api/uploads",
        files={"file": ("coupon-good.png", encoded.tobytes(), "image/png")},
    )
    assert response.status_code == 400
    assert "upload limit" in response.json()["detail"]


def test_upload_inspect_history_and_report_match(client):
    with open(SAMPLES / "coupon-scratch.png", "rb") as handle:
        upload = client.post(
            "/api/uploads",
            files={"file": ("coupon-scratch.png", handle, "image/png")},
        )
    assert upload.status_code == 200
    upload_id = upload.json()["id"]
    inspection = client.post(
        "/api/inspections",
        json={
            "source_kind": "upload",
            "source_id": upload_id,
            "reference_kind": "sample",
            "reference_id": "coupon-good-ref",
        },
    )
    assert inspection.status_code == 200
    body = inspection.json()
    assert body["width"] == 640
    assert body["height"] == 480
    overlay = client.get(body["overlay_url"])
    assert overlay.status_code == 200
    decoded = cv2.imdecode(np.frombuffer(overlay.content, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape[1] == body["width"]
    assert decoded.shape[0] == body["height"]

    history = client.get("/api/history").json()["inspections"]
    stored = next(item for item in history if item["id"] == body["id"])
    report = client.get(f"/api/inspections/{body['id']}/report").json()
    assert stored["defect_percent"] == report["defect_percent"] == body["defect_percent"]
    assert stored["disposition"] == report["disposition"] == body["disposition"]
    assert stored["finding_count"] == report["finding_count"] == body["finding_count"]
    html = client.get(f"/api/inspections/{body['id']}/report?format=html")
    assert html.status_code == 200
    assert "Experimental detection" in html.text


def test_health_labels_experimental_use(client):
    payload = client.get("/api/health").json()
    assert payload["experimental"] is True
    assert "not a production inspection system" in payload["label"]
