from __future__ import annotations

import json
import os
from pathlib import Path

from app_lab_compat import App, Bridge, Monitor
from thumbnail_classifier import classify_thumbnail
from xiao_camera_transport import CameraTransportError, XiaoCameraTransport


APP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("SMART_TOILET_DATA_DIR", APP_DIR / "data"))
CAPTURE_DIR = DATA_DIR / "captures"
SAVE_DEBUG_CAPTURES = os.environ.get("SMART_TOILET_SAVE_DEBUG", "1") != "0"
CAMERA_PORT = os.environ.get("SMART_TOILET_CAMERA_PORT")

CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
transport = XiaoCameraTransport(port=CAMERA_PORT)


def _write_pgm(path: Path, pixels: bytes, width: int, height: int) -> None:
    with path.open("wb") as handle:
        handle.write(f"P5\n{width} {height}\n255\n".encode("ascii"))
        handle.write(pixels)


def _save_debug_artifacts(event_id: int, pixels: bytes, width: int, height: int, result) -> None:
    if not SAVE_DEBUG_CAPTURES:
        return

    image_path = CAPTURE_DIR / f"event_{event_id:05d}.pgm"
    metadata_path = CAPTURE_DIR / f"event_{event_id:05d}.json"
    _write_pgm(image_path, pixels, width, height)
    with metadata_path.open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "event_id": event_id,
                "bristol_class": result.bristol_class,
                "confidence": result.confidence,
                "valid": result.valid,
                "recognition": result.recognition,
                "features": result.features.__dict__,
            },
            handle,
            indent=2,
        )


def capture_and_classify(event_id: int) -> str:
    try:
        capture = transport.capture_thumbnail(int(event_id))
        result = classify_thumbnail(capture.pixels, capture.width, capture.height)
        _save_debug_artifacts(capture.event_id, capture.pixels, capture.width, capture.height, result)
        Monitor.println(
            f"event={capture.event_id} class={result.bristol_class} confidence={result.confidence} "
            f"recognition={result.recognition} features={result.features}"
        )
        if result.valid:
            return f"OK,{result.bristol_class},{result.confidence}"
        return f"UNKNOWN,0,{result.confidence}"
    except CameraTransportError as exc:
        Monitor.println(f"camera_error={exc}")
        return f"FAIL,{str(exc).replace(',', ';')}"
    except Exception as exc:  # pragma: no cover - defensive for App Lab runtime
        Monitor.println(f"classifier_error={exc}")
        return f"FAIL,{str(exc).replace(',', ';')}"


def ping_camera() -> str:
    try:
        return transport.ping()
    except Exception as exc:  # pragma: no cover - defensive for App Lab runtime
        return f"FAIL,{str(exc).replace(',', ';')}"


Bridge.provide("capture_and_classify", capture_and_classify)
Bridge.provide("ping_camera", ping_camera)
App.run()
