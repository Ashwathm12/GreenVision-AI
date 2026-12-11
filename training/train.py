"""Train YOLO11 on a Roboflow dataset across 3 seeds, evaluate by lighting, and log to MLflow."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path
from typing import Any, Callable

import mlflow
import numpy as np
from ultralytics import SETTINGS, YOLO

from training.evaluate import METRIC_KEYS, evaluate_by_lighting, format_eval_table
from training.lighting_utils import (
    HIGH_LIGHT_THRESHOLD,
    LIGHTING_BUCKETS,
    LOW_LIGHT_THRESHOLD,
    load_data_yaml,
    resolved_data_yaml,
)

DEFAULT_SEEDS = [42, 123, 456]


def _default_mlruns_uri() -> str:
    return (Path(__file__).resolve().parent / "mlruns").as_uri()


def _resolve_eval_split(data_yaml: Path, requested: str | None) -> str:
    if requested:
        return requested
    cfg = load_data_yaml(data_yaml)
    if "test" in cfg:
        return "test"
    if "val" in cfg:
        return "val"
    return "valid"


def _read_final_train_metrics(results_csv: Path) -> dict[str, float]:
    """Parse final epoch metrics from Ultralytics results.csv if available."""
    if not results_csv.exists():
        return {}
    with results_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    last = rows[-1]
    parsed: dict[str, float] = {}
    for key, val in last.items():
        clean_key = key.strip().replace("/", "_").replace("(", "").replace(")", "")
        if clean_key == "epoch":
            continue
        try:
            parsed[f"train_epoch_{clean_key}"] = round(float(val.strip()), 5)
        except (ValueError, AttributeError):
            continue
    return parsed


def aggregate_seed_reports(seed_reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute mean and std across seeds for every lighting bucket and metric."""
    summary: dict[str, dict[str, dict[str, float | None]]] = {}
    for bucket in ("all", *LIGHTING_BUCKETS):
        summary[bucket] = {}
        for metric in METRIC_KEYS:
            values = [
                r["eval"]["buckets"][bucket][metric]
                for r in seed_reports
                if r["eval"]["buckets"].get(bucket, {}).get(metric) is not None
            ]
            if not values:
                summary[bucket][metric] = {"mean": None, "std": None}
            else:
                arr = np.asarray(values, dtype=np.float64)
                summary[bucket][metric] = {
                    "mean": round(float(arr.mean()), 4),
                    "std": round(float(arr.std(ddof=0)), 4),
                }

    best_entry = max(
        seed_reports,
        key=lambda r: (
            r["eval"]["buckets"]["all"].get("mAP50_95") or 0.0,
            r["eval"]["buckets"]["all"].get("mAP50") or 0.0,
        ),
    )

    return {
        "seeds": [r["seed"] for r in seed_reports],
        "best_seed": best_entry["seed"],
        "best_weights": best_entry["best_weights"],
        "metrics": summary,
    }


