"""FastAPI application for the experimental inspection bench."""

from __future__ import annotations

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from . import config, db, images, samples
from .evaluate import evaluate_pack
from .inspect_service import SourceError, run_inspection
from .learned import load_comparison
from .reports import report_html, report_payload

app = FastAPI(
    title="CV Quality Inspection",
    description=config.EXPERIMENTAL_LABEL,
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    db.init_db()


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "experimental": True,
        "label": config.EXPERIMENTAL_LABEL,
    }


@app.get("/api/config")
def read_config() -> dict:
    from .vision.params import InspectParams

    params = InspectParams()
    return {
        "max_upload_bytes": config.MAX_UPLOAD_BYTES,
        "max_image_edge": config.MAX_IMAGE_EDGE,
        "min_image_edge": config.MIN_IMAGE_EDGE,
        "allowed_extensions": sorted(config.ALLOWED_EXTENSIONS),
        "allowed_content_types": sorted(config.ALLOWED_CONTENT_TYPES),
        "experimental_label": config.EXPERIMENTAL_LABEL,
        "default_params": params.to_dict(),
        "defect_percent_formula": "100 * defect_mask_area_px / inspected_area_px",
        "disposition_rules": {
            "accept": f"defect percent < {params.review_percent} and no findings",
            "review": f"defect percent >= {params.review_percent} or only review-grade findings",
            "reject": (
                f"defect percent >= {params.reject_percent} or any scratch, crack, stain, "
                "or missing_feature finding"
            ),
        },
    }


@app.get("/api/samples")
def get_samples() -> dict:
    return {"samples": samples.list_samples()}


@app.get("/api/samples/{sample_id}/image")
def get_sample_image(sample_id: str) -> FileResponse:
    try:
        sample, path = samples.resolve_sample(sample_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Sample not found.") from exc
    media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media, filename=sample["filename"])


@app.post("/api/uploads")
async def create_upload(file: UploadFile = File(...)) -> dict:
    payload = await file.read()
    try:
        record = images.store_upload(file.filename or "upload.bin", file.content_type, payload)
    except images.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": record["id"],
        "original_name": record["original_name"],
        "content_type": record["content_type"],
        "byte_size": record["byte_size"],
        "width": record["width"],
        "height": record["height"],
        "created_at": record["created_at"],
        "image_url": f"/api/uploads/{record['id']}/image",
        "experimental_label": config.EXPERIMENTAL_LABEL,
    }


@app.get("/api/uploads/{upload_id}")
def read_upload(upload_id: str) -> dict:
    record = db.get_upload(upload_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Upload not found.")
    return {
        "id": record["id"],
        "original_name": record["original_name"],
        "content_type": record["content_type"],
        "byte_size": record["byte_size"],
        "width": record["width"],
        "height": record["height"],
        "created_at": record["created_at"],
        "image_url": f"/api/uploads/{record['id']}/image",
    }


class InspectRequest(BaseModel):
    source_kind: str
    source_id: str
    reference_kind: str | None = None
    reference_id: str | None = None
    params: dict | None = Field(default=None)


@app.post("/api/inspections")
def create_inspection(body: InspectRequest) -> dict:
    try:
        return run_inspection(
            body.source_kind,
            body.source_id,
            body.reference_kind,
            body.reference_id,
            body.params,
        )
    except SourceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except images.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/inspections/{inspection_id}")
def read_inspection(inspection_id: str) -> dict:
    record = db.get_inspection(inspection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    record["experimental_label"] = config.EXPERIMENTAL_LABEL
    record["overlay_url"] = f"/api/inspections/{inspection_id}/overlay"
    if record["source_kind"] == "upload":
        record["source_image_url"] = f"/api/uploads/{record['source_id']}/image"
    else:
        record["source_image_url"] = f"/api/samples/{record['source_id']}/image"
    return record


@app.get("/api/learned-comparison")
def learned_comparison() -> dict:
    return load_comparison()


@app.get("/api/evaluation")
def read_evaluation() -> dict:
    cached = config.DATA_DIR / "evaluation.json"
    if cached.exists():
        import json

        return json.loads(cached.read_text(encoding="utf-8"))
    return evaluate_pack()


@app.post("/api/evaluation/run")
def run_evaluation() -> dict:
    return evaluate_pack()


@app.get("/api/history")
def inspection_history(limit: int = 100) -> dict:
    records = db.list_inspections(limit=max(1, min(limit, 500)))
    items = []
    for record in records:
        item = report_payload(record)
        items.append(item)
    return {"inspections": items, "experimental_label": config.EXPERIMENTAL_LABEL}


@app.get("/api/inspections/{inspection_id}/report")
def inspection_report(inspection_id: str, format: str = "json"):
    record = db.get_inspection(inspection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    if format == "html":
        return HTMLResponse(report_html(record))
    return report_payload(record)


@app.get("/api/inspections/{inspection_id}/overlay")
def get_overlay(inspection_id: str) -> FileResponse:
    record = db.get_inspection(inspection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    path = config.OVERLAY_DIR / record["overlay_name"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="Overlay image is missing.")
    return FileResponse(path, media_type="image/png", filename=f"{inspection_id}-overlay.png")


@app.get("/api/uploads/{upload_id}/image")
def get_upload_image(upload_id: str) -> FileResponse:
    record = db.get_upload(upload_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Upload not found.")
    path = db.upload_path(record["stored_name"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored image is missing.")
    return FileResponse(path, media_type=record["content_type"], filename=record["original_name"])
