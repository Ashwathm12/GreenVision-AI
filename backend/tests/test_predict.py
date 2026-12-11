"""Pytest tests for Green Vision AI /predict, /models, and /health endpoints."""

from __future__ import annotations

import base64
import io
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import ModelEntryConfig, ModelsConfig
from app.main import create_app
from app.services.detector import DetectorService, LoadedModel


class _FakeBoxes:
    def __init__(self, detections: list[tuple[list[float], float, float]]) -> None:
        self.xyxy = np.array([d[0] for d in detections], dtype=np.float32)
        self.conf = np.array([d[1] for d in detections], dtype=np.float32)
        self.cls = np.array([d[2] for d in detections], dtype=np.float32)

    def __len__(self) -> int:
        return len(self.conf)


class _FakeResult:
    def __init__(
        self,
        image_np: np.ndarray,
        detections: list[tuple[list[float], float, float]] | None = None,
    ) -> None:
        self._image_np = image_np
        self.names = {0: "aphid", 1: "beetle"}
        self.boxes = (
            _FakeBoxes(detections)
            if detections
            else _FakeBoxes([([10.0, 20.0, 110.0, 140.0], 0.88, 0.0)])
        )

    def plot(self) -> np.ndarray:
        # Return BGR array matching Ultralytics Result.plot()
        return self._image_np[:, :, ::-1].copy()


class _FakeYOLO:
    def __init__(self, detections: list[tuple[list[float], float, float]] | None = None) -> None:
        self._detections = detections

    def predict(self, source: np.ndarray, conf: float = 0.25, imgsz: int = 640, verbose: bool = False):
        if conf > 0.95:
            empty_result = _FakeResult(source, self._detections)
            empty_result.boxes = None
            return [empty_result]
        return [_FakeResult(source, self._detections)]


class StubDetectorService(DetectorService):
    """DetectorService backed by an in-memory stub YOLO model for deterministic tests."""

    def load_all(self) -> None:
        self.models_config = ModelsConfig(
            default_model="baseline",
            fallback_to_pretrained=True,
            pretrained_placeholder="yolo11n.pt",
            models={
                "baseline": ModelEntryConfig(
                    key="baseline",
                    label="Baseline YOLO11",
                    description="Stub baseline",
                    weights_path="baseline.pt",
                ),
                "gan": ModelEntryConfig(
                    key="gan",
                    label="GAN-Augmented YOLO11",
                    description="Stub GAN",
                    weights_path="gan.pt",
                ),
            },
        )
        model_stubs = {
            "baseline": _FakeYOLO([([10.0, 20.0, 110.0, 140.0], 0.88, 0.0)]),
            "gan": _FakeYOLO(
                [
                    ([10.0, 20.0, 110.0, 140.0], 0.94, 0.0),
                    ([200.0, 100.0, 300.0, 220.0], 0.90, 1.0),
                ]
            ),
        }
        self.loaded_models = {
            key: LoadedModel(
                config=entry,
                model=model_stubs[key],
                resolved_weights=str(Path("yolo11n.pt")),
                using_placeholder=True,
            )
            for key, entry in self.models_config.models.items()
        }


@pytest.fixture()
def client():
    app = create_app(detector=StubDetectorService())
    with TestClient(app) as test_client:
        yield test_client


