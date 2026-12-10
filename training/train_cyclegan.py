"""Train unpaired normal-to-low/high-light CycleGAN generators from train images only."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path
from typing import Iterable

import numpy as np
import torch
from PIL import Image, ImageOps
from torch import nn
from torch.utils.data import DataLoader, Dataset

from training.lighting_utils import classify_brightness, collect_split_images, compute_mean_brightness


class ImageDomain(Dataset):
    def __init__(self, paths: list[Path], image_size: int) -> None:
        self.paths = paths
        self.image_size = image_size

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, index: int) -> torch.Tensor:
        with Image.open(self.paths[index]) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
            image, _ = _letterbox(image, self.image_size)
            array = np.asarray(image, dtype=np.float32) / 127.5 - 1.0
        return torch.from_numpy(array).permute(2, 0, 1)


def _letterbox(image: Image.Image, size: int) -> tuple[Image.Image, tuple[int, int, int, int]]:
    scale = min(size / image.width, size / image.height)
    width, height = max(1, round(image.width * scale)), max(1, round(image.height * scale))
    resized = image.resize((width, height), Image.Resampling.BICUBIC)
    left, top = (size - width) // 2, (size - height) // 2
    canvas = Image.new("RGB", (size, size), (0, 0, 0))
    canvas.paste(resized, (left, top))
    return canvas, (left, top, left + width, top + height)


class ResidualBlock(nn.Module):
    def __init__(self, channels: int) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.ReflectionPad2d(1), nn.Conv2d(channels, channels, 3), nn.InstanceNorm2d(channels), nn.ReLU(True),
            nn.ReflectionPad2d(1), nn.Conv2d(channels, channels, 3), nn.InstanceNorm2d(channels),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.layers(x)


class Generator(nn.Module):
    def __init__(self, base: int = 32, residual_blocks: int = 6) -> None:
        super().__init__()
        layers: list[nn.Module] = [nn.ReflectionPad2d(3), nn.Conv2d(3, base, 7), nn.InstanceNorm2d(base), nn.ReLU(True)]
        channels = base
        for _ in range(2):
            layers += [nn.Conv2d(channels, channels * 2, 3, stride=2, padding=1), nn.InstanceNorm2d(channels * 2), nn.ReLU(True)]
            channels *= 2
        layers += [ResidualBlock(channels) for _ in range(residual_blocks)]
        for _ in range(2):
            layers += [nn.ConvTranspose2d(channels, channels // 2, 3, stride=2, padding=1, output_padding=1), nn.InstanceNorm2d(channels // 2), nn.ReLU(True)]
            channels //= 2
        layers += [nn.ReflectionPad2d(3), nn.Conv2d(channels, 3, 7), nn.Tanh()]
        self.layers = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


class Discriminator(nn.Module):
    def __init__(self, base: int = 64) -> None:
        super().__init__()
        layers: list[nn.Module] = [nn.Conv2d(3, base, 4, stride=2, padding=1), nn.LeakyReLU(0.2, True)]
        channels = base
        for multiplier, stride in ((2, 2), (4, 2), (8, 1)):
            layers += [nn.Conv2d(channels, base * multiplier, 4, stride=stride, padding=1), nn.InstanceNorm2d(base * multiplier), nn.LeakyReLU(0.2, True)]
            channels = base * multiplier
        layers += [nn.Conv2d(channels, 1, 4, padding=1)]
        self.layers = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


def _train_direction(
    normal_paths: list[Path], target_paths: list[Path], output_dir: Path, target: str,
    epochs: int, image_size: int, batch_size: int, device: torch.device, seed: int,
) -> Path:
    if not normal_paths or not target_paths:
        raise ValueError(f"Training split needs both normal and {target}-light images; found {len(normal_paths)} and {len(target_paths)}")
    torch.manual_seed(seed)
    random.seed(seed)
    loader_a = DataLoader(ImageDomain(normal_paths, image_size), batch_size=batch_size, shuffle=True, drop_last=True, num_workers=0)
    loader_b = DataLoader(ImageDomain(target_paths, image_size), batch_size=batch_size, shuffle=True, drop_last=True, num_workers=0)
    if len(loader_a) == 0 or len(loader_b) == 0:
        raise ValueError("Each lighting domain must have at least one full batch; reduce --batch-size.")

    g_ab, g_ba = Generator().to(device), Generator().to(device)
    d_a, d_b = Discriminator().to(device), Discriminator().to(device)
    opt_g = torch.optim.Adam(list(g_ab.parameters()) + list(g_ba.parameters()), lr=0.0002, betas=(0.5, 0.999))
    opt_d = torch.optim.Adam(list(d_a.parameters()) + list(d_b.parameters()), lr=0.0002, betas=(0.5, 0.999))
    adversarial, cycle = nn.MSELoss(), nn.L1Loss()

    for epoch in range(epochs):
        g_ab.train(); g_ba.train(); d_a.train(); d_b.train()
        iter_b = iter(loader_b)
        for real_a in loader_a:
            try:
                real_b = next(iter_b)
            except StopIteration:
                iter_b = iter(loader_b)
                real_b = next(iter_b)
            real_a, real_b = real_a.to(device), real_b.to(device)
            valid_a = torch.ones_like(d_a(real_a))
            valid_b = torch.ones_like(d_b(real_b))
            fake_b, fake_a = g_ab(real_a), g_ba(real_b)
            loss_g = adversarial(d_b(fake_b), valid_b) + adversarial(d_a(fake_a), valid_a)
            loss_g += 10.0 * (cycle(g_ba(fake_b), real_a) + cycle(g_ab(fake_a), real_b))
            opt_g.zero_grad(set_to_none=True); loss_g.backward(); opt_g.step()

            loss_da = 0.5 * (adversarial(d_a(real_a), valid_a) + adversarial(d_a(fake_a.detach()), torch.zeros_like(valid_a)))
            loss_db = 0.5 * (adversarial(d_b(real_b), valid_b) + adversarial(d_b(fake_b.detach()), torch.zeros_like(valid_b)))
            opt_d.zero_grad(set_to_none=True); (loss_da + loss_db).backward(); opt_d.step()
        print(f"{target}: epoch {epoch + 1}/{epochs} generator_loss={loss_g.item():.4f}")

    output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = output_dir / f"normal_to_{target}.pt"
    torch.save({"generator": g_ab.cpu().state_dict(), "image_size": image_size, "target": target, "seed": seed}, checkpoint)
    g_ab.eval().to(device)
    generated_dir = output_dir / "generated" / "train" / target
    label_dir = output_dir / "generated" / "train" / "labels"
    manifest_path = output_dir / "generated" / "train" / "manifest.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_rows = []
    for path in normal_paths:
        with Image.open(path) as opened:
            original = ImageOps.exif_transpose(opened).convert("RGB")
            source, crop = _letterbox(original, image_size)
            tensor = torch.from_numpy(np.asarray(source, dtype=np.float32) / 127.5 - 1.0).permute(2, 0, 1).unsqueeze(0).to(device)
            with torch.inference_mode():
                transformed = g_ab(tensor)[0]
        generated_path = generated_dir / f"{path.stem}_{target}.png"
        array = transformed.detach().cpu().clamp(-1, 1).add(1).mul(127.5).byte().permute(1, 2, 0).numpy()
        translated = Image.fromarray(array).crop(crop).resize(original.size, Image.Resampling.BICUBIC)
        generated_path.parent.mkdir(parents=True, exist_ok=True)
        translated.save(generated_path)
        label = path.parent.parent / "labels" / f"{path.stem}.txt"
        generated_label = None
        if label.exists():
            label_dir.mkdir(parents=True, exist_ok=True)
            generated_label = label_dir / f"{path.stem}_{target}.txt"
            shutil.copy2(label, generated_label)
        manifest_rows.append({"source": str(path.resolve()), "generated": str(generated_path.resolve()), "label": str(generated_label.resolve()) if generated_label else None, "target": target})
    with manifest_path.open("a", encoding="utf-8") as manifest:
        for row in manifest_rows:
            manifest.write(json.dumps(row) + "\n")
    return checkpoint


def train(data_yaml: Path, output_dir: Path, targets: Iterable[str], epochs: int, image_size: int, batch_size: int, device_name: str, seed: int) -> None:
    # Deliberately collect only train. Validation/test paths are never read by this script.
    train_paths = collect_split_images(data_yaml.resolve(), split="train")
    domains = {"low": [], "normal": [], "high": []}
    for path in train_paths:
        domains[classify_brightness(compute_mean_brightness(path))].append(path)
    manifest = output_dir / "generated" / "train" / "manifest.jsonl"
    if manifest.exists():
        manifest.unlink()
    device = torch.device(device_name if device_name != "auto" else ("cuda" if torch.cuda.is_available() else "cpu"))
    print(f"Training split only: {len(train_paths)} images; normal={len(domains['normal'])}, low={len(domains['low'])}, high={len(domains['high'])}; device={device}")
    for target in targets:
        if target not in ("low", "high"):
            raise ValueError("Targets must be low and/or high")
        _train_direction(domains["normal"], domains[target], output_dir, target, epochs, image_size, batch_size, device, seed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Roboflow data.yaml; only its train split is used")
    parser.add_argument("--output", type=Path, default=Path("training/runs/cyclegan"))
    parser.add_argument("--targets", nargs="+", choices=("low", "high"), default=("low", "high"))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.epochs < 1 or args.imgsz < 64 or args.batch_size < 1:
        parser.error("epochs and batch-size must be positive; imgsz must be at least 64")
    train(args.data, args.output, args.targets, args.epochs, args.imgsz, args.batch_size, args.device, args.seed)


if __name__ == "__main__":
    main()
