"""Export one or more trained Ultralytics YOLO checkpoints to ONNX."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO


def export_one(weights: Path, output_dir: Path | None, imgsz: int, opset: int, dynamic: bool, half: bool) -> Path:
    weights = weights.expanduser().resolve()
    if not weights.is_file():
        raise FileNotFoundError(f"Weights file not found: {weights}")
    model = YOLO(str(weights), task="detect")
    exported = Path(model.export(format="onnx", imgsz=imgsz, opset=opset, dynamic=dynamic, half=half, simplify=True))
    if output_dir is None:
        return exported
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / exported.name
    if exported.resolve() != destination.resolve():
        shutil.copy2(exported, destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", nargs="+", type=Path, help="YOLO .pt checkpoint(s)")
    parser.add_argument("--output-dir", type=Path, help="Optional directory for exported ONNX files")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--opset", type=int, default=17)
    parser.add_argument("--dynamic", action="store_true", help="Export dynamic batch/width/height axes")
    parser.add_argument("--half", action="store_true", help="Export FP16 (requires supported hardware/runtime)")
    args = parser.parse_args()
    if args.imgsz < 32:
        parser.error("imgsz must be at least 32")
    for checkpoint in args.weights:
        print(f"{checkpoint} -> {export_one(checkpoint, args.output_dir, args.imgsz, args.opset, args.dynamic, args.half)}")


if __name__ == "__main__":
    main()
