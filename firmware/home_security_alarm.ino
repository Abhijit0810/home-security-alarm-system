/*
 * Home Security Alarm System - Microcontroller Firmware (Arduino / ATmega328P)
 * Implements multi-sensor intrusion detection (PIR, Magnetic Reed Switch, HC-SR04),
 * baseline calibration, debounce filtering, entry delay, and buzzer/LED alerting.
 */

const int PIN_PIR_SENSOR    = 2;
const int PIN_DOOR_REED     = 3;
const int PIN_TRIG          = 4;
const int PIN_ECHO          = 5;
const int PIN_ARM_BUTTON    = 6;
const int PIN_LED_GREEN     = 7;
const int PIN_LED_YELLOW    = 8;
const int PIN_LED_RED       = 9;
const int PIN_BUZZER        = 10;

const unsigned long CALIBRATION_MS   = 5000;
const unsigned long ENTRY_DELAY_MS   = 10000;
const unsigned long DEBOUNCE_MS      = 250;
const float PROXIMITY_DELTA_CM       = 25.0;

enum SystemState {
  STATE_CALIBRATING,
  STATE_DISARMED,
  STATE_ARMED,
  STATE_ENTRY_DELAY,
  STATE_ALARM_TRIGGERED
};

SystemState currentState = STATE_CALIBRATING;
unsigned long stateEnteredAt = 0;
unsigned long lastButtonPressAt = 0;
float baselineDistanceCm = 120.0;
int pirConfirmCounter = 0;

float readUltrasonicCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long durationUs = pulseIn(PIN_ECHO, HIGH, 25000);
  if (durationUs <= 0) {
    return baselineDistanceCm;
  }
  return (durationUs * 0.0343f) / 2.0f;
}

float calibrateBaseline() {
  float total = 0.0f;
  const int samples = 10;
  for (int i = 0; i < samples; i++) {
    total += readUltrasonicCm();
    delay(50);
  }
  return total / samples;
}

void setOutputs(bool green, bool yellow, bool red, bool buzzer) {
  digitalWrite(PIN_LED_GREEN, green ? HIGH : LOW);
  digitalWrite(PIN_LED_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, red ? HIGH : LOW);
  if (buzzer) {
    tone(PIN_BUZZER, 2200);
  } else {
    noTone(PIN_BUZZER);
  }
}

void transitionTo(SystemState nextState) {
  currentState = nextState;
  stateEnteredAt = millis();
  pirConfirmCounter = 0;
}

void setup() {
  Serial.begin(9600);
  pinMode(PIN_PIR_SENSOR, INPUT);
  pinMode(PIN_DOOR_REED, INPUT_PULLUP);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_ARM_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);

  transitionTo(STATE_CALIBRATING);
  setOutputs(false, true, false, false);
  baselineDistanceCm = calibrateBaseline();
  Serial.print("Baseline calibrated (cm): ");
  Serial.println(baselineDistanceCm);
}

void loop() {
  unsigned long now = millis();

  if (digitalRead(PIN_ARM_BUTTON) == LOW && (now - lastButtonPressAt) > DEBOUNCE_MS) {
    lastButtonPressAt = now;
    if (currentState == STATE_DISARMED) {
      transitionTo(STATE_ARMED);
      Serial.println("System ARMED");
    } else if (currentState != STATE_CALIBRATING) {
      transitionTo(STATE_DISARMED);
      Serial.println("System DISARMED");
    }
  }

  switch (currentState) {
    case STATE_CALIBRATING:
      setOutputs(false, true, false, false);
      if ((now - stateEnteredAt) >= CALIBRATION_MS) {
        transitionTo(STATE_DISARMED);
        Serial.println("Calibration complete -> DISARMED");
      }
      break;

    case STATE_DISARMED:
      setOutputs(true, false, false, false);
      break;

    case STATE_ARMED: {
      setOutputs(false, false, false, false);
      bool doorOpened = (digitalRead(PIN_DOOR_REED) == HIGH);
      bool pirActive = (digitalRead(PIN_PIR_SENSOR) == HIGH);
      pirConfirmCounter = pirActive ? (pirConfirmCounter + 1) : 0;

      float distCm = readUltrasonicCm();
      bool proximityBreach = (baselineDistanceCm - distCm) >= PROXIMITY_DELTA_CM;

      if (doorOpened || pirConfirmCounter >= 2 || proximityBreach) {
        transitionTo(STATE_ENTRY_DELAY);
        Serial.println("Intrusion detected -> ENTRY_DELAY");
      }
      break;
    }

    case STATE_ENTRY_DELAY:
      setOutputs(false, true, false, false);
      if ((now - stateEnteredAt) >= ENTRY_DELAY_MS) {
        transitionTo(STATE_ALARM_TRIGGERED);
        Serial.println("Entry delay expired -> ALARM_TRIGGERED");
      }
      break;

    case STATE_ALARM_TRIGGERED:
      setOutputs(false, false, true, true);
      break;
  }

  delay(50);
}
