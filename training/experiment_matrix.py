"""Build and train the controlled E1-E4 illumination-robustness experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import yaml
import mlflow
from PIL import Image, ImageEnhance, ImageOps

from training.lighting_utils import collect_split_images, load_data_yaml, resolved_data_yaml
from training.evaluate import evaluate_by_lighting
from training.train import DEFAULT_SEEDS, aggregate_seed_reports, run_seed_sweep

EXPERIMENTS = {
    "E1": "original",
    "E2": "original_plus_conventional_brightness",
    "E3": "original_plus_gan_lighting",
    "E4": "original_plus_conventional_and_gan",
}


def _safe_stem(path: Path) -> str:
    short_hash = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:10]
    return f"{path.stem}_{short_hash}"


def _source_label(image_path: Path) -> Path | None:
    for parent in image_path.parents:
        if parent.name == "images":
            label = parent.parent / "labels" / image_path.relative_to(parent).with_suffix(".txt")
            return label if label.is_file() else None
    return None


def _load_accepted_gan_images(quality_path: Path) -> list[tuple[Path, Path]]:
    report_path = quality_path / "quality_report.json" if quality_path.is_dir() else quality_path
    if not report_path.is_file():
        raise FileNotFoundError(f"Quality-gate report not found: {report_path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    accepted: list[tuple[Path, Path]] = []
    for row in report.get("items", []):
        if not row.get("accepted"):
            continue
        image = Path(row.get("output") or row.get("generated", ""))
        label = image.with_suffix(".txt")
        if image.is_file() and label.is_file():
            accepted.append((image, label))
    if not accepted:
        raise ValueError("The quality gate report contains no accepted generated images with YOLO labels.")
    return accepted


def _copy_gan_assets(accepted: list[tuple[Path, Path]], images_dir: Path, labels_dir: Path) -> list[Path]:
    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for image, label in accepted:
        stem = _safe_stem(image)
        destination = images_dir / f"{stem}{image.suffix.lower()}"
        shutil.copy2(image, destination)
        shutil.copy2(label, labels_dir / f"{stem}.txt")
        copied.append(destination.resolve())
    return copied


def _make_conventional_brightness_assets(
    train_images: list[Path], output_dir: Path, factors: list[float]
) -> list[Path]:
    images_dir, labels_dir = output_dir / "images", output_dir / "labels"
    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)
    variants: list[Path] = []
    for index, source in enumerate(train_images, start=1):
        source_label = _source_label(source)
        for factor in factors:
            stem = f"{_safe_stem(source)}_brightness_{factor:g}"
            destination = images_dir / f"{stem}.jpg"
            with Image.open(source) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
                ImageEnhance.Brightness(image).enhance(factor).save(destination, quality=95)
            if source_label:
                shutil.copy2(source_label, labels_dir / f"{stem}.txt")
            variants.append(destination.resolve())
        if index % 500 == 0:
            print(f"Created brightness variants for {index}/{len(train_images)} training images")
    return variants


def _write_experiment_yaml(
    source_yaml: Path,
    experiment_dir: Path,
    train_images: list[Path],
) -> Path:
    experiment_dir.mkdir(parents=True, exist_ok=True)
    train_list = experiment_dir / "train_images.txt"
    train_list.write_text("\n".join(str(path.resolve()) for path in train_images) + "\n", encoding="utf-8")
    with resolved_data_yaml(source_yaml) as normalized_yaml:
        config: dict[str, Any] = yaml.safe_load(normalized_yaml.read_text(encoding="utf-8")) or {}
    config["train"] = str(train_list.resolve())
    config["path"] = str(source_yaml.parent.resolve())
    destination = experiment_dir / "data.yaml"
    destination.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return destination


def prepare_experiment_matrix(
    data_yaml: Path,
    gan_quality: Path,
    output_dir: Path,
    brightness_factors: list[float],
    eval_split: str,
) -> dict[str, Any]:
    data_yaml = data_yaml.resolve()
    source_config = load_data_yaml(data_yaml)
    if "test" not in source_config and eval_split == "test":
        raise ValueError("A real test split is required for the paper matrix. Provide test: in data.yaml or explicitly use --eval-split val for development only.")
    train_images = collect_split_images(data_yaml, "train")
    val_split = "val" if "val" in source_config else "valid"
    val_images = collect_split_images(data_yaml, val_split)
    test_images = collect_split_images(data_yaml, "test") if "test" in source_config else []
    splits = {"train": set(train_images), "validation": set(val_images), "test": set(test_images)}
    for first, second in (("train", "validation"), ("train", "test"), ("validation", "test")):
        overlap = splits[first] & splits[second]
        if overlap:
            raise ValueError(f"Dataset leakage: {len(overlap)} images appear in both {first} and {second} splits.")
    if not train_images or not val_images:
        raise ValueError("Training and validation splits must both contain images.")
    unlabeled = [path for path in train_images if _source_label(path) is None]
    if unlabeled:
        raise ValueError(
            f"{len(unlabeled)} training images have no matching YOLO label file. "
            "Provide an empty .txt file for genuine background images; missing labels are not treated as negatives."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    conventional = _make_conventional_brightness_assets(
        train_images, output_dir / "assets" / "conventional", brightness_factors
    )
    gan_pairs = _load_accepted_gan_images(gan_quality)
    gan_images = _copy_gan_assets(gan_pairs, output_dir / "assets" / "gan" / "images", output_dir / "assets" / "gan" / "labels")
    experiment_yamls: dict[str, str] = {}
    train_lists: dict[str, list[str]] = {}
    for code in EXPERIMENTS:
        selected = list(train_images)
        if code in ("E2", "E4"):
            selected.extend(conventional)
        if code in ("E3", "E4"):
            selected.extend(gan_images)
        yaml_path = _write_experiment_yaml(data_yaml, output_dir / "datasets" / code, selected)
        experiment_yamls[code] = str(yaml_path.resolve())
        train_lists[code] = [str(path.resolve()) for path in selected]

    manifest = {
        "source_data_yaml": str(data_yaml),
        "evaluation_split": eval_split,
        "lighting_thresholds_mean_gray_0_255": {"low_below": 85, "high_above": 170},
        "small_object_definition": "ground-truth bbox area < 32x32 pixels",
        "brightness_factors": brightness_factors,
        "counts": {
            "real_train_images": len(train_images),
            "real_validation_images": len(val_images),
            "real_test_images": len(test_images),
            "conventional_variants": len(conventional),
            "accepted_gan_variants": len(gan_images),
        },
        "experiments": {
            code: {"training_images": len(train_lists[code]), "data_yaml": experiment_yamls[code]}
            for code in EXPERIMENTS
        },
        "split_policy": "Only original train images are augmented. Validation and test entries remain the real source splits for all experiments.",
    }
    (output_dir / "experiment_matrix.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Roboflow data.yaml with disjoint train/val/test splits")
    parser.add_argument("--gan-quality", type=Path, required=True, help="Quality-gate output directory or quality_report.json")
    parser.add_argument("--output", type=Path, default=Path("training/runs/illumination_experiments"))
    parser.add_argument("--brightness-factors", type=float, nargs="+", default=[0.5, 1.5])
    parser.add_argument("--eval-split", choices=("test", "val"), default="test")
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default=None)
    parser.add_argument("--seeds", type=int, nargs="+", default=DEFAULT_SEEDS)
    parser.add_argument("--prepare-only", action="store_true", help="Build E1-E4 train manifests without starting expensive model training")
    args = parser.parse_args()
    if any(factor <= 0 or factor == 1 for factor in args.brightness_factors):
        parser.error("brightness factors must be positive and different from 1.0")

    manifest = prepare_experiment_matrix(args.data, args.gan_quality, args.output, args.brightness_factors, args.eval_split)
    print(json.dumps(manifest["counts"], indent=2))
    if args.prepare_only:
        print(f"Prepared experiment manifests at {args.output.resolve()}")
        return

    results: dict[str, Any] = {}
    for code, description in EXPERIMENTS.items():
        data_path = Path(manifest["experiments"][code]["data_yaml"])
        print(f"\n=== {code}: {description} ===")
        run_result = run_seed_sweep(
            data_yaml=data_path,
            base_model=args.model,
            variant=code,
            seeds=args.seeds,
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            device=args.device,
            # Select checkpoints using validation only. The held-out test split is
            # evaluated after all seed training is complete.
            eval_split="val",
            project_dir=args.output / "runs" / code,
            experiment_name="Green Vision AI-Illumination-E1-E4",
        )
        test_seed_reports = []
        for seed_result in run_result["seeds"]:
            test_report = evaluate_by_lighting(
                weights_path=seed_result["best_weights"],
                data_yaml=args.data,
                split=args.eval_split,
                imgsz=args.imgsz,
                batch=args.batch,
                device=args.device,
                output_json=Path(seed_result["save_dir"]) / f"eval_{args.eval_split}_lighting.json",
            )
            test_seed_reports.append({"seed": seed_result["seed"], "best_weights": seed_result["best_weights"], "eval": test_report})
        test_aggregate = aggregate_seed_reports(test_seed_reports)
        mlflow.set_tracking_uri((Path(__file__).resolve().parent / "mlruns").as_uri())
        mlflow.set_experiment("Green Vision AI-Illumination-E1-E4-Test")
        with mlflow.start_run(run_name=f"{code}_{args.eval_split}_evaluation"):
            mlflow.log_params({"experiment": code, "description": description, "split": args.eval_split,
                               "seeds": ",".join(str(seed) for seed in args.seeds)})
            for bucket, metrics in test_aggregate["metrics"].items():
                for metric, stats in metrics.items():
                    if stats["mean"] is not None:
                        mlflow.log_metric(f"{bucket}_{metric}_mean", stats["mean"])
                        mlflow.log_metric(f"{bucket}_{metric}_std", stats["std"])
        all_metrics = test_aggregate["metrics"]["all"]
        results[code] = {
            "description": description,
            "seeds": test_aggregate["seeds"],
            "best_seed": run_result["aggregated"]["best_seed"],
            "metrics_all_mean_std": all_metrics,
            "lighting_metrics_mean_std": {
                bucket: test_aggregate["metrics"][bucket]
                for bucket in ("low", "normal", "high")
            },
        }

    final = {"design": manifest, "results": results}
    result_path = args.output / "paper_results.json"
    result_path.write_text(json.dumps(final, indent=2), encoding="utf-8")
    lines = ["| Experiment | Data | mAP50 | mAP50-95 | AP small | Precision | Recall |", "|---|---|---:|---:|---:|---:|---:|"]
    for code, result in results.items():
        metrics = result["metrics_all_mean_std"]
        cells = []
        for key in ("mAP50", "mAP50_95", "AP_small", "precision", "recall"):
            value = metrics[key]
            cells.append(f"{value['mean']:.4f} +/- {value['std']:.4f}" if value["mean"] is not None else "n/a")
        lines.append(f"| {code} | {result['description']} | {' | '.join(cells)} |")
    summary = "\n".join(lines)
    (args.output / "paper_results.md").write_text(summary + "\n", encoding="utf-8")
    print(f"\n{summary}\n\nSaved results: {result_path}")


if __name__ == "__main__":
    main()
