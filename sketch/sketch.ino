#include <Arduino.h>
#include <Arduino_RouterBridge.h>

namespace {

const uint8_t kUltrasonicTrigPin = 8;
const uint8_t kUltrasonicEchoPin = 9;
const uint8_t kPumpDriverPin = 5;

const unsigned long kUltrasonicSampleMs = 75;
const unsigned long kEventHoldMs = 450;
const unsigned long kPumpDoseMs = 1200;
const unsigned long kPumpCooldownMs = 4000;
const unsigned long kRecoverStableMs = 1200;

const uint16_t kEventDetectDeviationMm = 55;
const uint16_t kPumpConfirmDeviationMm = 45;
const uint16_t kRecoverWindowMm = 20;
const uint8_t kPumpConfidenceThreshold = 65;
const uint8_t kBaselineAlphaPercent = 4;

enum ControllerState : uint8_t {
  STATE_IDLE = 0,
  STATE_EVENT_CANDIDATE,
  STATE_CLASSIFY,
  STATE_ACTUATE,
  STATE_RECOVER,
};

ControllerState controllerState = STATE_IDLE;

unsigned long lastUltrasonicSampleMs = 0;
unsigned long stateEnteredMs = 0;
unsigned long candidateStartedMs = 0;
unsigned long pumpStartedMs = 0;
unsigned long lastPumpFinishedMs = 0;
unsigned long recoverStableStartedMs = 0;

uint32_t nextEventId = 1;
uint32_t activeEventId = 0;

long currentDistanceMm = 0;
long baselineDistanceMm = 0;

void setState(ControllerState nextState) {
  controllerState = nextState;
  stateEnteredMs = millis();
}

void stopPump() {
  digitalWrite(kPumpDriverPin, LOW);
}

long measureDistanceMm() {
  digitalWrite(kUltrasonicTrigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(kUltrasonicTrigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(kUltrasonicTrigPin, LOW);

  unsigned long durationUs = pulseIn(kUltrasonicEchoPin, HIGH, 30000UL);
  if (durationUs == 0) {
    return -1;
  }

  return static_cast<long>(durationUs / 5.8F);
}

void updateBaseline(long measurementMm) {
  if (measurementMm <= 0) {
    return;
  }

  if (baselineDistanceMm <= 0) {
    baselineDistanceMm = measurementMm;
    return;
  }

  long delta = measurementMm - baselineDistanceMm;
  baselineDistanceMm += (delta * kBaselineAlphaPercent) / 100;
}

long distanceDeviationMm() {
  if (currentDistanceMm <= 0 || baselineDistanceMm <= 0) {
    return 0;
  }

  long deviation = baselineDistanceMm - currentDistanceMm;
  return deviation > 0 ? deviation : 0;
}

bool parseClassifierResponse(const String &response, uint8_t &bristolClass, uint8_t &confidence, bool &valid) {
  const int firstComma = response.indexOf(',');
  const int secondComma = response.indexOf(',', firstComma + 1);
  if (firstComma < 0 || secondComma < 0) {
    return false;
  }

  const String status = response.substring(0, firstComma);
  bristolClass = static_cast<uint8_t>(response.substring(firstComma + 1, secondComma).toInt());
  confidence = static_cast<uint8_t>(response.substring(secondComma + 1).toInt());
  valid = status == "OK";
  return status == "OK" || status == "UNKNOWN";
}

bool classifierAllowsPump(uint8_t confidence, bool valid, long deviationMm, unsigned long now) {
  return valid &&
         confidence >= kPumpConfidenceThreshold &&
         deviationMm >= kPumpConfirmDeviationMm &&
         (now - lastPumpFinishedMs) >= kPumpCooldownMs;
}

void beginRecover(const char *reason) {
  stopPump();
  recoverStableStartedMs = 0;
  Serial.print("recover_reason=");
  Serial.println(reason);
  setState(STATE_RECOVER);
}

void sampleUltrasonic(unsigned long now) {
  if ((now - lastUltrasonicSampleMs) < kUltrasonicSampleMs) {
    return;
  }

  lastUltrasonicSampleMs = now;
  long measurementMm = measureDistanceMm();
  if (measurementMm <= 0) {
    return;
  }

  currentDistanceMm = measurementMm;
  if (controllerState == STATE_IDLE) {
    updateBaseline(measurementMm);
  }
}

void classifyCurrentEvent(unsigned long now) {
  String response;
  const bool ok = Bridge.call("capture_and_classify", activeEventId).result(response);
  Serial.print("classification_response=");
  Serial.println(response);

  uint8_t bristolClass = 0;
  uint8_t confidence = 0;
  bool valid = false;
  const bool parsed = ok && parseClassifierResponse(response, bristolClass, confidence, valid);

  if (parsed && classifierAllowsPump(confidence, valid, distanceDeviationMm(), now)) {
    digitalWrite(kPumpDriverPin, HIGH);
    pumpStartedMs = now;
    setState(STATE_ACTUATE);
    return;
  }

  beginRecover(parsed ? "no_pump" : "classify_fail");
}

void advanceStateMachine(unsigned long now) {
  const long deviationMm = distanceDeviationMm();

  switch (controllerState) {
    case STATE_IDLE:
      if (deviationMm >= kEventDetectDeviationMm) {
        candidateStartedMs = now;
        setState(STATE_EVENT_CANDIDATE);
      }
      break;

    case STATE_EVENT_CANDIDATE:
      if (deviationMm < kEventDetectDeviationMm) {
        beginRecover("candidate_cleared");
        break;
      }

      if ((now - candidateStartedMs) >= kEventHoldMs) {
        activeEventId = nextEventId++;
        setState(STATE_CLASSIFY);
      }
      break;

    case STATE_CLASSIFY:
      classifyCurrentEvent(now);
      break;

    case STATE_ACTUATE:
      if ((now - pumpStartedMs) >= kPumpDoseMs) {
        stopPump();
        lastPumpFinishedMs = now;
        beginRecover("pump_complete");
      }
      break;

    case STATE_RECOVER:
      if (deviationMm <= kRecoverWindowMm) {
        if (recoverStableStartedMs == 0) {
          recoverStableStartedMs = now;
        }
        if ((now - recoverStableStartedMs) >= kRecoverStableMs) {
          activeEventId = 0;
          setState(STATE_IDLE);
        }
      } else {
        recoverStableStartedMs = 0;
      }
      break;
  }
}

}  // namespace

void setup() {
  pinMode(kUltrasonicTrigPin, OUTPUT);
  pinMode(kUltrasonicEchoPin, INPUT);
  pinMode(kPumpDriverPin, OUTPUT);

  digitalWrite(kUltrasonicTrigPin, LOW);
  stopPump();

  Serial.begin(115200);
  Bridge.begin();

  Serial.println("smart_toilet_uno_q_boot");
}

void loop() {
  const unsigned long now = millis();

  sampleUltrasonic(now);
  advanceStateMachine(now);
}
