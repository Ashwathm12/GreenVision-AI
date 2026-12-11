"""YOLO11 model registry, preprocessing, lighting estimation, and inference."""

from __future__ import annotations

import base64
import io
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
from ultralytics import YOLO

from app.config import (
    DEFAULT_CONFIG_PATH,
    DEFAULT_MODELS_DIR,
    HIGH_LIGHT_THRESHOLD,
    LOW_LIGHT_THRESHOLD,
    MAX_IMAGE_SIDE,
    ModelEntryConfig,
    ModelsConfig,
    load_models_config,
)
from app.schemas import (
    ClassComparison,
    CompareResponse,
    CompareSummary,
    DetectionItem,
    LightingLabel,
    ModelInfo,
    PredictResponse,
)
from app.services.model_assets import (
    BEETLE_MODEL_FILENAME,
    PEST_MODEL_FILENAME,
    ensure_beetle_model,
    ensure_pest_model,
)

logger = logging.getLogger("green-vision-ai.detector")


class InvalidImageError(ValueError):
    """Raised when an uploaded file cannot be decoded as a valid image."""


class UnknownModelError(KeyError):
    """Raised when the requested model key is not loaded or configured."""


@dataclass
class LoadedModel:
    config: ModelEntryConfig
    model: Any
    resolved_weights: str
    using_placeholder: bool


