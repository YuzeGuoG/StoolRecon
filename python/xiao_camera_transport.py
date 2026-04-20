from __future__ import annotations

import base64
import glob
import os
import select
import termios
import time
from dataclasses import dataclass


class CameraTransportError(RuntimeError):
    pass


@dataclass
class ThumbnailCapture:
    event_id: int
    width: int
    height: int
    pixels: bytes


class XiaoCameraTransport:
    def __init__(self, port: str | None = None, baudrate: int = 115200, timeout_s: float = 4.0):
        self._explicit_port = port
        self._baudrate = baudrate
        self._timeout_s = timeout_s
        self._fd: int | None = None
        self._port: str | None = None
        self._read_buffer = bytearray()

    def ping(self) -> str:
        self._write_line("PING")
        return self._read_line(self._timeout_s)

    def capture_thumbnail(self, event_id: int) -> ThumbnailCapture:
        self._write_line(f"CAPTURE_THUMB,{event_id}")
        deadline = time.monotonic() + self._timeout_s
        while time.monotonic() < deadline:
            line = self._read_line(deadline - time.monotonic())
            if not line:
                continue
            if line == "READY":
                continue
            if line.startswith("CAPTURE_FAIL"):
                raise CameraTransportError(line)
            if line.startswith("FAULT"):
                raise CameraTransportError(line)
            if line.startswith("FRAME,"):
                parts = line.split(",", 4)
                if len(parts) != 5:
                    raise CameraTransportError(f"Malformed frame line: {line}")
                payload_event_id = int(parts[1])
                width = int(parts[2])
                height = int(parts[3])
                pixels = base64.b64decode(parts[4], validate=True)
                if len(pixels) != width * height:
                    raise CameraTransportError("Frame payload size did not match declared dimensions")
                return ThumbnailCapture(payload_event_id, width, height, pixels)
        raise CameraTransportError("Timed out waiting for camera response")

    def _ensure_open(self) -> int:
        if self._fd is not None:
            return self._fd

        candidates = [self._explicit_port] if self._explicit_port else self._discover_ports()
        for candidate in candidates:
            if not candidate:
                continue
            try:
                fd = os.open(candidate, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                self._configure_port(fd)
                self._fd = fd
                self._port = candidate
                time.sleep(0.2)
                return fd
            except OSError:
                continue

        raise CameraTransportError("No XIAO camera serial device found")

    def _discover_ports(self) -> list[str]:
        patterns = (
            "/dev/ttyACM*",
            "/dev/ttyUSB*",
            "/dev/cu.usbmodem*",
            "/dev/cu.usbserial*",
        )
        ports: list[str] = []
        for pattern in patterns:
            ports.extend(sorted(glob.glob(pattern)))
        return ports

    def _configure_port(self, fd: int) -> None:
        baud_const = getattr(termios, f"B{self._baudrate}", None)
        if baud_const is None:
            raise CameraTransportError(f"Unsupported baud rate {self._baudrate}")

        attrs = termios.tcgetattr(fd)
        attrs[0] = 0
        attrs[1] = 0
        attrs[2] = baud_const | termios.CS8 | termios.CLOCAL | termios.CREAD
        attrs[3] = 0
        attrs[4] = baud_const
        attrs[5] = baud_const
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIOFLUSH)

    def _write_line(self, line: str) -> None:
        fd = self._ensure_open()
        payload = (line + "\n").encode("ascii")
        os.write(fd, payload)

    def _read_line(self, timeout_s: float) -> str:
        fd = self._ensure_open()
        deadline = time.monotonic() + max(0.05, timeout_s)

        while time.monotonic() < deadline:
            if b"\n" in self._read_buffer:
                line, _, self._read_buffer = self._read_buffer.partition(b"\n")
                return line.decode("utf-8", errors="replace").strip()

            remaining = max(0.01, deadline - time.monotonic())
            readable, _, _ = select.select([fd], [], [], remaining)
            if not readable:
                continue
            chunk = os.read(fd, 4096)
            if not chunk:
                continue
            self._read_buffer.extend(chunk)
        return ""
