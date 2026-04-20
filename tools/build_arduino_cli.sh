#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="${0:A:h}"
REPO_ROOT="${SCRIPT_DIR:h}"
CLI="${ARDUINO_CLI:-/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli}"

if [[ ! -x "${CLI}" ]]; then
  echo "arduino-cli not found at ${CLI}" >&2
  exit 1
fi

echo "Syntax-checking App Lab Python files..."
PYTHONPYCACHEPREFIX=/tmp/pycache python3 -m py_compile \
  "${REPO_ROOT}/python/app_lab_compat.py" \
  "${REPO_ROOT}/python/main.py" \
  "${REPO_ROOT}/python/thumbnail_classifier.py" \
  "${REPO_ROOT}/python/xiao_camera_transport.py"

echo "Running local Python classifier tests..."
PYTHONPYCACHEPREFIX=/tmp/pycache python3 -m unittest tests.test_thumbnail_classifier

echo "Evaluating example recognition labels..."
python3 "${REPO_ROOT}/tools/evaluate_recognition.py" "${REPO_ROOT}/data/labels.example.csv"

echo
echo "Compiling XIAO ESP32-S3 camera node..."
mkdir -p /tmp/arduino-build-xiao
"${CLI}" compile \
  --fqbn esp32:esp32:XIAO_ESP32S3 \
  --board-options PSRAM=opi \
  --build-path /tmp/arduino-build-xiao \
  "${REPO_ROOT}/firmware/xiao_esp32s3_camera"

echo
echo "UNO Q App Lab sketch lives in ${REPO_ROOT}/sketch."
echo "Compile or import it through Arduino App Lab / the UNO Q Zephyr environment."
