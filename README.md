---
title: Green Vision AI
emoji: 🌱
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# Green Vision AI

**Illumination-Robust Agricultural Pest Detection using YOLO11**

Green Vision AI is a full-stack web application built with **FastAPI + Ultralytics YOLO11** on the backend and **React + Vite + Tailwind CSS** on the frontend.

---

## Project Structure

```text
pest dect/
├── docker-compose.yml          # One-command run for backend + frontend
├── README.md
├── models/
│   ├── config.yaml             # Model registry & fallback settings
│   └── README.md               # Instructions for swapping weights
├── training/                   # YOLO11 training, lighting-split eval & MLflow tracking
│   ├── train.py                # 3-seed sweep + MLflow logger
│   ├── evaluate.py             # mAP50, mAP50-95, P/R split by low/normal/high brightness
│   └── lighting_utils.py       # Roboflow data.yaml & brightness partitioning
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py             # FastAPI app, CORS, startup model loading
│   │   ├── config.py           # Settings & YAML model config loader
│   │   ├── schemas.py          # Pydantic schemas
│   │   ├── routers/
│   │   │   └── predict.py      # /health, /models, /predict endpoints
│   │   └── services/
│   │       └── detector.py     # Image preprocessing, lighting check, multi-model inference
│   └── tests/
│       └── test_predict.py     # Pytest tests for /predict
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── index.html
    ├── vite.config.js
    ├── tailwind.config.js
    └── src/
        ├── App.jsx
        ├── api/client.js
        └── components/
            ├── CameraCapture.jsx
            ├── CompareView.jsx
            ├── ControlsPanel.jsx
            ├── Header.jsx
            ├── ImageUpload.jsx
            └── ResultsPanel.jsx
```

---

## Quick Start

### Run everything locally with one command (Windows)

From the project folder, run:

```powershell
py run.py
```

The launcher creates `backend/.venv` and installs backend requirements on first run, then starts FastAPI and Vite together. It uses npm when available and falls back to Deno. With Node/npm, open `https://localhost:5173`; with Deno fallback, open `http://localhost:5173`. The API docs are at `http://localhost:8000/docs`. Press **Ctrl+C** in the same terminal to stop both services. On first startup, it downloads and verifies the default beetle detector and the IP102 fallback if those weights are absent.

Install Python 3.11 or later and either Node.js 20+ (npm) or Deno 2+ before running the launcher. Node/npm is recommended for HTTPS and mobile camera access; Deno fallback serves HTTP, which still permits camera access on localhost. If Vite shows a self-signed certificate warning, accept it for local development.

### Accounts and password recovery

Green Vision AI supports account creation with a username, email address, and password, followed by sign-in and sign-out. Accounts, scan history, and feedback are stored in SQLite at `backend/lumipest_users.sqlite3` by default; set `LUMIPEST_AUTH_DB` to choose a persistent database location. Docker Compose mounts `./data` for this database. For Hugging Face Spaces, enable persistent storage mounted at `/data`. Passwords are salted and hashed. Set `LUMIPEST_AUTH_SECRET` to a long, private random value before deployment; the development fallback is not suitable for production.

Password recovery sends a single-use link that expires after 30 minutes. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, `SMTP_USER`, `SMTP_PASSWORD`, and `FRONTEND_URL` for delivery. During local development without SMTP, the reset link is printed in the backend terminal. Production mode (`APP_ENV=production`) requires SMTP configuration.

### Option 1: Docker Compose (Recommended)

```bash
docker compose up --build
```

- Frontend (HTTPS for desktop & mobile camera): `https://localhost:5173`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

### Option 2: Local Development

**Backend:**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend (HTTPS enabled by default for mobile camera access):**

```bash
cd frontend
npm install
npm run dev
```

*(Or run `npm run dev:http` for plain HTTP on `localhost` only.)*

### Mobile Camera Testing over HTTPS

Browsers require HTTPS for `navigator.mediaDevices.getUserMedia` on non-localhost origins:

1. Start the backend and frontend (`npm run dev` or `docker compose up --build`).
2. Vite automatically serves **HTTPS** on `0.0.0.0:5173` (using `@vitejs/plugin-basic-ssl` or custom certs in `frontend/certs/cert.pem` and `frontend/certs/key.pem` if present) and proxies `/api/*` requests directly to FastAPI so there are no mixed-content or CORS errors.
3. On your phone (on the same Wi-Fi), open `https://<your-computer-lan-ip>:5173`, accept the self-signed certificate prompt (or install a local `mkcert` CA), switch to the **Camera** tab, and use **Switch Camera** to toggle between rear (`environment`) and front (`user`) cameras.

---

## Swapping in Your Trained Model Weights

1. Place your trained YOLO11 `.pt` files in the `models/` directory:
   - `models/baseline.pt`
   - `models/gan.pt`
   - `models/beetle.pt` (optional custom replacement for the default beetle detector)
