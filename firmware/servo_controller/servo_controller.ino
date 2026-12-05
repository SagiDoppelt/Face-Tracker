// Servo controller: receives an angle as an ASCII integer ending in '\n'
// (e.g. "90\n") over serial and moves the SG90 servo on D9.
// Input is read into a fixed-size buffer: no String, no dynamic allocation.

#include <Servo.h>

const uint8_t  SERVO_PIN     = 9;
const uint32_t BAUD_RATE     = 9600;
const int      INITIAL_ANGLE = 90;
const int      MIN_ANGLE     = 0;
const int      MAX_ANGLE     = 180;

const uint8_t MAX_DIGITS = 3;               // "180" is the longest valid message
char    rxBuffer[MAX_DIGITS + 1];           // +1 for the null terminator
uint8_t rxLength   = 0;
bool    rxOverflow = false;                 // true: discard input until '\n'

Servo servo;

// Validate the buffered message and move the servo only if it is valid.
void processMessage() {
  if (rxLength == 0) return;                // empty message

  rxBuffer[rxLength] = '\0';

  int value = 0;
  for (uint8_t i = 0; i < rxLength; i++) {
    if (rxBuffer[i] < '0' || rxBuffer[i] > '9') return;  // non-digit
    value = value * 10 + (rxBuffer[i] - '0');            // max 999: no overflow
  }

  if (value < MIN_ANGLE || value > MAX_ANGLE) return;    // out of range

  servo.write(value);
}

void setup() {
  Serial.begin(BAUD_RATE);
  servo.attach(SERVO_PIN);
  servo.write(INITIAL_ANGLE);
}

void loop() {
  // Non-blocking: consume only the bytes that have already arrived
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      if (!rxOverflow) processMessage();
      rxLength   = 0;                       // reset for the next message
      rxOverflow = false;
    } else if (!rxOverflow) {
      if (rxLength < MAX_DIGITS) {
        rxBuffer[rxLength++] = c;
      } else {
        rxOverflow = true;                  // too long: reject whole message
      }
    }
  }
}
