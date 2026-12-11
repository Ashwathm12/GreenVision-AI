"""Health, model listing, and prediction endpoints."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from app.config import MAX_UPLOAD_BYTES
from app.schemas import CompareResponse, HealthResponse, ModelsListResponse, PredictResponse
from app.services.detector import DetectorService, InvalidImageError, UnknownModelError

router = APIRouter()


def _get_detector(request: Request) -> DetectorService:
    detector: DetectorService | None = getattr(request.app.state, "detector", None)
    if detector is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model detector service is not initialized.",
        )
    return detector


async def _read_upload_bytes(file: UploadFile) -> bytes:
    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )
    return raw_bytes


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(request: Request) -> HealthResponse:
    detector = _get_detector(request)
    return HealthResponse(
        status="ok",
        loaded_models=list(detector.loaded_models.keys()),
    )


@router.get("/models", response_model=ModelsListResponse, tags=["Models"])
async def list_models(request: Request) -> ModelsListResponse:
    detector = _get_detector(request)
    return ModelsListResponse(
        default_model=detector.models_config.default_model,
        models=detector.list_models(),
    )


@router.post("/predict", response_model=PredictResponse, tags=["Inference"])
async def predict(
    request: Request,
    file: UploadFile = File(..., description="Image file to analyze"),
    model: str = Form(default="beetle", description="Model key from models/config.yaml"),
    conf: float = Form(default=0.05, ge=0.01, le=0.95, description="Confidence threshold"),
) -> PredictResponse:
    detector = _get_detector(request)
    raw_bytes = await _read_upload_bytes(file)

    try:
        if model == "ensemble":
            return detector.predict_all(raw_bytes=raw_bytes, conf=conf)
        return detector.predict(raw_bytes=raw_bytes, model_key=model, conf=conf)
    except UnknownModelError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidImageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/compare", response_model=CompareResponse, tags=["Inference"])
async def compare(
    request: Request,
    file: UploadFile = File(..., description="Image file to compare across Baseline and GAN models"),
    conf: float = Form(default=0.05, ge=0.01, le=0.95, description="Confidence threshold"),
    baseline_model: str = Form(default="baseline", description="Baseline model key"),
    gan_model: str = Form(default="gan", description="GAN-augmented model key"),
) -> CompareResponse:
    detector = _get_detector(request)
    raw_bytes = await _read_upload_bytes(file)

    try:
        return detector.compare(
            raw_bytes=raw_bytes,
            conf=conf,
            baseline_key=baseline_model,
            gan_key=gan_model,
        )
    except UnknownModelError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidImageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
