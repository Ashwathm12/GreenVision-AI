"""Pydantic schemas for Green Vision AI API responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


LightingLabel = Literal["low", "normal", "high"]


class DetectionItem(BaseModel):
    class_name: str = Field(..., description="Detected class name")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score")
    box: list[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Bounding box coordinates [x1, y1, x2, y2] in resized image pixels",
    )


class PredictResponse(BaseModel):
    model: str
    model_label: str
    models_used: list[str] = Field(default_factory=list)
    using_placeholder: bool
    fallback_description: str | None = None
    annotated_image: str = Field(..., description="Base64-encoded PNG image with bounding boxes")
    detections: list[DetectionItem]
    pest_count: int = Field(..., ge=0)
    inference_ms: float = Field(..., ge=0.0)
    lighting_label: LightingLabel
    mean_brightness: float = Field(..., ge=0.0, le=255.0)
    image_width: int = Field(..., gt=0)
    image_height: int = Field(..., gt=0)


class ModelInfo(BaseModel):
    key: str
    label: str
    description: str
    weights_path: str
    using_placeholder: bool
    loaded: bool


class ModelsListResponse(BaseModel):
    default_model: str
    models: list[ModelInfo]


class HealthResponse(BaseModel):
    status: str
    loaded_models: list[str]


class ClassComparison(BaseModel):
    class_name: str
    baseline_count: int = Field(..., ge=0)
    gan_count: int = Field(..., ge=0)
    count_diff: int
    baseline_avg_conf: float | None = Field(default=None, ge=0.0, le=1.0)
    gan_avg_conf: float | None = Field(default=None, ge=0.0, le=1.0)
    conf_diff: float | None = None


class CompareSummary(BaseModel):
    baseline_count: int = Field(..., ge=0)
    gan_count: int = Field(..., ge=0)
    count_diff: int
    baseline_avg_conf: float | None = Field(default=None, ge=0.0, le=1.0)
    gan_avg_conf: float | None = Field(default=None, ge=0.0, le=1.0)
    avg_conf_diff: float | None = None
    class_breakdown: list[ClassComparison]


class CompareResponse(BaseModel):
    lighting_label: LightingLabel
    mean_brightness: float = Field(..., ge=0.0, le=255.0)
    image_width: int = Field(..., gt=0)
    image_height: int = Field(..., gt=0)
    baseline: PredictResponse
    gan: PredictResponse
    summary: CompareSummary
