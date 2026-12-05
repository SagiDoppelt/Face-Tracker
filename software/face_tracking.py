from pathlib import Path
import time

import cv2
import serial

# Configuration (tune per computer / setup)
CAMERA_INDEX = 1          # change to 0 if the wrong camera opens
PORT = 'COM7'
BAUD_RATE = 9600
min_face_area = 6400      # px^2 (~80x80); initial value, calibrate physically

# Haar model is resolved relative to this file, not the working directory
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models" / "haarcascade_frontalface_default.xml"
)


# Calculate tracking error
def calculate_error(center_x, screen_width, deadzone_pixels):
    screen_center = screen_width // 2
    error = center_x - screen_center

    if abs(error) <= deadzone_pixels:
        return 0

    return error


# Serial connection
try:
    arduino = serial.Serial(PORT, BAUD_RATE, timeout=0.1)
    time.sleep(2)
    serial_connected = True
    print("Arduino connected")

except Exception as e:
    print("Serial error:", e)
    arduino = None
    serial_connected = False


# Load face detection model
face_cascade = cv2.CascadeClassifier(str(MODEL_PATH))

if face_cascade.empty():
    print("Face model not found:", MODEL_PATH)
    if arduino:
        arduino.close()
    raise SystemExit(1)


# Open camera
cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    print("Camera not found")
    if arduino:
        arduino.close()
    raise SystemExit(1)


# Tracking settings
deadzone_pixels = 30
send_interval = 0.05
last_send_time = 0

current_angle = 90
reverse_direction = False


while True:
    ret, frame = cap.read()

    if not ret:
        break

    height, width = frame.shape[:2]
    screen_center = width // 2

    # Draw deadzone boundaries
    cv2.line(
        frame,
        (screen_center - deadzone_pixels, 0),
        (screen_center - deadzone_pixels, height),
        (0, 255, 0), 2
    )

    cv2.line(
        frame,
        (screen_center + deadzone_pixels, 0),
        (screen_center + deadzone_pixels, height),
        (0, 255, 0), 2
    )

    # Detect faces
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )

    if len(faces) > 0:

        # Select largest face
        x, y, w, h = max(
            faces,
            key=lambda f: f[2] * f[3]
        )

        # Face center
        cx = x + w // 2
        cy = y + h // 2

        # Calculate error
        error = calculate_error(
            cx, width, deadzone_pixels
        )

        # Draw yellow rectangle
        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 255), 3
        )

        # Draw center point
        cv2.circle(
            frame,
            (cx, cy),
            5,
            (0, 0, 255), -1
        )

        # Display error
        cv2.putText(
            frame,
            f"Error: {error} | Angle: {current_angle}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255), 2
        )

        # Track only if the face is large enough (close enough)
        face_area = w * h
        now = time.time()

        if (face_area >= min_face_area
                and error != 0 and serial_connected):
            if now - last_send_time >= send_interval:

                step = max(
                    1,
                    min(4, round(abs(error) / width * 12))
                )

                direction = -1 if error > 0 else 1

                if reverse_direction:
                    direction = -direction

                current_angle += direction * step
                current_angle = max(
                    0, min(180, current_angle)
                )

                try:
                    arduino.write(
                        f"{current_angle}\n".encode()
                    )
                except (serial.SerialException, OSError) as e:
                    # Link lost: stop motor commands, keep vision running
                    print("Serial connection lost:", e)
                    serial_connected = False
                    try:
                        arduino.close()
                    except Exception:
                        pass
                else:
                    last_send_time = now

                    print(
                        f"Center: ({cx}, {cy}) "
                        f"Error: {error} "
                        f"Angle: {current_angle}"
                    )

    else:
        cv2.putText(
            frame,
            "No face detected",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255), 2
        )

    cv2.imshow("Face Tracking System", frame)

    key = cv2.waitKey(1) & 0xFF

    if key in [13, ord('c'), ord('C')]:
        break


cap.release()
cv2.destroyAllWindows()

if arduino:
    arduino.close()
