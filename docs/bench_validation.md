# Bench Validation Checklist

## 1. Wiring Checkout

- Verify common ground across UNO Q, XIAO, pump driver, and ultrasonic sensor.
- Power the XIAO from USB-C and confirm it enumerates on the UNO Q Linux side as `/dev/ttyACM*` or `/dev/ttyUSB*`.
- Confirm the MCU-side ultrasonic readings are stable with no target present.
- Confirm the XIAO LED can be toggled with `LED_ON` and `LED_OFF` over USB serial.

## 2. Ultrasonic Baseline

- Start with an empty tray or bowl surrogate.
- Record the idle distance for at least 30 seconds.
- Adjust `kEventDetectDeviationMm` and `kRecoverWindowMm` in [sketch/sketch.ino](/Users/grant/Documents/New project/sketch/sketch.ino) until normal splash-free drift does not trigger an event.

## 3. Vision Bring-Up

- Place a printed or surrogate target in the field of view.
- Confirm the XIAO responds to `PING` with `READY`.
- Trigger `CAPTURE_THUMB,<id>` and confirm the XIAO returns `FRAME,<id>,32,32,<base64>`.
- Run the Python app and confirm `capture_and_classify` returns `OK,<class>,<confidence>` or `UNKNOWN,0,<confidence>`.

## 4. Classification Tuning

- Save debug captures under `data/captures/` for several known surrogate targets.
- Review the JSON feature dumps from the Python classifier.
- Update the thresholds in [python/thumbnail_classifier.py](/Users/grant/Documents/New project/python/thumbnail_classifier.py) only after repeated captures separate cleanly across classes.

## 5. Pump Validation

- Disconnect sample fluid at first and verify the driver only energizes on confident non-`UNKNOWN` classifications.
- Reconnect tubing with dyed water and measure volume delivered versus `kPumpDoseMs`.
- Update `kPumpDoseMs` to match your desired transfer volume.

## 6. End-to-End Acceptance

The bench rig is ready for iterative testing when all of the following are true:

- one event causes one XIAO capture burst
- the UNO Q Linux app receives one thumbnail for that event
- the Python classifier returns one Bristol-style class or `UNKNOWN`
- the MCU skips pump actuation for failed or low-confidence captures
- the system stays locked out until the bowl surface returns near baseline
