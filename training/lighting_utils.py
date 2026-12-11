"""Roboflow dataset resolution and brightness-based lighting split utilities."""

from __future__ import annotations

import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import numpy as np
import yaml
from PIL import Image, ImageOps

LOW_LIGHT_THRESHOLD = 85.0
HIGH_LIGHT_THRESHOLD = 170.0
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
LIGHTING_BUCKETS = ("low", "normal", "high")


def compute_mean_brightness(image_path: Path) -> float:
    """Compute mean grayscale luminance (0-255) matching backend inference logic."""
    with Image.open(image_path) as img:
        normalized = ImageOps.exif_transpose(img)
        gray = np.asarray(normalized.convert("L"), dtype=np.float32)
    return float(gray.mean())


def classify_brightness(mean_brightness: float) -> str:
    """Classify mean image brightness into 'low', 'normal', or 'high'."""
    if mean_brightness < LOW_LIGHT_THRESHOLD:
        return "low"
    if mean_brightness > HIGH_LIGHT_THRESHOLD:
        return "high"
    return "normal"


def load_data_yaml(data_yaml: Path) -> dict:
    """Load and validate a Roboflow/YOLO data.yaml file."""
    if not data_yaml.exists():
        raise FileNotFoundError(f"Dataset config not found: {data_yaml}")
    with data_yaml.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if "names" not in data:
        raise ValueError(f"Missing 'names' field in {data_yaml}")
    return data


def _resolve_split_entry(data_yaml: Path, raw_entry: str) -> Path:
    """Resolve Roboflow relative split paths (handling ../valid/images quirks)."""
    dataset_dir = data_yaml.resolve().parent
    entry_path = Path(raw_entry)
    if entry_path.is_absolute():
        return entry_path

    direct = (dataset_dir / entry_path).resolve()
    if direct.exists():
        return direct

    # Roboflow exports often write '../valid/images' even when data.yaml is at dataset root
    stripped = raw_entry.lstrip("./\\")
    while stripped.startswith("../") or stripped.startswith("..\\"):
        stripped = stripped[3:]
    fallback = (dataset_dir / stripped).resolve()
    if fallback.exists():
        return fallback

    return direct


def collect_split_images(data_yaml: Path, split: str = "val") -> list[Path]:
    """Collect sorted image paths for a Roboflow split ('train', 'val', 'valid', or 'test')."""
    data = load_data_yaml(data_yaml)

    split_key = split
    if split_key not in data and split == "val" and "valid" in data:
        split_key = "valid"
    if split_key not in data:
        raise KeyError(f"Split '{split}' not found in {data_yaml}. Available: {list(data.keys())}")

    raw_val = data[split_key]
    entries = raw_val if isinstance(raw_val, list) else [raw_val]

    images: list[Path] = []
    for entry in entries:
        resolved = _resolve_split_entry(data_yaml, str(entry))
        if not resolved.exists():
            raise FileNotFoundError(f"Resolved split path does not exist: {resolved}")

        if resolved.is_file() and resolved.suffix.lower() == ".txt":
            for line in resolved.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    images.append(Path(line).resolve())
        elif resolved.is_dir():
            for file_path in sorted(resolved.rglob("*")):
                if file_path.is_file() and file_path.suffix.lower() in IMAGE_EXTENSIONS:
                    images.append(file_path.resolve())
        elif resolved.is_file() and resolved.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(resolved.resolve())

    return sorted(set(images))


def partition_images_by_lighting(image_paths: list[Path]) -> dict[str, list[Path]]:
    """Partition images into 'all', 'low', 'normal', and 'high' based on mean brightness."""
    buckets: dict[str, list[Path]] = {
        "all": list(image_paths),
        "low": [],
        "normal": [],
        "high": [],
    }
    for img_path in image_paths:
        brightness = compute_mean_brightness(img_path)
        bucket = classify_brightness(brightness)
        buckets[bucket].append(img_path)
    return buckets


@contextmanager
def temporary_subset_yaml(
    source_data_yaml: Path,
    image_paths: list[Path],
    bucket_name: str,
) -> Iterator[Path]:
    """Create a temporary YOLO data.yaml pointing 'val' to a manifest of subset images."""
    source_cfg = load_data_yaml(source_data_yaml)
    with tempfile.TemporaryDirectory(prefix=f"green-vision-ai_eval_{bucket_name}_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        manifest_path = tmp_path / f"{bucket_name}_images.txt"
        manifest_path.write_text(
            "\n".join(str(p.resolve()) for p in image_paths) + "\n",
            encoding="utf-8",
        )

        subset_cfg = {
            "path": str(tmp_path),
            "train": str(manifest_path),
            "val": str(manifest_path),
            "names": source_cfg["names"],
        }
        if "nc" in source_cfg:
            subset_cfg["nc"] = source_cfg["nc"]

        subset_yaml = tmp_path / "data.yaml"
        subset_yaml.write_text(yaml.safe_dump(subset_cfg, sort_keys=False), encoding="utf-8")
        yield subset_yaml


@contextmanager
def resolved_data_yaml(source_data_yaml: Path) -> Iterator[Path]:
    """Write a temporary data.yaml with normalized absolute train/val/test paths for Roboflow exports."""
    cfg = load_data_yaml(source_data_yaml)
    normalized = dict(cfg)
    for key in ("train", "val", "valid", "test"):
        if key in cfg and cfg[key]:
            val = cfg[key]
            if isinstance(val, list):
                normalized[key] = [str(_resolve_split_entry(source_data_yaml, str(v))) for v in val]
            else:
                normalized[key] = str(_resolve_split_entry(source_data_yaml, str(val)))

    if "val" not in normalized and "valid" in normalized:
        normalized["val"] = normalized["valid"]

    with tempfile.TemporaryDirectory(prefix="green-vision-ai_data_") as tmp_dir:
        out_yaml = Path(tmp_dir) / "data.yaml"
        out_yaml.write_text(yaml.safe_dump(normalized, sort_keys=False), encoding="utf-8")
        yield out_yaml
