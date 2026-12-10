"""Application settings and YAML model configuration loader."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def _resolve_repo_root() -> Path:
    """Resolve the repository root whether running locally or inside Docker."""
    # In local dev: backend/app/config.py -> parent[2] is repo root
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "models").exists():
        return candidate
    # In Docker container: /app/app/config.py with /models mounted at root
    return Path("/app")


REPO_ROOT = _resolve_repo_root()
DEFAULT_MODELS_DIR = Path(
    os.getenv("MODELS_DIR", str(REPO_ROOT / "models" if (REPO_ROOT / "models").exists() else Path("/models")))
)
DEFAULT_CONFIG_PATH = Path(os.getenv("MODEL_CONFIG_PATH", str(DEFAULT_MODELS_DIR / "config.yaml")))

MAX_IMAGE_SIDE = int(os.getenv("MAX_IMAGE_SIDE", "640"))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))
LOW_LIGHT_THRESHOLD = float(os.getenv("LOW_LIGHT_THRESHOLD", "85.0"))
HIGH_LIGHT_THRESHOLD = float(os.getenv("HIGH_LIGHT_THRESHOLD", "170.0"))


def get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass(frozen=True)
class ModelEntryConfig:
    key: str
    label: str
    description: str
    weights_path: str
    fallback_weights_path: str | None = None
    fallback_description: str | None = None


@dataclass(frozen=True)
class ModelsConfig:
    default_model: str
    fallback_to_pretrained: bool
    pretrained_placeholder: str
    models: dict[str, ModelEntryConfig] = field(default_factory=dict)


def load_models_config(config_path: Path | None = None) -> ModelsConfig:
    """Load model definitions from models/config.yaml."""
    path = config_path or DEFAULT_CONFIG_PATH
    if not path.exists():
        return ModelsConfig(
            default_model="beetle",
            fallback_to_pretrained=True,
            pretrained_placeholder="pest_yolo11s.pt",
            models={
                "baseline": ModelEntryConfig(
                    key="baseline",
                    label="Baseline YOLO11",
                    description="Default YOLO11 baseline slot",
                    weights_path="baseline.pt",
                ),
                "gan": ModelEntryConfig(
                    key="gan",
                    label="GAN-Augmented YOLO11",
                    description="Default GAN-augmented YOLO11 slot",
                    weights_path="gan.pt",
                ),
                "beetle": ModelEntryConfig(
                    key="beetle",
                    label="Beetle & Larva Detector",
                    description="Single-class beetle detection",
                    weights_path="beetle.pt",
                    fallback_weights_path="beetle_yolov8.pt",
                    fallback_description="Public beetle model; does not identify exact species or other pest classes.",
                ),
            },
        )

    with path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh) or {}

    raw_models = raw.get("models") or {}
    parsed_models: dict[str, ModelEntryConfig] = {}
    for key, entry in raw_models.items():
        if not isinstance(entry, dict):
            continue
        parsed_models[key] = ModelEntryConfig(
            key=key,
            label=str(entry.get("label", key)),
            description=str(entry.get("description", "")),
            weights_path=str(entry.get("weights_path", f"{key}.pt")),
            fallback_weights_path=(
                str(entry["fallback_weights_path"]) if entry.get("fallback_weights_path") else None
            ),
            fallback_description=(
                str(entry["fallback_description"]) if entry.get("fallback_description") else None
            ),
        )

    default_model = str(raw.get("default_model") or next(iter(parsed_models), "baseline"))
    return ModelsConfig(
        default_model=default_model,
        fallback_to_pretrained=bool(raw.get("fallback_to_pretrained", True)),
        pretrained_placeholder=str(raw.get("pretrained_placeholder", "yolo11n.pt")),
        models=parsed_models,
    )
