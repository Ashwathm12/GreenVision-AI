"""Score CycleGAN outputs against their source and real train-lighting domains."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageOps
from skimage.metrics import structural_similarity

from training.lighting_utils import classify_brightness, collect_split_images, compute_mean_brightness


def _tensor_image(path: Path, size: int, device: torch.device) -> torch.Tensor:
    with Image.open(path) as opened:
        image = ImageOps.fit(ImageOps.exif_transpose(opened).convert("RGB"), (size, size), method=Image.Resampling.BICUBIC)
        array = np.asarray(image, dtype=np.uint8)
    return torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0).to(device)


def _ssim(a: Path, b: Path) -> float:
    with Image.open(a) as image:
        first = np.asarray(ImageOps.exif_transpose(image).convert("RGB"), dtype=np.uint8)
    with Image.open(b) as image:
        second = np.asarray(ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), first.shape[1::-1], method=Image.Resampling.BICUBIC), dtype=np.uint8)
    return float(structural_similarity(first, second, channel_axis=2, data_range=255))


def _load_manifest(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Generated training manifest not found: {path}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for row in rows:
        for key in ("source", "generated"):
            if not Path(row[key]).is_file():
                raise FileNotFoundError(f"Missing {key} image in manifest: {row[key]}")
    return rows


def run_gate(data_yaml: Path, manifest: Path, output: Path, min_ssim: float, max_lpips: float, max_fid: float, device_name: str) -> dict[str, Any]:
    try:
        import lpips
        from torchmetrics.image.fid import FrechetInceptionDistance
    except ImportError as exc:
        raise RuntimeError("Install training/requirements.txt to use the quality gate (LPIPS and torchmetrics image extras are required).") from exc

    device = torch.device(device_name if device_name != "auto" else ("cuda" if torch.cuda.is_available() else "cpu"))
    rows = _load_manifest(manifest.resolve())
    train_paths = collect_split_images(data_yaml.resolve(), split="train")
    real_domains: dict[str, list[Path]] = {"low": [], "normal": [], "high": []}
    for image_path in train_paths:
        real_domains[classify_brightness(compute_mean_brightness(image_path))].append(image_path)

    lpips_model = lpips.LPIPS(net="alex").to(device).eval()
    scored: list[dict[str, Any]] = []
    fid_by_target: dict[str, float | None] = {}
    for target in sorted({row["target"] for row in rows}):
        group = [row for row in rows if row["target"] == target]
        real = real_domains.get(target, [])
        if len(group) < 2 or len(real) < 2:
            fid_by_target[target] = None
            continue
        fid = FrechetInceptionDistance(feature=2048, normalize=False).to(device)
        for row in group:
            fid.update(_tensor_image(Path(row["generated"]), 299, device), real=False)
        # FID reference images come exclusively from the dataset train split.
        for path in real:
            fid.update(_tensor_image(path, 299, device), real=True)
        fid_by_target[target] = float(fid.compute().item())

    for row in rows:
        generated, source = Path(row["generated"]), Path(row["source"])
        source_t = _tensor_image(source, 256, device).float().div(127.5).sub(1)
        generated_t = _tensor_image(generated, 256, device).float().div(127.5).sub(1)
        with torch.inference_mode():
            lpips_score = float(lpips_model(source_t, generated_t).mean().item())
        ssim_score = _ssim(source, generated)
        fid_score = fid_by_target.get(row["target"])
        reasons = []
        if ssim_score < min_ssim:
            reasons.append("ssim_below_minimum")
        if lpips_score > max_lpips:
            reasons.append("lpips_above_maximum")
        if fid_score is None:
            reasons.append("fid_unavailable_need_two_generated_and_two_real_train_images")
        elif fid_score > max_fid:
            reasons.append("target_domain_fid_above_maximum")
        accepted = not reasons
        destination_dir = output / ("accepted" if accepted else "rejected") / row["target"]
        destination_dir.mkdir(parents=True, exist_ok=True)
        image_destination = destination_dir / generated.name
        shutil.copy2(generated, image_destination)
        label_destination = None
        if row.get("label") and Path(row["label"]).is_file():
            label_destination = destination_dir / (generated.stem + ".txt")
            shutil.copy2(row["label"], label_destination)
        scored.append({
            "source": str(source), "generated": str(generated), "output": str(image_destination),
            "target": row["target"], "ssim": round(ssim_score, 6), "lpips": round(lpips_score, 6),
            "fid": round(fid_score, 6) if fid_score is not None else None,
            "accepted": accepted, "rejection_reasons": reasons,
        })

    report = {
        "data_yaml": str(data_yaml.resolve()), "source_split": "train", "fid_by_target": fid_by_target,
        "thresholds": {"min_ssim": min_ssim, "max_lpips": max_lpips, "max_fid": max_fid},
        "accepted": sum(item["accepted"] for item in scored), "rejected": sum(not item["accepted"] for item in scored),
        "items": scored,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Roboflow data.yaml; only its train split is read")
    parser.add_argument("--manifest", type=Path, required=True, help="manifest.jsonl emitted by train_cyclegan.py")
    parser.add_argument("--output", type=Path, required=True, help="destination for accepted/rejected images and report")
    parser.add_argument("--min-ssim", type=float, default=0.25)
    parser.add_argument("--max-lpips", type=float, default=0.8)
    parser.add_argument("--max-fid", type=float, default=250.0)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    if not 0 <= args.min_ssim <= 1 or args.max_lpips < 0 or args.max_fid < 0:
        parser.error("thresholds must be nonnegative and min-ssim must be between 0 and 1")
    report = run_gate(args.data, args.manifest, args.output, args.min_ssim, args.max_lpips, args.max_fid, args.device)
    print(f"Quality gate: accepted={report['accepted']} rejected={report['rejected']}; report={args.output / 'quality_report.json'}")


if __name__ == "__main__":
    main()
