"""Download a small CC BY 4.0 train-only sample from HF for local pipeline smoke checks."""

from __future__ import annotations

import argparse
import io
import json
import urllib.parse
import urllib.request
from pathlib import Path
import shutil

import numpy as np
import yaml
from PIL import Image, ImageEnhance, ImageOps

from training.lighting_utils import classify_brightness

DATASET = "Project-AgML/tea_leaf_disease_pest_detection"
DATASET_URL = f"https://huggingface.co/datasets/{DATASET}"
API_URL = "https://datasets-server.huggingface.co/rows"
CLASS_NAMES = [
    "Black rot of tea", "Brown blight of tea", "Leaf rust of tea",
    "Red Spider infested tea leaf", "Tea Mosquito bug infested leaf",
    "Tea leaf", "White spot of tea", "disease",
]


def _request(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Green Vision AI-training-smoke-check/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def prepare(output: Path, per_bucket: int, max_rows: int, use_existing: bool = False) -> dict[str, int]:
    images_dir, labels_dir = output / "train" / "images", output / "train" / "labels"
    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)
    counts = {name: 0 for name in ("low", "normal", "high")}
    offset = 0
    if use_existing:
        for image_path in sorted(images_dir.glob("*")):
            if image_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            with Image.open(image_path) as opened:
                bucket = classify_brightness(float(np.asarray(ImageOps.exif_transpose(opened).convert("L"), dtype=np.float32).mean()))
            counts[bucket] += 1
    while not use_existing and offset < max_rows and any(count < per_bucket for count in counts.values()):
        query = urllib.parse.urlencode({"dataset": DATASET, "config": "default", "split": "train", "offset": offset, "length": 100})
        payload = json.loads(_request(f"{API_URL}?{query}"))
        rows = payload.get("rows", [])
        if not rows:
            break
        for item in rows:
            row = item["row"]
            image_bytes = _request(row["image"]["src"])
            with Image.open(io.BytesIO(image_bytes)) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
                brightness = float(np.asarray(image.convert("L"), dtype=np.float32).mean())
                bucket = classify_brightness(brightness)
                if counts[bucket] >= per_bucket:
                    continue
                index = int(item["row_idx"])
                stem = f"leaf_{index:05d}"
                image.save(images_dir / f"{stem}.jpg", quality=95)
            object_data = row.get("objects", {})
            boxes, categories = object_data.get("bbox", []), object_data.get("categories", [])
            label_lines = []
            for box, category in zip(boxes, categories):
                if len(box) != 4:
                    continue
                x, y, width, height = map(float, box)  # source format is pixel xywh
                image_width, image_height = row["image"]["width"], row["image"]["height"]
                label_lines.append(
                    f"{int(category)} {(x + width / 2) / image_width:.8f} "
                    f"{(y + height / 2) / image_height:.8f} {width / image_width:.8f} {height / image_height:.8f}"
                )
            (labels_dir / f"{stem}.txt").write_text("\n".join(label_lines), encoding="utf-8")
            counts[bucket] += 1
            if all(count >= per_bucket for count in counts.values()):
                break
        offset += len(rows)

    # A smoke dataset may not naturally contain all exposure levels. Fill missing
    # buckets by changing exposure of train images only; attribution records this.
    normal_images = []
    for candidate in sorted(images_dir.glob("*.jpg")):
        with Image.open(candidate) as opened:
            brightness = float(np.asarray(ImageOps.exif_transpose(opened).convert("L"), dtype=np.float32).mean())
        if classify_brightness(brightness) == "normal":
            normal_images.append(candidate)
    for target, factor in (("low", 0.35), ("high", 2.5)):
        index = 0
        while counts[target] < per_bucket and normal_images:
            source = normal_images[index % len(normal_images)]
            with Image.open(source) as opened:
                original = ImageOps.exif_transpose(opened).convert("RGB")
                adjusted = ImageEnhance.Brightness(original).enhance(factor)
                brightness = float(np.asarray(adjusted.convert("L"), dtype=np.float32).mean())
                if classify_brightness(brightness) != target:
                    index += 1
                    if index >= len(normal_images) * 4:
                        break
                    continue
                variant = images_dir / f"{source.stem}_sim_{target}.jpg"
                adjusted.save(variant, quality=95)
            source_label = labels_dir / f"{source.stem}.txt"
            if source_label.exists():
                shutil.copy2(source_label, labels_dir / f"{variant.stem}.txt")
            counts[target] += 1
            index += 1
    if any(count < 2 for count in counts.values()):
        raise RuntimeError(f"Could not collect at least two examples per brightness bucket within {max_rows} rows: {counts}")
    config = {"path": str(output.resolve()), "train": "train/images", "val": "train/images", "nc": len(CLASS_NAMES), "names": CLASS_NAMES}
    (output / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    license_text = (
        "Source: Tea-Leaf Disease and Pest Detection Dataset (Project-AgML), "
        "https://huggingface.co/datasets/Project-AgML/tea_leaf_disease_pest_detection\n"
        "License: CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n"
        "Attribution: Project-AgML; derived smoke-test subset prepared by Green Vision AI. "
        "Only records in the source train split were downloaded. Missing brightness "
        "domains were filled with exposure-adjusted copies of train images for smoke testing.\n"
    )
    (output / "ATTRIBUTION.txt").write_text(license_text, encoding="utf-8")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("training/sample_data/tea_pest_smoke"))
    parser.add_argument("--per-bucket", type=int, default=8)
    parser.add_argument("--max-rows", type=int, default=2000)
    parser.add_argument("--use-existing", action="store_true", help="reuse downloaded train samples and synthesize any missing lighting buckets")
    args = parser.parse_args()
    if args.per_bucket < 2 or args.max_rows < args.per_bucket * 3:
        parser.error("per-bucket must be at least 2 and max-rows must be at least 3x per-bucket")
    print(prepare(args.output, args.per_bucket, args.max_rows, args.use_existing))


if __name__ == "__main__":
    main()
