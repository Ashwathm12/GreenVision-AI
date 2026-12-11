"""Pinned public detector weights used when project-trained weights are absent."""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import tempfile
import urllib.request
from pathlib import Path

logger = logging.getLogger("green-vision-ai.model_assets")

# YOLO11s detector fine-tuned for the 102-class IP102 agricultural pest dataset.
PEST_MODEL_URL = (
    "https://huggingface.co/underdogquality/yolo11s-pest-detection/resolve/"
    "5df3fa4288f98da5a06b81a3e829da77e482d693/best.pt"
)
PEST_MODEL_SHA256 = "810f0df179aec54f5d9762a11df4a147ff87ef79ca46649151914eeed260237f"
PEST_MODEL_FILENAME = "pest_yolo11s.pt"
BEETLE_MODEL_FILENAME = "beetle_yolov8.pt"
BEETLE_MODEL_URL = (
    "https://huggingface.co/Murasan/beetle-detection-yolov8/resolve/"
    "09f390e9fb7fbf6e85db344a2cd5afb3c7be1795/best.pt"
)
BEETLE_MODEL_SHA256 = "91cec6142a7e08ecf632bdb8990f669df46c7b78c54fa1ba822c512d0a89c976"


def ensure_pest_model(destination: Path) -> Path:
    """Download the pinned fallback once and verify its published SHA-256."""
    return _ensure_remote_model(destination, PEST_MODEL_URL, PEST_MODEL_SHA256)


def ensure_beetle_model(destination: Path) -> Path:
    """Download and verify the pinned public single-class beetle checkpoint."""
    return _ensure_remote_model(destination, BEETLE_MODEL_URL, BEETLE_MODEL_SHA256)


def _ensure_remote_model(destination: Path, url: str, expected_sha256: str) -> Path:
    destination = destination.expanduser().resolve()
    if destination.is_file():
        if _sha256(destination) == expected_sha256:
            return destination
        raise RuntimeError(f"Model checksum mismatch for {destination}; remove it and download again.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix="green-vision-ai-model-", suffix=".download", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Green Vision AI/1.0"})
        digest = hashlib.sha256()
        with os.fdopen(fd, "wb") as output, urllib.request.urlopen(request, timeout=60) as response:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise RuntimeError("Downloaded model failed SHA-256 verification; refusing to load it.")
        temporary.replace(destination)
        logger.info("Verified model weights saved to %s", destination)
        return destination
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Download the pinned Green Vision AI pest-detector fallback.")
    parser.add_argument("--output", type=Path, default=Path("models") / PEST_MODEL_FILENAME)
    args = parser.parse_args()
    print(ensure_pest_model(args.output))


if __name__ == "__main__":
    main()
