"""Evaluate a trained YOLO11 model overall and split by lighting condition."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Callable

import numpy as np
from ultralytics import YOLO

from training.lighting_utils import (
    LIGHTING_BUCKETS,
    collect_split_images,
    partition_images_by_lighting,
    temporary_subset_yaml,
)

METRIC_KEYS = ("mAP50", "mAP50_95", "precision", "recall", "AP_small")
SMALL_OBJECT_AREA = 32 * 32
IOU_THRESHOLDS = tuple(round(0.5 + 0.05 * idx, 2) for idx in range(10))


def _safe_float(value: Any) -> float:
    val = float(value)
    if math.isnan(val) or math.isinf(val):
        return 0.0
    return round(val, 4)


def extract_detection_metrics(val_result: Any) -> dict[str, float]:
    """Extract mAP50, mAP50-95, precision, and recall from an Ultralytics val result."""
    box = getattr(val_result, "box", None)
    if box is None:
        raise ValueError("Validation result does not expose '.box' metrics.")

    return {
        "mAP50": _safe_float(getattr(box, "map50", 0.0)),
        "mAP50_95": _safe_float(getattr(box, "map", 0.0)),
        "precision": _safe_float(getattr(box, "mp", 0.0)),
        "recall": _safe_float(getattr(box, "mr", 0.0)),
    }


def _box_iou(first: list[float], second: list[float]) -> float:
    x1, y1 = max(first[0], second[0]), max(first[1], second[1])
    x2, y2 = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    area_b = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    return intersection / max(area_a + area_b - intersection, 1e-12)


def evaluate_small_object_ap(
    model: Any,
    image_paths: list[Path],
    imgsz: int = 640,
    conf: float = 0.001,
    device: str | None = None,
    area_limit: int = SMALL_OBJECT_AREA,
) -> dict[str, Any]:
    """Compute COCO-style AP for GT boxes smaller than 32x32 source pixels."""
    small_gt: dict[int, dict[str, list[list[float]]]] = {}
    large_gt: dict[int, dict[str, list[list[float]]]] = {}
    predictions: dict[int, list[tuple[float, str, list[float]]]] = {}
    small_count = 0
    label_files = 0

    for image_path in image_paths:
        image_id = str(image_path.resolve())
        label_path: Path | None = None
        for parent in image_path.parents:
            if parent.name == "images":
                label_path = parent.parent / "labels" / image_path.relative_to(parent).with_suffix(".txt")
                break
        try:
            from PIL import Image, ImageOps

            with Image.open(image_path) as opened:
                image_size = ImageOps.exif_transpose(opened).size
        except OSError:
            continue
        width, height = image_size
        if label_path and label_path.is_file():
            label_files += 1
            for line in label_path.read_text(encoding="utf-8").splitlines():
                fields = line.split()
                if len(fields) < 5:
                    continue
                class_id = int(float(fields[0]))
                cx, cy, bw, bh = map(float, fields[1:5])
                x1, y1 = (cx - bw / 2) * width, (cy - bh / 2) * height
                x2, y2 = (cx + bw / 2) * width, (cy + bh / 2) * height
                box = [x1, y1, x2, y2]
                is_small = bw * width * bh * height < area_limit
                target = small_gt if is_small else large_gt
                target.setdefault(class_id, {}).setdefault(image_id, []).append(box)
                if is_small:
                    small_count += 1

        predict_kwargs: dict[str, Any] = {"source": str(image_path), "imgsz": imgsz, "conf": conf, "verbose": False}
        if device is not None:
            predict_kwargs["device"] = device
        result = model.predict(**predict_kwargs)[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None:
            continue
        for coords, score, class_id in zip(boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist()):
            predictions.setdefault(int(class_id), []).append((float(score), image_id, [float(v) for v in coords]))

    if label_files == 0:
        raise ValueError("Small-object AP requires YOLO label files alongside evaluation images.")
    classes = sorted(class_id for class_id, per_image in small_gt.items() if sum(map(len, per_image.values())) > 0)
    if not classes:
        return {"AP_small": None, "small_ground_truths": 0, "small_classes": 0, "area_limit_px2": area_limit}

    average_precisions: list[float] = []
    recall_samples = [idx / 100 for idx in range(101)]
    for class_id in classes:
        class_gt = small_gt[class_id]
        gt_count = sum(len(boxes) for boxes in class_gt.values())
        class_predictions = sorted(predictions.get(class_id, []), key=lambda item: item[0], reverse=True)
        class_large = large_gt.get(class_id, {})
        for threshold in IOU_THRESHOLDS:
            matched: dict[str, set[int]] = {}
            true_positives: list[float] = []
            false_positives: list[float] = []
            for _, image_id, pred_box in class_predictions:
                candidates = class_gt.get(image_id, [])
                used = matched.setdefault(image_id, set())
                best_iou, best_idx = 0.0, -1
                for idx, gt_box in enumerate(candidates):
                    overlap = _box_iou(pred_box, gt_box)
                    if idx not in used and overlap > best_iou:
                        best_iou, best_idx = overlap, idx
                if best_idx >= 0 and best_iou >= threshold:
                    used.add(best_idx)
                    true_positives.append(1.0)
                    false_positives.append(0.0)
                elif max((_box_iou(pred_box, b) for b in class_large.get(image_id, [])), default=0.0) >= threshold:
                    # COCO ignores detections matched to non-small objects for AP_small.
                    continue
                else:
                    true_positives.append(0.0)
                    false_positives.append(1.0)
            if not true_positives:
                average_precisions.append(0.0)
                continue
            tp = np.cumsum(true_positives)
            fp = np.cumsum(false_positives)
            recalls = tp / gt_count
            precisions = tp / np.maximum(tp + fp, 1e-12)
            for idx in range(len(precisions) - 2, -1, -1):
                precisions[idx] = max(precisions[idx], precisions[idx + 1])
            average_precisions.append(
                float(np.mean([max(precisions[recalls >= recall], default=0.0) for recall in recall_samples]))
            )
    return {
        "AP_small": round(float(np.mean(average_precisions)), 4),
        "small_ground_truths": small_count,
        "small_classes": len(classes),
        "area_limit_px2": area_limit,
    }


def evaluate_by_lighting(
    weights_path: Path | str,
    data_yaml: Path | str,
    split: str = "val",
    imgsz: int = 640,
    batch: int = 16,
    conf: float = 0.001,
    iou: float = 0.6,
    device: str | None = None,
    output_json: Path | str | None = None,
    model_factory: Callable[[str], Any] = YOLO,
) -> dict[str, Any]:
    """Evaluate weights on a Roboflow split and break down metrics by lighting condition."""
    data_path = Path(data_yaml).resolve()
    weights = Path(weights_path)
    images = collect_split_images(data_path, split=split)
    partitions = partition_images_by_lighting(images)

    model = model_factory(str(weights))
    bucket_results: dict[str, dict[str, Any]] = {}

    for bucket in ("all", *LIGHTING_BUCKETS):
        bucket_images = partitions[bucket]
        if not bucket_images:
            bucket_results[bucket] = {
                "num_images": 0,
                "mAP50": None,
                "mAP50_95": None,
                "precision": None,
                "recall": None,
                "AP_small": None,
            }
            continue

        with temporary_subset_yaml(data_path, bucket_images, bucket) as subset_yaml:
            val_kwargs: dict[str, Any] = {
                "data": str(subset_yaml),
                "split": "val",
                "imgsz": imgsz,
                "batch": batch,
                "conf": conf,
                "iou": iou,
                "verbose": False,
                "plots": False,
            }
            if device is not None:
                val_kwargs["device"] = device
            val_result = model.val(**val_kwargs)

        metrics = extract_detection_metrics(val_result)
        bucket_results[bucket] = {
            "num_images": len(bucket_images),
            "AP_small": None,
            **metrics,
        }

    if hasattr(model, "predict"):
        small_report = evaluate_small_object_ap(model, images, imgsz=imgsz, conf=conf, device=device)
        bucket_results["all"].update(small_report)

    report = {
        "weights": str(weights),
        "data_yaml": str(data_path),
        "split": split,
        "buckets": bucket_results,
    }

    if output_json is not None:
        out_path = Path(output_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def format_eval_table(report: dict[str, Any]) -> str:
    """Format a lighting-split evaluation report as a Markdown table."""
    lines = [
        "| Lighting Split | Images | mAP50 | mAP50-95 | Precision | Recall | AP small |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bucket in ("all", *LIGHTING_BUCKETS):
        row = report["buckets"].get(bucket, {})
        num = row.get("num_images", 0)
        fmt = lambda k: f"{row[k]:.4f}" if row.get(k) is not None else "—"
        lines.append(
            f"| {bucket} | {num} | {fmt('mAP50')} | {fmt('mAP50_95')} | {fmt('precision')} | {fmt('recall')} | {fmt('AP_small')} |"
        )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate YOLO11 weights on a Roboflow dataset split by lighting condition."
    )
    parser.add_argument("--weights", required=True, help="Path to trained .pt weights")
    parser.add_argument("--data", required=True, help="Path to Roboflow data.yaml")
    parser.add_argument(
        "--split",
        default="val",
        choices=["val", "valid", "test", "train"],
        help="Dataset split to evaluate",
    )
    parser.add_argument("--imgsz", type=int, default=640, help="Evaluation image size")
    parser.add_argument("--batch", type=int, default=16, help="Evaluation batch size")
    parser.add_argument("--conf", type=float, default=0.001, help="Confidence threshold for val")
    parser.add_argument("--iou", type=float, default=0.6, help="NMS IoU threshold")
    parser.add_argument("--device", default=None, help="Device (e.g. '0' or 'cpu')")
    parser.add_argument("--output-json", default=None, help="Optional path to save JSON report")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = evaluate_by_lighting(
        weights_path=args.weights,
        data_yaml=args.data,
        split=args.split,
        imgsz=args.imgsz,
        batch=args.batch,
        conf=args.conf,
        iou=args.iou,
        device=args.device,
        output_json=args.output_json,
    )
    print(format_eval_table(report))


if __name__ == "__main__":
    main()