def classify_lighting(image: Image.Image) -> tuple[LightingLabel, float]:
    """Compute mean grayscale brightness (0-255) and map to low/normal/high."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    mean_brightness = float(gray.mean())
    if mean_brightness < LOW_LIGHT_THRESHOLD:
        label: LightingLabel = "low"
    elif mean_brightness > HIGH_LIGHT_THRESHOLD:
        label = "high"
    else:
        label = "normal"
    return label, round(mean_brightness, 2)


def decode_and_resize_image(raw_bytes: bytes, target_max_side: int = MAX_IMAGE_SIDE) -> Image.Image:
    """Validate image bytes, normalize orientation, and resize to the configured max side."""
    if not raw_bytes:
        raise InvalidImageError("Uploaded file is empty.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            normalized = ImageOps.exif_transpose(img)
            rgb = normalized.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidImageError("Invalid or unsupported image file.") from exc

    width, height = rgb.size
    if width <= 0 or height <= 0:
        raise InvalidImageError("Image has invalid dimensions.")

    longest = max(width, height)
    if longest != target_max_side:
        scale = target_max_side / float(longest)
        new_w = max(1, int(round(width * scale)))
        new_h = max(1, int(round(height * scale)))
        rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

    return rgb


def encode_png_base64(image: Image.Image) -> str:
    """Encode a PIL Image as a base64 PNG string."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def annotate_detections(image: Image.Image, detections: list[DetectionItem]) -> Image.Image:
    """Draw restrained green overlays on the original RGB image (no channel changes)."""
    annotated = image.copy().convert("RGB")
    draw = ImageDraw.Draw(annotated)
    font_size = max(10, round(min(image.size) / 58))
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", font_size)
    except OSError:
        font = ImageFont.load_default()

    line_color = (16, 185, 129)
    label_background = (6, 78, 59)
    occupied_labels: list[tuple[int, int, int, int]] = []
    for detection in detections:
        x1, y1, x2, y2 = detection.box
        draw.rectangle((x1, y1, x2, y2), outline=line_color, width=max(2, font_size // 6))
        label = (
            f"{detection.confidence:.0%}"
            if detection.class_name.casefold() == "beetle"
            else f"{detection.class_name} {detection.confidence:.2f}"
        )
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        label_width, label_height = right - left + 10, bottom - top + 6
        label_x = max(0, min(round(x1), image.width - label_width))
        candidates = (
            round(y1) - label_height,
            round(y1),
            round(y2) - label_height,
            round(y2),
        )
        label_y = max(0, min(candidates[0], image.height - label_height))
        for candidate_y in candidates:
            candidate_y = max(0, min(candidate_y, image.height - label_height))
            candidate_rect = (label_x, candidate_y, label_x + label_width, candidate_y + label_height)
            if all(
                candidate_rect[2] <= x_left
                or candidate_rect[0] >= x_right
                or candidate_rect[3] <= y_top
                or candidate_rect[1] >= y_bottom
                for x_left, y_top, x_right, y_bottom in occupied_labels
            ):
                label_y = candidate_y
                break
        occupied_labels.append((label_x, label_y, label_x + label_width, label_y + label_height))
        draw.rounded_rectangle(
            (label_x, label_y, label_x + label_width, label_y + label_height),
            radius=3,
            fill=label_background,
        )
        draw.text((label_x + 5, label_y + 2), label, fill=(255, 255, 255), font=font)
    return annotated


def _average_confidence(detections: list[DetectionItem]) -> float | None:
    if not detections:
        return None
    return round(sum(d.confidence for d in detections) / len(detections), 4)


def _build_compare_summary(baseline: PredictResponse, gan: PredictResponse) -> CompareSummary:
    base_avg = _average_confidence(baseline.detections)
    gan_avg = _average_confidence(gan.detections)
    avg_diff = round(gan_avg - base_avg, 4) if (base_avg is not None and gan_avg is not None) else None

    by_class_base: dict[str, list[float]] = {}
    for det in baseline.detections:
        by_class_base.setdefault(det.class_name, []).append(det.confidence)

    by_class_gan: dict[str, list[float]] = {}
    for det in gan.detections:
        by_class_gan.setdefault(det.class_name, []).append(det.confidence)

    all_classes = sorted(set(by_class_base.keys()) | set(by_class_gan.keys()))
    breakdown: list[ClassComparison] = []
    for cls_name in all_classes:
        b_scores = by_class_base.get(cls_name, [])
        g_scores = by_class_gan.get(cls_name, [])
        b_cls_avg = round(sum(b_scores) / len(b_scores), 4) if b_scores else None
        g_cls_avg = round(sum(g_scores) / len(g_scores), 4) if g_scores else None
        cls_conf_diff = (
            round(g_cls_avg - b_cls_avg, 4)
            if (b_cls_avg is not None and g_cls_avg is not None)
            else None
        )
        breakdown.append(
            ClassComparison(
                class_name=cls_name,
                baseline_count=len(b_scores),
                gan_count=len(g_scores),
                count_diff=len(g_scores) - len(b_scores),
                baseline_avg_conf=b_cls_avg,
                gan_avg_conf=g_cls_avg,
                conf_diff=cls_conf_diff,
            )
        )

    return CompareSummary(
        baseline_count=baseline.pest_count,
        gan_count=gan.pest_count,
        count_diff=gan.pest_count - baseline.pest_count,
        baseline_avg_conf=base_avg,
        gan_avg_conf=gan_avg,
        avg_conf_diff=avg_diff,
        class_breakdown=breakdown,
    )


class DetectorService:
    """Manages YOLO11 models loaded once at startup and executes inference."""

    def __init__(
        self,
        models_dir: Path | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.models_dir = models_dir or DEFAULT_MODELS_DIR
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.models_config: ModelsConfig = load_models_config(self.config_path)
        self.loaded_models: dict[str, LoadedModel] = {}

    def load_all(self) -> None:
        """Load every configured model once at startup."""
        self.models_config = load_models_config(self.config_path)
        self.loaded_models.clear()

        for key, entry in self.models_config.models.items():
            weights_candidate = Path(entry.weights_path)
            if not weights_candidate.is_absolute():
                weights_candidate = self.models_dir / weights_candidate

            using_placeholder = False
            if weights_candidate.exists():
                resolved_path = str(weights_candidate)
                logger.info("Loading custom weights for '%s' from %s", key, resolved_path)
            elif self.models_config.fallback_to_pretrained:
                using_placeholder = True
                fallback_name = entry.fallback_weights_path or self.models_config.pretrained_placeholder
                placeholder_in_dir = self.models_dir / fallback_name
                if placeholder_in_dir.name == BEETLE_MODEL_FILENAME:
                    try:
                        ensure_beetle_model(placeholder_in_dir)
                    except Exception as exc:
                        generic_fallback = self.models_dir / self.models_config.pretrained_placeholder
                        if generic_fallback.is_file():
                            logger.warning("Beetle fallback unavailable (%s); using generic pest fallback.", exc)
                            placeholder_in_dir = generic_fallback
                        else:
                            raise RuntimeError(
                                f"Beetle model missing at {placeholder_in_dir}; connect to the internet to download it."
                            ) from exc
                elif placeholder_in_dir.name == PEST_MODEL_FILENAME:
                    try:
                        ensure_pest_model(placeholder_in_dir)
                    except Exception as exc:
                        raise RuntimeError(
                            f"Pest model weights are missing at {placeholder_in_dir}. "
                            "Connect to the internet once or download them with "
                            "`python -m backend.app.services.model_assets`."
                        ) from exc
                resolved_path = (
                    str(placeholder_in_dir)
                    if placeholder_in_dir.exists()
                    else self.models_config.pretrained_placeholder
                )
                logger.warning(
                    "Weights '%s' not found for '%s'; falling back to placeholder '%s'.",
                    weights_candidate,
                    key,
                    resolved_path,
                )
            else:
                raise FileNotFoundError(
                    f"Weights file not found for model '{key}': {weights_candidate}"
                )

            yolo_model = YOLO(resolved_path)
            self.loaded_models[key] = LoadedModel(
                config=entry,
                model=yolo_model,
                resolved_weights=resolved_path,
                using_placeholder=using_placeholder,
            )

    def list_models(self) -> list[ModelInfo]:
        """Return metadata for all configured models."""
        items: list[ModelInfo] = []
        for key, entry in self.models_config.models.items():
            loaded = self.loaded_models.get(key)
            items.append(
                ModelInfo(
                    key=key,
                    label=entry.label,
                    description=entry.description,
                    weights_path=entry.weights_path,
                    using_placeholder=loaded.using_placeholder if loaded else True,
                    loaded=loaded is not None,
                )
            )
        return items

    def get_model(self, model_key: str | None) -> LoadedModel:
        key = model_key or self.models_config.default_model
        loaded = self.loaded_models.get(key)
        if loaded is None:
            available = ", ".join(self.loaded_models.keys()) or "none"
            raise UnknownModelError(f"Unknown model '{key}'. Available models: {available}")
        return loaded

    def _run_inference(
        self,
        image: Image.Image,
        img_np: np.ndarray,
        loaded: LoadedModel,
        conf: float,
        lighting_label: LightingLabel,
        mean_brightness: float,
    ) -> PredictResponse:
        """Run a loaded YOLO model on the normalized field image."""
        t0 = time.perf_counter()
        beetle_detector = loaded.config.key == "beetle"
        # The beetle checkpoint was trained with ordinary single-scale prediction;
        # TTA adds duplicate, oversized boxes on this clustered foliage domain.
        results = loaded.model.predict(
            source=img_np,
            conf=conf,
            # Upscale the normalized image internally for small
            # beetles and larvae; boxes retain normalized image coordinates.
            imgsz=1280 if beetle_detector else MAX_IMAGE_SIDE,
            augment=not beetle_detector,
            iou=0.3 if beetle_detector else 0.6,
            max_det=500,
            verbose=False,
        )
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        if not results:
            return PredictResponse(
                model=loaded.config.key,
                model_label=loaded.config.label,
                using_placeholder=loaded.using_placeholder,
                fallback_description=loaded.config.fallback_description if loaded.using_placeholder else None,
                annotated_image=encode_png_base64(image),
                detections=[],
                pest_count=0,
                inference_ms=inference_ms,
                lighting_label=lighting_label,
                mean_brightness=mean_brightness,
                image_width=image.width,
                image_height=image.height,
            )

        result = results[0]
        detections: list[DetectionItem] = []
        names = getattr(result, "names", {}) or {}
        boxes = getattr(result, "boxes", None)

        if boxes is not None and len(boxes) > 0:
            xyxy_list = boxes.xyxy.tolist()
            conf_list = boxes.conf.tolist()
            cls_list = boxes.cls.tolist()
            for coords, score, cls_idx in zip(xyxy_list, conf_list, cls_list):
                cls_id = int(cls_idx)
                class_name = str(names.get(cls_id, cls_id)) if isinstance(names, dict) else str(cls_id)
                detections.append(
                    DetectionItem(
                        class_name=class_name,
                        confidence=round(float(score), 4),
                        box=[round(float(c), 2) for c in coords],
                    )
                )

        # Draw onto our original RGB image to preserve color and avoid Ultralytics'
        # default bright red annotation palette.
        annotated_img = annotate_detections(image, detections)
        annotated_b64 = encode_png_base64(annotated_img)

        return PredictResponse(
            model=loaded.config.key,
            model_label=loaded.config.label,
            using_placeholder=loaded.using_placeholder,
            fallback_description=loaded.config.fallback_description if loaded.using_placeholder else None,
            annotated_image=annotated_b64,
            detections=detections,
            pest_count=len(detections),
            inference_ms=inference_ms,
            lighting_label=lighting_label,
            mean_brightness=mean_brightness,
            image_width=image.width,
            image_height=image.height,
        )

    def predict(self, raw_bytes: bytes, model_key: str | None = None, conf: float = 0.05) -> PredictResponse:
        """Preprocess image, classify lighting, run YOLO11 prediction, and return structured results."""
        loaded = self.get_model(model_key)
        image = decode_and_resize_image(raw_bytes, MAX_IMAGE_SIDE)
        lighting_label, mean_brightness = classify_lighting(image)
        # Ultralytics treats NumPy input as OpenCV BGR. Convert the normalized
        # RGB image to BGR before passing the array to the predictor.
        img_np = np.asarray(image)[:, :, ::-1].copy()
        return self._run_inference(image, img_np, loaded, conf, lighting_label, mean_brightness)

    def predict_all(self, raw_bytes: bytes, conf: float = 0.05) -> PredictResponse:
        """Run each loaded detector and merge overlapping boxes into one result."""
        image = decode_and_resize_image(raw_bytes, MAX_IMAGE_SIDE)
        lighting_label, mean_brightness = classify_lighting(image)
        img_np = np.asarray(image)[:, :, ::-1].copy()
        # Include specialized beetle weights and the broad IP102 detector. GAN
        # and baseline may point to the same fallback checkpoint, so skip exact
        # duplicate weight paths while still allowing separately trained weights.
        candidates: list[LoadedModel] = []
        seen_weights: set[str] = set()
        preferred = ["beetle", "baseline", "gan"]
        ordered_keys = [key for key in preferred if key in self.loaded_models]
        ordered_keys += [key for key in self.loaded_models if key not in ordered_keys]
        for key in ordered_keys:
            loaded = self.loaded_models[key]
            resolved = str(Path(loaded.resolved_weights).resolve()).casefold()
            if resolved in seen_weights:
                continue
            seen_weights.add(resolved)
            candidates.append(loaded)

        outputs = []
        for model in candidates:
            # Retain weak specialist candidates for the ensemble, then apply
            # the user's threshold uniformly after collecting each model.
            model_conf = min(conf, 0.01) if model.config.key == "beetle" else conf
            outputs.append(self._run_inference(image, img_np, model, model_conf, lighting_label, mean_brightness))
        all_detections = [det for output in outputs for det in output.detections]
        # Confidence-ranked suppression avoids counting the same insect twice
        # when separate specialist and general models agree on its location.
        kept: list[DetectionItem] = []
        all_detections = [det for det in all_detections if det.confidence >= conf]
        for det in sorted(all_detections, key=lambda item: item.confidence, reverse=True):
            x1, y1, x2, y2 = det.box
            duplicate = False
            for prior in kept:
                px1, py1, px2, py2 = prior.box
                intersection = max(0, min(x2, px2) - max(x1, px1)) * max(0, min(y2, py2) - max(y1, py1))
                area_a = max(0, x2 - x1) * max(0, y2 - y1)
                area_b = max(0, px2 - px1) * max(0, py2 - py1)
                union = area_a + area_b - intersection
                if union and intersection / union > 0.48:
                    duplicate = True
                    break
            if not duplicate:
                kept.append(det)

        return PredictResponse(
            model="ensemble",
            model_label="Multi-model pest detector",
            models_used=[model.config.label for model in candidates],
            using_placeholder=any(output.using_placeholder for output in outputs),
            fallback_description="One or more public fallback weights are active. Review each detection visually." if any(output.using_placeholder for output in outputs) else None,
            annotated_image=encode_png_base64(annotate_detections(image, kept)),
            detections=kept,
            pest_count=len(kept),
            inference_ms=round(sum(output.inference_ms for output in outputs), 2),
            lighting_label=lighting_label,
            mean_brightness=mean_brightness,
            image_width=image.width,
            image_height=image.height,
        )

    def compare(
        self,
        raw_bytes: bytes,
        conf: float = 0.05,
        baseline_key: str = "baseline",
        gan_key: str = "gan",
    ) -> CompareResponse:
        """Preprocess image once and run both Baseline and GAN models for comparison."""
        baseline_loaded = self.get_model(baseline_key)
        gan_loaded = self.get_model(gan_key)

        image = decode_and_resize_image(raw_bytes, MAX_IMAGE_SIDE)
        lighting_label, mean_brightness = classify_lighting(image)
        img_np = np.asarray(image)[:, :, ::-1].copy()

        baseline_res = self._run_inference(
            image, img_np, baseline_loaded, conf, lighting_label, mean_brightness
        )
        gan_res = self._run_inference(
            image, img_np, gan_loaded, conf, lighting_label, mean_brightness
        )

        return CompareResponse(
            lighting_label=lighting_label,
            mean_brightness=mean_brightness,
            image_width=image.width,
            image_height=image.height,
            baseline=baseline_res,
            gan=gan_res,
            summary=_build_compare_summary(baseline_res, gan_res),
        )