2. Edit `models/config.yaml` if you want to change file names, display labels, or descriptions:
   ```yaml
   default_model: beetle
   fallback_to_pretrained: true
   pretrained_placeholder: pest_yolo11s.pt

   models:
     baseline:
       label: "Baseline YOLO11"
       weights_path: "baseline.pt"
     gan:
       label: "GAN-Augmented YOLO11"
       weights_path: "gan.pt"
   ```
3. Restart the backend (models are loaded once at startup). The default `beetle` option uses a public single-class beetle/larva model (YOLOv8) unless `models/beetle.pt` exists. The `baseline` and `gan` slots use your own checkpoints when present; otherwise they use the 102-class IP102 YOLO11 fallback. Neither public fallback is a universal pest identifier; validate and train on your target pest species for dependable class-specific results.

---

## API Documentation

## ONNX Export and Speed Benchmark

Install the training tools first (`pip install -r training/requirements.txt`). Export trained detector checkpoints (or the IP102 fallback if you want to benchmark it):

```bash
python -m training.export_onnx models/baseline.pt models/gan.pt --output-dir models/onnx --imgsz 640
```

Benchmark PyTorch and ONNX models on the same image. The report includes mean, median, p95, min/max latency and throughput after warmup. Latency measures the full Ultralytics `predict` call on the selected device.

```bash
python -m training.benchmark models/baseline.pt models/onnx/baseline.onnx \
  --source path/to/field-image.jpg --imgsz 640 --device cpu \
  --warmup 5 --repeats 30 --output-json training/runs/speed.json
```

## Hugging Face Spaces Deployment

The repository root includes the Docker SDK Space metadata and a root `Dockerfile`. Create a Docker Space from this repository; Spaces builds the React frontend and FastAPI backend into one container and listens on port `7860`. The UI and API are served from the same origin (`/api/*` routes are available for the built frontend).

Add trained `baseline.pt`, `gan.pt`, or `beetle.pt` weights to `models/` in the Space repository using Git LFS, or attach persistent storage and set `MODELS_DIR` and `MODEL_CONFIG_PATH` in Space variables. The weights are excluded by `.gitignore`; add them explicitly if using Git LFS. Without custom weights, the default beetle detector and IP102 fallback are downloaded and checksum-verified on startup. For private weight storage, use an access token stored as a Space Secret and a startup download step; never commit tokens.

Space settings are in the README front matter (`sdk: docker`, `app_port: 7860`). API documentation remains available at `/docs`.

### `GET /health`
Returns server status and loaded models.

### `GET /models`
Returns configured models, display labels, and whether each is running custom weights or a public fallback.

### `POST /predict`
Run pest detection on an uploaded image.

- **Form fields (`multipart/form-data`):**
  - `file` (required): Image file (JPEG, PNG, WebP, BMP)
  - `model` (optional, default `"beetle"`): Model key from `models/config.yaml` (`beetle`, `baseline`, or `gan`)
  - `conf` (optional, default `0.05`): Confidence threshold between `0.01` and `0.95`
- **Response (`application/json`):**
  ```json
  {
    "model": "beetle",
    "model_label": "Beetle & Larva Detector",
    "using_placeholder": true,
    "fallback_description": "Public single-class beetle model; does not identify exact species or other pest classes.",
    "annotated_image": "<base64-encoded PNG>",
    "detections": [
      {
        "class_name": "beetle",
        "confidence": 0.8732,
        "box": [120.4, 45.1, 310.8, 220.6]
      }
    ],
    "pest_count": 1,
    "inference_ms": 42.15,
    "lighting_label": "normal",
    "mean_brightness": 124.6,
    "image_width": 640,
    "image_height": 480
  }
  ```

### `POST /compare`
Run both **Baseline** and **GAN-Augmented** models on the same image and return side-by-side results with count and confidence diffs.

- **Form fields (`multipart/form-data`):**
  - `file` (required): Image file (JPEG, PNG, WebP, BMP)
  - `conf` (optional, default `0.05`): Confidence threshold between `0.01` and `0.95`
  - `baseline_model` (optional, default `"baseline"`)
  - `gan_model` (optional, default `"gan"`)
- **Response (`application/json`):** Returns shared `lighting_label`, `mean_brightness`, `image_width`, `image_height`, full `baseline` and `gan` `PredictResponse` objects, plus `summary` (`baseline_count`, `gan_count`, `count_diff`, `baseline_avg_conf`, `gan_avg_conf`, `avg_conf_diff`, `class_breakdown`).

---

## Running Tests

```bash
cd backend
pytest

# Training & lighting-split evaluation tests (from repo root)
pytest training/tests
```

See [training/README.md](training/README.md) for instructions on training YOLO11 on a Roboflow dataset across 3 seeds with MLflow tracking.