def format_sweep_summary_markdown(variant: str, aggregated: dict[str, Any]) -> str:
    """Format 3-seed mean ± std lighting breakdown as Markdown."""
    lines = [
        f"# Green Vision AI 3-Seed Summary (`{variant}`)",
        "",
        f"- **Seeds**: `{aggregated['seeds']}`",
        f"- **Best Seed**: `{aggregated['best_seed']}` (`{aggregated['best_weights']}`)",
        "",
        "| Lighting Split | mAP50 (mean ± std) | mAP50-95 (mean ± std) | Precision (mean ± std) | Recall (mean ± std) | AP small (mean ± std) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for bucket in ("all", *LIGHTING_BUCKETS):
        row = aggregated["metrics"][bucket]
        cells = []
        for metric in METRIC_KEYS:
            mean = row[metric]["mean"]
            std = row[metric]["std"]
            cells.append(f"{mean:.4f} ± {std:.4f}" if mean is not None else "—")
        lines.append(f"| {bucket} | {' | '.join(cells)} |")
    return "\n".join(lines)


def run_seed_sweep(
    data_yaml: Path | str,
    base_model: str = "yolo11n.pt",
    variant: str = "baseline",
    seeds: list[int] | None = None,
    epochs: int = 50,
    imgsz: int = 640,
    batch: int = 16,
    device: str | None = None,
    eval_split: str | None = None,
    project_dir: Path | str = Path("training/runs"),
    mlflow_uri: str | None = None,
    experiment_name: str = "Green Vision AI-YOLO11",
    promote_to: Path | str | None = None,
    model_factory: Callable[[str], Any] = YOLO,
) -> dict[str, Any]:
    """Train YOLO11 across multiple seeds, evaluate by lighting, and log everything to MLflow."""
    # Prevent Ultralytics internal MLflow callback from colliding with nested sweep runs
    SETTINGS.update({"mlflow": False})

    data_path = Path(data_yaml).resolve()
    chosen_seeds = seeds or list(DEFAULT_SEEDS)
    resolved_split = _resolve_eval_split(data_path, eval_split)
    runs_root = Path(project_dir).resolve()
    runs_root.mkdir(parents=True, exist_ok=True)

    tracking_uri = mlflow_uri or _default_mlruns_uri()
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)

    seed_reports: list[dict[str, Any]] = []

    with mlflow.start_run(run_name=f"{variant}_sweep") as parent_run:
        mlflow.log_params(
            {
                "variant": variant,
                "base_model": base_model,
                "seeds": ",".join(str(s) for s in chosen_seeds),
                "num_seeds": len(chosen_seeds),
                "epochs": epochs,
                "imgsz": imgsz,
                "batch": batch,
                "eval_split": resolved_split,
                "data_yaml": str(data_path),
                "low_light_threshold": LOW_LIGHT_THRESHOLD,
                "high_light_threshold": HIGH_LIGHT_THRESHOLD,
            }
        )

        for seed in chosen_seeds:
            run_name = f"{variant}_seed_{seed}"
            with mlflow.start_run(run_name=run_name, nested=True):
                mlflow.log_params(
                    {
                        "variant": variant,
                        "base_model": base_model,
                        "seed": seed,
                        "epochs": epochs,
                        "imgsz": imgsz,
                        "batch": batch,
                        "eval_split": resolved_split,
                    }
                )

                model = model_factory(base_model)
                with resolved_data_yaml(data_path) as norm_yaml:
                    train_kwargs: dict[str, Any] = {
                        "data": str(norm_yaml),
                        "epochs": epochs,
                        "imgsz": imgsz,
                        "batch": batch,
                        "seed": seed,
                        "project": str(runs_root),
                        "name": run_name,
                        "exist_ok": True,
                    }
                    if device is not None:
                        train_kwargs["device"] = device
                    train_result = model.train(**train_kwargs)

                save_dir = Path(getattr(train_result, "save_dir", runs_root / run_name))
                best_weights = save_dir / "weights" / "best.pt"
                if not best_weights.exists():
                    last_weights = save_dir / "weights" / "last.pt"
                    best_weights = last_weights if last_weights.exists() else Path(base_model)

                train_metrics = _read_final_train_metrics(save_dir / "results.csv")
                if train_metrics:
                    mlflow.log_metrics(train_metrics)

                eval_json_path = save_dir / "eval_lighting.json"
                eval_report = evaluate_by_lighting(
                    weights_path=best_weights,
                    data_yaml=data_path,
                    split=resolved_split,
                    imgsz=imgsz,
                    batch=batch,
                    device=device,
                    output_json=eval_json_path,
                    model_factory=model_factory,
                )

                for bucket, bucket_data in eval_report["buckets"].items():
                    mlflow.log_metric(f"{bucket}_num_images", bucket_data["num_images"])
                    for metric in METRIC_KEYS:
                        if bucket_data[metric] is not None:
                            mlflow.log_metric(f"{bucket}_{metric}", bucket_data[metric])

                if best_weights.exists():
                    mlflow.log_artifact(str(best_weights), artifact_path="weights")
                if eval_json_path.exists():
                    mlflow.log_artifact(str(eval_json_path), artifact_path="eval")
                for plot_name in ("results.png", "confusion_matrix.png", "PR_curve.png"):
                    plot_path = save_dir / plot_name
                    if plot_path.exists():
                        mlflow.log_artifact(str(plot_path), artifact_path="plots")

                print(f"\n=== Seed {seed} ({variant}) ===")
                print(format_eval_table(eval_report))

                seed_reports.append(
                    {
                        "seed": seed,
                        "save_dir": str(save_dir),
                        "best_weights": str(best_weights),
                        "eval": eval_report,
                    }
                )

        aggregated = aggregate_seed_reports(seed_reports)
        for bucket, bucket_stats in aggregated["metrics"].items():
            for metric, stats in bucket_stats.items():
                if stats["mean"] is not None:
                    mlflow.log_metric(f"{bucket}_{metric}_mean", stats["mean"])
                    mlflow.log_metric(f"{bucket}_{metric}_std", stats["std"])

        sweep_dir = runs_root / f"{variant}_sweep_summary"
        sweep_dir.mkdir(parents=True, exist_ok=True)
        summary_json = sweep_dir / "summary_3seeds.json"
        summary_md = sweep_dir / "summary_3seeds.md"
        full_output = {
            "variant": variant,
            "mlflow_run_id": parent_run.info.run_id,
            "aggregated": aggregated,
            "seeds": seed_reports,
        }
        summary_json.write_text(json.dumps(full_output, indent=2), encoding="utf-8")
        md_text = format_sweep_summary_markdown(variant, aggregated)
        summary_md.write_text(md_text, encoding="utf-8")

        mlflow.log_artifact(str(summary_json), artifact_path="summary")
        mlflow.log_artifact(str(summary_md), artifact_path="summary")

        if promote_to is not None:
            best_src = Path(aggregated["best_weights"])
            if best_src.exists():
                dest = Path(promote_to)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(best_src, dest)
                full_output["promoted_to"] = str(dest.resolve())

        print(f"\n{md_text}")
        return full_output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train YOLO11 across 3 seeds on a Roboflow dataset and log lighting-split metrics to MLflow."
    )
    parser.add_argument("--data", required=True, help="Path to Roboflow data.yaml")
    parser.add_argument("--model", default="yolo11n.pt", help="Base YOLO11 weights (.pt)")
    parser.add_argument(
        "--variant",
        default="baseline",
        help="Experiment variant tag (e.g. 'baseline' or 'gan')",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=DEFAULT_SEEDS,
        help="Random seeds to run (default: 42 123 456)",
    )
    parser.add_argument("--epochs", type=int, default=50, help="Training epochs per seed")
    parser.add_argument("--imgsz", type=int, default=640, help="Input image size")
    parser.add_argument("--batch", type=int, default=16, help="Batch size")
    parser.add_argument("--device", default=None, help="Training device (e.g. '0' or 'cpu')")
    parser.add_argument(
        "--eval-split",
        default=None,
        choices=["val", "valid", "test"],
        help="Split for lighting-bucket evaluation (defaults to 'test' if present, else 'val')",
    )
    parser.add_argument("--project", default="training/runs", help="Output runs directory")
    parser.add_argument("--mlflow-uri", default=None, help="MLflow tracking URI (defaults to training/mlruns)")
    parser.add_argument("--experiment", default="Green Vision AI-YOLO11", help="MLflow experiment name")
    parser.add_argument(
        "--promote-to",
        default=None,
        help="Optional path to copy best seed weights to (e.g. models/baseline.pt)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_seed_sweep(
        data_yaml=args.data,
        base_model=args.model,
        variant=args.variant,
        seeds=args.seeds,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        eval_split=args.eval_split,
        project_dir=args.project,
        mlflow_uri=args.mlflow_uri,
        experiment_name=args.experiment,
        promote_to=args.promote_to,
    )


if __name__ == "__main__":
    main()
