"""Unit tests for Roboflow lighting-split evaluation, 3-seed sweep, and MLflow logging."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import mlflow
import pytest
import yaml
from PIL import Image

from training.evaluate import evaluate_by_lighting
from training.lighting_utils import (
    classify_brightness,
    collect_split_images,
    partition_images_by_lighting,
)
from training.train import run_seed_sweep


def _make_roboflow_dataset(root: Path, include_high: bool = True) -> Path:
    """Create a minimal Roboflow-format dataset with low/normal/high brightness images."""
    for split in ("train", "valid", "test"):
        (root / split / "images").mkdir(parents=True, exist_ok=True)
        (root / split / "labels").mkdir(parents=True, exist_ok=True)

    # Train image
    Image.new("RGB", (64, 64), (120, 120, 120)).save(root / "train" / "images" / "tr1.jpg")
    (root / "train" / "labels" / "tr1.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    # Test images across lighting conditions
    samples = [
        ("low_1.jpg", (25, 25, 25)),
        ("normal_1.jpg", (125, 125, 125)),
    ]
    if include_high:
        samples.append(("high_1.jpg", (230, 230, 230)))

    for fname, color in samples:
        Image.new("RGB", (64, 64), color).save(root / "test" / "images" / fname)
        (root / "test" / "labels" / f"{Path(fname).stem}.txt").write_text(
            "0 0.5 0.5 0.3 0.3\n", encoding="utf-8"
        )

    # Valid image
    Image.new("RGB", (64, 64), (110, 110, 110)).save(root / "valid" / "images" / "v1.jpg")
    (root / "valid" / "labels" / "v1.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    # Roboflow-style relative paths (including ../valid/images quirk)
    data_cfg = {
        "train": "../train/images",
        "val": "../valid/images",
        "test": "../test/images",
        "nc": 1,
        "names": ["aphid"],
    }
    data_yaml = root / "data.yaml"
    data_yaml.write_text(yaml.safe_dump(data_cfg, sort_keys=False), encoding="utf-8")
    return data_yaml


class _StubYOLO:
    """Deterministic stub mimicking Ultralytics YOLO.train and YOLO.val."""

    def __init__(self, weights_path: str) -> None:
        self.weights_path = weights_path

    def train(self, **kwargs):
        save_dir = Path(kwargs["project"]) / kwargs["name"]
        weights_dir = save_dir / "weights"
        weights_dir.mkdir(parents=True, exist_ok=True)
        seed = int(kwargs.get("seed", 42))
        (weights_dir / "best.pt").write_text(f"stub-weights-seed-{seed}", encoding="utf-8")
        (save_dir / "results.csv").write_text(
            "epoch,train/box_loss,metrics/mAP50(B),metrics/mAP50-95(B)\n"
            "1,0.45,0.72,0.48\n",
            encoding="utf-8",
        )
        return SimpleNamespace(save_dir=str(save_dir))

    def val(self, **kwargs):
        yaml_path = Path(kwargs["data"])
        cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        manifest = Path(cfg["val"]).read_text(encoding="utf-8")
        if "low_images" in cfg["val"] or "low_1.jpg" in manifest and "normal_1.jpg" not in manifest:
            box = SimpleNamespace(map50=0.70, map=0.45, mp=0.75, mr=0.65)
        elif "high_images" in cfg["val"]:
            box = SimpleNamespace(map50=0.80, map=0.55, mp=0.82, mr=0.78)
        elif "normal_images" in cfg["val"]:
            box = SimpleNamespace(map50=0.90, map=0.65, mp=0.91, mr=0.88)
        else:
            box = SimpleNamespace(map50=0.82, map=0.56, mp=0.84, mr=0.79)
        return SimpleNamespace(box=box)


def test_brightness_classification_and_roboflow_partitioning(tmp_path: Path) -> None:
    assert classify_brightness(20.0) == "low"
    assert classify_brightness(128.0) == "normal"
    assert classify_brightness(220.0) == "high"

    data_yaml = _make_roboflow_dataset(tmp_path / "dataset")
    test_images = collect_split_images(data_yaml, split="test")
    assert len(test_images) == 3

    buckets = partition_images_by_lighting(test_images)
    assert len(buckets["all"]) == 3
    assert [p.name for p in buckets["low"]] == ["low_1.jpg"]
    assert [p.name for p in buckets["normal"]] == ["normal_1.jpg"]
    assert [p.name for p in buckets["high"]] == ["high_1.jpg"]


def test_evaluate_by_lighting_handles_metrics_and_empty_buckets(tmp_path: Path) -> None:
    data_yaml = _make_roboflow_dataset(tmp_path / "dataset", include_high=False)
    out_json = tmp_path / "eval.json"

    report = evaluate_by_lighting(
        weights_path="yolo11n.pt",
        data_yaml=data_yaml,
        split="test",
        output_json=out_json,
        model_factory=_StubYOLO,
    )

    assert out_json.exists()
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert saved["buckets"]["all"]["num_images"] == 2
    assert saved["buckets"]["low"]["mAP50"] == pytest.approx(0.70)
    assert saved["buckets"]["normal"]["precision"] == pytest.approx(0.91)
    assert saved["buckets"]["high"]["num_images"] == 0
    assert saved["buckets"]["high"]["mAP50"] is None


def test_run_seed_sweep_logs_3_seeds_to_mlflow_and_promotes_weights(tmp_path: Path) -> None:
    data_yaml = _make_roboflow_dataset(tmp_path / "dataset")
    mlruns_dir = tmp_path / "mlruns"
    runs_dir = tmp_path / "runs"
    promote_path = tmp_path / "models" / "gan.pt"

    result = run_seed_sweep(
        data_yaml=data_yaml,
        base_model="yolo11n.pt",
        variant="gan",
        seeds=[42, 123, 456],
        epochs=1,
        imgsz=640,
        batch=4,
        eval_split="test",
        project_dir=runs_dir,
        mlflow_uri=mlruns_dir.as_uri(),
        experiment_name="Green Vision AI-Test",
        promote_to=promote_path,
        model_factory=_StubYOLO,
    )

    assert len(result["seeds"]) == 3
    assert result["aggregated"]["seeds"] == [42, 123, 456]
    assert promote_path.exists()

    agg = result["aggregated"]["metrics"]
    assert agg["low"]["mAP50"]["mean"] == pytest.approx(0.70)
    assert agg["low"]["mAP50"]["std"] == pytest.approx(0.0)
    assert agg["normal"]["recall"]["mean"] == pytest.approx(0.88)

    # Verify parent + 3 nested child runs exist in MLflow
    mlflow.set_tracking_uri(mlruns_dir.as_uri())
    exp = mlflow.get_experiment_by_name("Green Vision AI-Test")
    assert exp is not None
    runs_df = mlflow.search_runs(experiment_ids=[exp.experiment_id])
    assert len(runs_df) == 4  # 1 parent sweep run + 3 seed child runs

    parent_row = runs_df[runs_df["run_id"] == result["mlflow_run_id"]].iloc[0]
    assert parent_row["metrics.low_mAP50_mean"] == pytest.approx(0.70)
    assert parent_row["metrics.all_mAP50_95_mean"] == pytest.approx(0.56)
