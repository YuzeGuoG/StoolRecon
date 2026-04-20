# Smart Toilet UNO Q App Lab Prototype

This repository now targets the architecture you asked for:

- `UNO Q` with `Arduino App Lab`
- `Python on the UNO Q Linux side` for image classification
- `UNO Q MCU sketch` for ultrasonic sensing, event gating, and pump control
- `XIAO ESP32-S3 Sense` as the camera node
- `Ultrasonic detector`, `LED`, and `diaphragm pump` in a closed loop

The key design change is that classification no longer lives on a tiny MCU. The XIAO captures a thumbnail image, the UNO Q Linux app classifies it in Python, and the UNO Q MCU decides whether the pump may run.

## Repository Layout

- `app.yaml`: Arduino App Lab metadata for the root app folder
- [`python/main.py`](/Users/grant/Documents/New project/python/main.py): App Lab Python entrypoint and Bridge handlers
- [`python/thumbnail_classifier.py`](/Users/grant/Documents/New project/python/thumbnail_classifier.py): pure-Python thumbnail feature extraction and Bristol-style heuristic classification
- [`python/xiao_camera_transport.py`](/Users/grant/Documents/New project/python/xiao_camera_transport.py): USB serial transport for the XIAO camera node
- [`sketch/sketch.ino`](/Users/grant/Documents/New project/sketch/sketch.ino): UNO Q MCU state machine using `Arduino_RouterBridge`
- [`sketch/sketch.yaml`](/Users/grant/Documents/New project/sketch/sketch.yaml): App Lab / Zephyr sketch profile
- [`firmware/xiao_esp32s3_camera/xiao_esp32s3_camera.ino`](/Users/grant/Documents/New project/firmware/xiao_esp32s3_camera/xiao_esp32s3_camera.ino): XIAO camera firmware that returns base64 thumbnails over USB serial
- [`docs/hardware.md`](/Users/grant/Documents/New project/docs/hardware.md): wiring and power notes
- [`docs/bench_validation.md`](/Users/grant/Documents/New project/docs/bench_validation.md): bring-up checklist

## Closed-Loop Flow

1. The UNO Q MCU sketch maintains an ultrasonic baseline while the bowl is idle.
2. A persistent distance deviation moves the MCU into `EVENT_CANDIDATE`.
3. The MCU calls the Linux-side Python method `capture_and_classify` via App Lab Bridge.
4. The Python app asks the XIAO to capture the sharpest thumbnail image from a short burst.
5. The Python classifier produces Bristol-style output `1-7` or `UNKNOWN`.
6. The MCU accepts or rejects pump actuation based on confidence, current bowl state, and cooldown rules.
7. The system waits for recovery near baseline before it re-arms.

## Arduino App Lab Structure

Arduino’s UNO Q app model is:

- `app.yaml` in the app root
- `python/` for Linux-side logic
- `sketch/` for the MCU-side sketch

This repo follows that layout directly so it can be imported or opened as an App Lab project.

## Build Notes

### UNO Q App

- Open the repo root in Arduino App Lab.
- The Linux-side code is in `python/`.
- The MCU-side sketch is in `sketch/`.
- `sketch/sketch.yaml` declares the `arduino:zephyr` platform and `Arduino_RouterBridge`.

### XIAO Camera Node

Open [`firmware/xiao_esp32s3_camera/`](/Users/grant/Documents/New project/firmware/xiao_esp32s3_camera) in Arduino IDE / Arduino CLI with:

- board: `esp32:esp32:XIAO_ESP32S3`
- `PSRAM = OPI PSRAM`
- default `8MB` flash layout

The XIAO now uses `USB Serial` as its command channel, which lets the UNO Q Linux side talk to it directly without routing camera bytes through the MCU.

## Verified Local Checks

Use the helper script:

```bash
zsh ./tools/build_arduino_cli.sh
```

It currently:

- syntax-checks the Python app files
- runs local classifier unit tests
- compiles the XIAO firmware with the locally installed ESP32 core

The UNO Q Zephyr/App Lab core is not installed in the standard Arduino CLI environment on this machine, so the MCU sketch is scaffolded for App Lab but not compiled locally here.

## Local Python Harness

For fast local checks without UNO Q hardware:

```bash
python3 -m unittest tests.test_thumbnail_classifier
python3 tools/run_local_python_smoke.py
python3 tools/evaluate_recognition.py data/labels.example.csv
```

These do not require Arduino App Lab. They validate the rule-based classifier logic in isolation.

## Recognition Model Status

The current recognizer is not a trained neural network yet. It is a transparent feature-based classifier:

- XIAO captures a `32x32` grayscale thumbnail.
- Python extracts area, elongation, width ratio, solidity, fragment count, liquid fraction, roughness, and sharpness.
- Python maps those features to simpler recognition labels such as `formed`, `watery`, or `hard_fragmented`.
- The same result also maps to a prototype Bristol-style class `1-7`.

This is intentionally easier to debug and tune than a black-box model. Add labeled rows to `data/labels.csv`, then run:

```bash
python3 tools/evaluate_recognition.py data/labels.csv
```

Use the confusion output to decide which thresholds in [python/thumbnail_classifier.py](/Users/grant/Documents/SmartToilet/python/thumbnail_classifier.py) need adjustment.

## Runtime Notes

- The Python app auto-discovers the XIAO on `/dev/ttyACM*`, `/dev/ttyUSB*`, `/dev/cu.usbmodem*`, or `/dev/cu.usbserial*`.
- Override the port with `SMART_TOILET_CAMERA_PORT`.
- Debug thumbnails and metadata are saved to `data/captures/` by default.
- Set `SMART_TOILET_SAVE_DEBUG=0` to disable capture saving.

More detail lives in [docs/hardware.md](/Users/grant/Documents/New%20project/docs/hardware.md) and [docs/bench_validation.md](/Users/grant/Documents/New%20project/docs/bench_validation.md).
