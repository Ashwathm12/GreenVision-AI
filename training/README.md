# Green Vision AI Training & Lighting-Split Evaluation

Train YOLO11 models on a Roboflow-format dataset across **3 random seeds** (`42`, `123`, `456`), evaluate **mAP50**, **mAP50-95**, **precision**, and **recall** broken down by image lighting condition (**low**, **normal**, **high** based on mean grayscale brightness), and log every run + mean/std summary to **MLflow**.

---

## Folder Contents

- `lighting_utils.py` — Roboflow `data.yaml` path resolver (`../valid/images` safe), grayscale mean brightness calculation, and `low` (`< 85`), `normal` (`85–170`), `high` (`> 170`) partitioning
- `evaluate.py` — Standalone lighting-split evaluation script (`mAP50`, `mAP50-95`, `precision`, `recall`)
- `train.py` — 3-seed training + evaluation + nested MLflow tracking + optional weight promotion to `models/`
- `requirements.txt` — Python dependencies (`ultralytics`, `mlflow`, etc.)
- `tests/test_training.py` — Unit tests for brightness splitting, evaluation, 3-seed aggregation, and MLflow logging

---

## Setup

From the repository root:

```bash
pip install -r training/requirements.txt
```

*(If you already created `backend/.venv`, you can reuse it and just run `pip install -r training/requirements.txt`.)*

---

## Roboflow Dataset Format

Export your dataset from Roboflow in **YOLOv11** format:

```text
dataset/
├── data.yaml
├── train/
│   ├── images/
│   └── labels/
├── valid/
│   ├── images/
│   └── labels/
└── test/        # optional (recommended for final evaluation)
    ├── images/
    └── labels/
```

---

## Controlled E1-E4 Research Experiments

The paper matrix uses the same YOLO11 starting checkpoint, seeds, validation split, and held-out **real** test images for every experiment:

| Experiment | Training images |
|---|---|
| E1 | Original training split |
| E2 | Original + conventional brightness variants |
| E3 | Original + quality-gate-accepted GAN lighting variants |
| E4 | Original + conventional brightness + accepted GAN variants |

Only images from `train` are changed or augmented. The script checks that train, validation, and test image paths are disjoint; validation and test stay real and unchanged. It requires a `test` split by default. Use `--eval-split val` only for development runs when no test split exists.

First generate CycleGAN lighting variants from the training split and run the quality gate as described below. Then create the experiment datasets and inspect their image counts without training:

```bash
python -m training.experiment_matrix \
  --data path/to/dataset/data.yaml \
  --gan-quality training/runs/cyclegan/quality \
  --output training/runs/illumination_experiments \
  --model yolo11n.pt --brightness-factors 0.5 1.5 \
  --eval-split test --prepare-only
```

Run all four experiments across the default seeds (`42`, `123`, `456`):

```bash
python -m training.experiment_matrix \
  --data path/to/dataset/data.yaml \
  --gan-quality training/runs/cyclegan/quality \
  --output training/runs/illumination_experiments \
  --model yolo11n.pt --epochs 50 --imgsz 640 --batch 16 \
  --eval-split test --device 0
```

This runs 12 YOLO training jobs. Checkpoints are selected using validation data; the real test split is scored after training is complete. `paper_results.json` and `paper_results.md` include mean/std over seeds, mAP50, mAP50-95, precision, recall, AP for small objects, and performance under low/normal/high real lighting. Small-object AP uses ground-truth box area below 32×32 pixels. MLflow records training and final test metrics. Do not use GAN-generated images in validation or test.

## Train 3 Seeds with MLflow Logging

Run from the **repository root**:

### Baseline model
```bash
python -m training.train \
  --data path/to/dataset/data.yaml \
  --model yolo11n.pt \
  --variant baseline \
  --epochs 50 \
  --imgsz 640 \
  --promote-to models/baseline.pt
```

### GAN-augmented dataset/model
```bash
python -m training.train \
  --data path/to/gan_dataset/data.yaml \
  --model yolo11n.pt \
  --variant gan \
  --epochs 50 \
  --imgsz 640 \
  --promote-to models/gan.pt
```

By default, this runs **3 seeds (`42 123 456`)**, logs each seed as a nested MLflow child run, logs aggregated `mean` and `std` across seeds to the parent run, and copies the best seed's `best.pt` to `models/baseline.pt` or `models/gan.pt`.

### View MLflow Dashboard

```bash
mlflow ui --backend-store-uri training/mlruns
```

Open `http://127.0.0.1:5000` to compare `baseline` vs `gan` across `all`, `low`, `normal`, and `high` lighting splits.

---

## Standalone Lighting-Split Evaluation

Evaluate any `.pt` checkpoint on `val` or `test`:

```bash
python -m training.evaluate \
  --weights models/gan.pt \
  --data path/to/dataset/data.yaml \
  --split test \
  --output-json training/runs/eval_gan.json
```

---

## GAN Lighting Augmentation (Training Split Only)

`train_cyclegan.py` groups images from the Roboflow **train** split by mean brightness, trains separate unpaired CycleGANs for normal-to-low and normal-to-high translation, and generates augmented images only from normal-light training images. It never reads validation or test images. The manifest maps each generated image to its source and copied YOLO label.

```bash
python -m training.train_cyclegan \
  --data path/to/dataset/data.yaml \
  --output training/runs/cyclegan \
  --targets low high \
  --epochs 100 --imgsz 256 --batch-size 1
```

Checkpoints are saved as `normal_to_low.pt` and `normal_to_high.pt`. Images are under `generated/train/{low,high}/`, with labels under `generated/train/labels/`.

Run the quality gate to score SSIM and LPIPS against each source image and FID against real images in the corresponding lighting bucket from the **train split**. A target domain needs at least two generated and two real images; otherwise its images are rejected because FID is unavailable.

```bash
python -m training.quality_gate \
  --data path/to/dataset/data.yaml \
  --manifest training/runs/cyclegan/generated/train/manifest.jsonl \
  --output training/runs/cyclegan/quality \
  --min-ssim 0.25 --max-lpips 0.8 --max-fid 250
```

Accepted/rejected images and labels plus `quality_report.json` are written to the output directory. Defaults are starting thresholds and should be tuned for the dataset before adding accepted images to detector training.

### Public Smoke-Test Sample

For a small local run, `prepare_smoke_dataset.py` downloads a few records from the [Project-AgML tea pest detection dataset](https://huggingface.co/datasets/Project-AgML/tea_leaf_disease_pest_detection), published under CC BY 4.0. It reads only the source train split, converts boxes to YOLO labels, and records attribution in `ATTRIBUTION.txt`. If the sample does not naturally cover all brightness bands, it fills missing bands with exposure-adjusted copies of train images; this is for pipeline smoke checks, not scientific evaluation.

```bash
python -m training.prepare_smoke_dataset --per-bucket 3
python -m training.train_cyclegan --data training/sample_data/tea_pest_smoke/data.yaml --output training/runs/cyclegan-smoke --targets low high --epochs 1 --imgsz 64 --batch-size 1 --device cpu
python -m training.quality_gate --data training/sample_data/tea_pest_smoke/data.yaml --manifest training/runs/cyclegan-smoke/generated/train/manifest.jsonl --output training/runs/cyclegan-smoke/quality --device cpu
```

Downloaded sample images and smoke-run artifacts are excluded from version control.

## Running Training Tests

```bash
pytest training/tests -v
```