def _make_png_bytes(width: int, height: int, fill: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (width, height), color=fill)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_and_models(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert set(health.json()["loaded_models"]) == {"baseline", "gan"}

    models = client.get("/models")
    assert models.status_code == 200
    body = models.json()
    assert body["default_model"] == "baseline"
    assert len(body["models"]) == 2


def test_predict_resizes_to_640_and_returns_detections(client: TestClient) -> None:
    raw = _make_png_bytes(1280, 960, (128, 128, 128))
    res = client.post(
        "/predict",
        files={"file": ("field.png", raw, "image/png")},
        data={"model": "baseline", "conf": "0.25"},
    )
    assert res.status_code == 200
    payload = res.json()

    assert payload["model"] == "baseline"
    assert payload["image_width"] == 640
    assert payload["image_height"] == 480
    assert payload["lighting_label"] == "normal"
    assert payload["pest_count"] == 1
    assert len(payload["detections"]) == 1
    assert payload["detections"][0]["class_name"] == "aphid"
    assert payload["detections"][0]["confidence"] == pytest.approx(0.88, abs=1e-3)
    assert len(payload["detections"][0]["box"]) == 4
    assert payload["inference_ms"] >= 0.0

    decoded = base64.b64decode(payload["annotated_image"])
    with Image.open(io.BytesIO(decoded)) as out_img:
        assert out_img.size == (640, 480)


@pytest.mark.parametrize(
    ("rgb_fill", "expected_label"),
    [
        ((20, 20, 20), "low"),
        ((125, 125, 125), "normal"),
        ((235, 235, 235), "high"),
    ],
)
def test_predict_lighting_classification(
    client: TestClient, rgb_fill: tuple[int, int, int], expected_label: str
) -> None:
    raw = _make_png_bytes(640, 480, rgb_fill)
    res = client.post(
        "/predict",
        files={"file": ("sample.png", raw, "image/png")},
        data={"model": "gan", "conf": "0.25"},
    )
    assert res.status_code == 200
    assert res.json()["lighting_label"] == expected_label


def test_predict_rejects_invalid_and_empty_files(client: TestClient) -> None:
    invalid_res = client.post(
        "/predict",
        files={"file": ("not_an_image.txt", b"hello world", "text/plain")},
        data={"model": "baseline", "conf": "0.25"},
    )
    assert invalid_res.status_code == 400

    empty_res = client.post(
        "/predict",
        files={"file": ("empty.png", b"", "image/png")},
        data={"model": "baseline", "conf": "0.25"},
    )
    assert empty_res.status_code == 400


def test_predict_rejects_unknown_model_and_bad_conf(client: TestClient) -> None:
    raw = _make_png_bytes(320, 240, (120, 120, 120))
    bad_model = client.post(
        "/predict",
        files={"file": ("sample.png", raw, "image/png")},
        data={"model": "nonexistent", "conf": "0.25"},
    )
    assert bad_model.status_code == 400

    bad_conf = client.post(
        "/predict",
        files={"file": ("sample.png", raw, "image/png")},
        data={"model": "baseline", "conf": "1.5"},
    )
    assert bad_conf.status_code == 422


def test_compare_returns_both_models_and_summary(client: TestClient) -> None:
    raw = _make_png_bytes(1280, 960, (40, 40, 40))
    res = client.post(
        "/compare",
        files={"file": ("night_leaf.png", raw, "image/png")},
        data={"conf": "0.25"},
    )
    assert res.status_code == 200
    payload = res.json()

    assert payload["lighting_label"] == "low"
    assert payload["image_width"] == 640
    assert payload["image_height"] == 480

    assert payload["baseline"]["model"] == "baseline"
    assert payload["baseline"]["pest_count"] == 1
    assert payload["gan"]["model"] == "gan"
    assert payload["gan"]["pest_count"] == 2

    summary = payload["summary"]
    assert summary["baseline_count"] == 1
    assert summary["gan_count"] == 2
    assert summary["count_diff"] == 1
    assert summary["baseline_avg_conf"] == pytest.approx(0.88, abs=1e-4)
    assert summary["gan_avg_conf"] == pytest.approx(0.92, abs=1e-4)
    assert summary["avg_conf_diff"] == pytest.approx(0.04, abs=1e-4)

    by_class = {row["class_name"]: row for row in summary["class_breakdown"]}
    assert by_class["aphid"]["conf_diff"] == pytest.approx(0.06, abs=1e-4)
    assert by_class["beetle"]["baseline_count"] == 0
    assert by_class["beetle"]["gan_count"] == 1
    assert by_class["beetle"]["count_diff"] == 1


def test_compare_rejects_invalid_image_and_unknown_model(client: TestClient) -> None:
    invalid_res = client.post(
        "/compare",
        files={"file": ("bad.txt", b"not-an-image", "text/plain")},
        data={"conf": "0.25"},
    )
    assert invalid_res.status_code == 400

    raw = _make_png_bytes(320, 240, (120, 120, 120))
    bad_model = client.post(
        "/compare",
        files={"file": ("ok.png", raw, "image/png")},
        data={"conf": "0.25", "gan_model": "missing"},
    )
    assert bad_model.status_code == 400
