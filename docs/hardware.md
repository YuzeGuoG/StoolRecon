# Hardware Integration

## System Split

- `UNO Q` Linux side runs the Arduino App Lab Python app in [`python/`](/Users/grant/Documents/New project/python).
- `UNO Q` MCU side runs the real-time controller sketch in [`sketch/sketch.ino`](/Users/grant/Documents/New project/sketch/sketch.ino).
- `XIAO ESP32-S3 Sense` runs the USB serial camera firmware in [firmware/xiao_esp32s3_camera/xiao_esp32s3_camera.ino](/Users/grant/Documents/New project/firmware/xiao_esp32s3_camera/xiao_esp32s3_camera.ino).

This keeps image handling on Linux/Python while the microcontroller side owns the pump and ultrasonic timing loop.

## Core Wiring

### UNO Q MCU Header

- `D8`: ultrasonic `TRIG`
- `D9`: ultrasonic `ECHO`
- `D5`: pump driver gate input
- `5V` / `GND`: logic side power reference

### XIAO ESP32-S3 Sense

- USB-C to UNO Q Linux USB host or powered USB hub
- `D0`: illumination LED control output for an external LED driver or transistor
- Camera bus: provided by the Sense camera board and initialized in firmware

## Power

- Use a dedicated regulated supply for the diaphragm pump sized for startup current.
- Tie pump supply ground, UNO Q ground, XIAO ground, and sensor ground together.
- Do not power the pump directly from a microcontroller pin or from the XIAO USB port.
- Drive the pump through an N-MOSFET or relay module with a flyback diode.
- If the illumination LED is a high-current emitter, switch it through a transistor stage.

## Fluidics

- Bench v1 assumes a single channel into one analysis inlet.
- The pump should move a diluted sample or rinse mixture, not untreated raw waste.
- Add a rinse reservoir, pickup zone, check valve, removable tubing, and one outlet to the microfluidic inlet.
- Multi-channel routing stays out of scope until valves are added.

## Mechanical Placement

- Mount the ultrasonic sensor above the bowl or tray and calibrate the empty-surface baseline at startup.
- Mount the XIAO camera and LED in a fixed shroud so lighting and framing stay repeatable.
- Keep the UNO Q and power electronics outside splash range.

## Communication Paths

- `UNO Q MCU <-> UNO Q Linux`: handled internally through Arduino App Lab Bridge / RPC.
- `UNO Q Linux <-> XIAO`: USB serial at `115200`.
- `XIAO protocol`: `PING`, `LED_ON`, `LED_OFF`, `CAPTURE_THUMB,<event_id>` with `FRAME,<event_id>,<w>,<h>,<base64>` responses.

## Camera Pin Reference

The XIAO camera mapping in the firmware follows Seeed Studio's XIAO ESP32-S3 Sense camera documentation:

- [Camera usage](https://wiki.seeedstudio.com/xiao_esp32s3_camera_usage/)
- [Pin multiplexing](https://wiki.seeedstudio.com/xiao_esp32s3_pin_multiplexing/)
