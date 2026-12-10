"""Measure Ultralytics end-to-end prediction latency for .pt and .onnx models."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path
from typing import Any

import numpy as np
from ultralytics import YOLO


def benchmark(weights: Path, source: Path, imgsz: int, conf: float, warmup: int, repeats: int, device: str) -> dict[str, Any]:
    weights, source = weights.resolve(), source.resolve()
    if not weights.is_file():
        raise FileNotFoundError(f"Model file not found: {weights}")
    if not source.is_file():
        raise FileNotFoundError(f"Benchmark image not found: {source}")
    model = YOLO(str(weights), task="detect")
    kwargs = {"source": str(source), "imgsz": imgsz, "conf": conf, "device": device, "verbose": False, "save": False}
    for _ in range(warmup):
        model.predict(**kwargs)

    durations: list[float] = []
    prediction: Any = None
    for _ in range(repeats):
        start = time.perf_counter()
        prediction = model.predict(**kwargs)
        durations.append((time.perf_counter() - start) * 1000)
    sorted_ms = sorted(durations)
    return {
        "weights": str(weights), "format": weights.suffix.lower().lstrip("."),
        "source": str(source), "imgsz": imgsz, "device": device,
        "warmup_runs": warmup, "measured_runs": repeats,
        "mean_ms": round(statistics.mean(durations), 3),
        "median_ms": round(statistics.median(durations), 3),
        "p95_ms": round(float(np.percentile(sorted_ms, 95)), 3),
        "min_ms": round(min(durations), 3), "max_ms": round(max(durations), 3),
        "throughput_fps": round(1000 / statistics.mean(durations), 3),
        "detections_last_run": len(prediction[0].boxes) if prediction else 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", nargs="+", type=Path, help="One or more .pt or .onnx model files")
    parser.add_argument("--source", type=Path, required=True, help="The same image is used for every model")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--device", default="cpu", help="Ultralytics device, e.g. cpu, 0")
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()
    if args.imgsz < 32 or not 0 <= args.conf <= 1 or args.warmup < 0 or args.repeats < 1:
        parser.error("imgsz must be >=32, conf in [0,1], warmup >=0, repeats >=1")
    results = [benchmark(weights, args.source, args.imgsz, args.conf, args.warmup, args.repeats, args.device) for weights in args.weights]
    report = {"benchmark": "Ultralytics predict end-to-end latency", "results": results}
    rendered = json.dumps(report, indent=2)
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
