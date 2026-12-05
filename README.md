# Face Tracking System

## Project Overview
A pan-axis face-tracking system. A USB camera feeds a Python/OpenCV program that detects faces, picks the largest one, computes its horizontal offset from the image center and sends a servo angle to an Arduino Uno, which drives an SG90 servo so the camera turns toward the face.

## System Architecture
```
USB camera --> PC (Python + OpenCV) --serial, 9600 baud--> Arduino Uno --PWM (D9)--> SG90 servo
```
- **PC:** capture, face detection, error calculation, angle command.
- **Arduino:** receive, validate and apply the angle. It holds no tracking logic.

## Hardware Components
- USB webcam
- PC running Python 3
- Arduino Uno (USB serial)
- SG90 micro servo, signal on D9 (power it from a suitable 5 V supply; share GND with the Uno)

## Software Dependencies
- Python 3, `opencv-python`, `pyserial` (see `requirements.txt`)
- Arduino IDE / CLI with the built-in `Servo` library

## Communication Protocol
- Serial, 9600 baud, 8N1.
- One message = angle as an ASCII integer followed by `\n`, e.g. `90\n`.
- Valid range 0-180 (digits only, at most 3). Anything else is silently discarded by the firmware.
- There is no reply from the Arduino. The servo starts at 90 degrees.

## Face Detection Algorithm
Haar cascade (`models/haarcascade_frontalface_default.xml`) via `detectMultiScale` on the grayscale frame (`scaleFactor=1.1`, `minNeighbors=5`, `minSize=(30,30)`). All faces are drawn; the one with the largest bounding-box area is the tracking target.

## Tracking and Control Logic
1. `error = face_center_x - frame_center_x`; errors within the dead zone (30 px) are treated as 0.
2. A command is sent only if **all** hold: face area >= `min_face_area` (6400 px^2, a starting value to calibrate), `error != 0`, and the serial link is alive.
3. Each command changes the angle by 1-4 degrees (proportional to |error|), clamped to 0-180, at most every 50 ms. `reverse_direction` flips the sense.
4. Faces smaller than the threshold are still detected and drawn, but not tracked.
5. If a write raises `serial.SerialException`, motor commands stop, the port is closed and an error is printed; detection and display continue. There is no automatic reconnect.

## Firmware Implementation
`firmware/servo_controller/servo_controller.ino`: attaches the servo on D9, writes 90 degrees at start, then polls `Serial.read()` in `loop()` without blocking. Bytes are collected until `\n`; the message is then checked (non-empty, digits only, value 0-180) and only a valid one calls `servo.write()`.

## Memory Management
- No `String`, no `readStringUntil()`, no dynamic allocation: the receive buffer is a static `char[4]` (3 digits + null terminator), so RAM use is fixed and there is no heap fragmentation.
- Length is checked before every store, so the buffer cannot overflow. A message longer than 3 characters is rejected in full; the firmware discards input until the next `\n`, then resets.
- Value is accumulated from at most 3 digits (max 999), so the integer cannot overflow.
- `Serial.read()` is called only while `Serial.available() > 0`, so `loop()` never waits for data.

## Installation and Running Instructions
```
pip install -r requirements.txt
```
1. Open `firmware/servo_controller/servo_controller.ino` in the Arduino IDE and upload it to the Uno.
2. Close the Serial Monitor (it holds the COM port).
3. In `software/face_tracking.py` set `PORT` (default `COM7`) and `CAMERA_INDEX` (default `1`; use `0` for the built-in camera).
4. Run `python software/face_tracking.py` from any directory.
5. Quit with `Enter`, `c` or `C` in the video window.

## Known Limitations
- Pan (horizontal) axis only; the target is the largest face, which may not be the closest person.
- Haar cascade works best on frontal, well-lit faces; false positives and dropouts occur.
- `min_face_area` and the dead zone need physical calibration for each camera and distance.
- No automatic reconnection after a serial failure; restart the program.
- The firmware expects `\n` only: a terminal that appends `\r` makes every message invalid.
- The Python side does not read acknowledgements; the true servo angle is assumed to equal the last angle sent.
- The initial angle (90) is not synchronized if the program starts while the servo is elsewhere.
