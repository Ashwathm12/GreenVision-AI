# Model Weights

Place your Green Vision AI-trained checkpoints here:

- `baseline.pt` - Baseline pest detector.
- `gan.pt` - GAN-augmented pest detector.
- `beetle.pt` - Optional custom beetle detector that overrides the public beetle fallback.

Model names and weight paths are configured in `config.yaml`. The backend loads models once at startup, so restart it after replacing checkpoints.

The web detector runs an ensemble of the distinct configured checkpoints, including the single-class beetle detector and the broader pest detector. If `beetle.pt` is absent, Green Vision AI loads a pinned YOLOv8 checkpoint and verifies its SHA-256. Its class is `beetle`; it does not identify exact species or detect every kind of pest.

The `baseline` and `gan` slots load your own weights when present. Otherwise they fall back to the 102-class IP102 YOLO11 pest checkpoint, also checksum-verified. When both slots resolve to the same file, the automatic ensemble runs that file once. These public fallback models are not substitutes for models trained and validated on your own target crops and field images.

Sources: [public beetle checkpoint and model card](https://huggingface.co/Murasan/beetle-detection-yolov8) (AGPL-3.0 model; CC BY 4.0 dataset attribution stated by the publisher), [IP102 YOLO11 checkpoint](https://huggingface.co/underdogquality/yolo11s-pest-detection).
