#include <Arduino.h>
#include <esp_camera.h>
#include <mbedtls/base64.h>

namespace {

const uint8_t kIlluminationLedPin = D0;
const uint8_t kFrameBurstCount = 4;
const uint8_t kThumbWidth = 32;
const uint8_t kThumbHeight = 32;
const uint16_t kThumbPixelCount = kThumbWidth * kThumbHeight;

const int kCameraPinPwdn = -1;
const int kCameraPinReset = -1;
const int kCameraPinXclk = 10;
const int kCameraPinSda = 40;
const int kCameraPinScl = 39;
const int kCameraPinD7 = 48;
const int kCameraPinD6 = 11;
const int kCameraPinD5 = 12;
const int kCameraPinD4 = 14;
const int kCameraPinD3 = 16;
const int kCameraPinD2 = 18;
const int kCameraPinD1 = 17;
const int kCameraPinD0 = 15;
const int kCameraPinVsync = 38;
const int kCameraPinHref = 47;
const int kCameraPinPclk = 13;

char commandBuffer[96];
uint8_t commandIndex = 0;
bool cameraReady = false;

void sendLine(const char *message) {
  Serial.print(message);
  Serial.print('\n');
}

void sendCaptureFail(uint32_t eventId, const char *reason) {
  Serial.print("CAPTURE_FAIL,");
  Serial.print(eventId);
  Serial.print(',');
  Serial.print(reason);
  Serial.print('\n');
}

void sendFault(const char *code) {
  Serial.print("FAULT,");
  Serial.print(code);
  Serial.print('\n');
}

bool initCamera() {
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = kCameraPinD0;
  config.pin_d1 = kCameraPinD1;
  config.pin_d2 = kCameraPinD2;
  config.pin_d3 = kCameraPinD3;
  config.pin_d4 = kCameraPinD4;
  config.pin_d5 = kCameraPinD5;
  config.pin_d6 = kCameraPinD6;
  config.pin_d7 = kCameraPinD7;
  config.pin_xclk = kCameraPinXclk;
  config.pin_pclk = kCameraPinPclk;
  config.pin_vsync = kCameraPinVsync;
  config.pin_href = kCameraPinHref;
  config.pin_sccb_sda = kCameraPinSda;
  config.pin_sccb_scl = kCameraPinScl;
  config.pin_pwdn = kCameraPinPwdn;
  config.pin_reset = kCameraPinReset;
  config.xclk_freq_hz = 20000000;
  config.frame_size = FRAMESIZE_QQVGA;
  config.pixel_format = PIXFORMAT_GRAYSCALE;
  config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.jpeg_quality = 15;
  config.fb_count = 1;

  if (esp_camera_init(&config) != ESP_OK) {
    return false;
  }

  sensor_t *sensor = esp_camera_sensor_get();
  if (sensor != nullptr) {
    sensor->set_brightness(sensor, 1);
    sensor->set_contrast(sensor, 1);
    sensor->set_saturation(sensor, -1);
  }

  return true;
}

uint32_t estimateSharpness(const camera_fb_t *frame) {
  const uint8_t *buffer = frame->buf;
  const int width = frame->width;
  const int height = frame->height;
  uint32_t gradient = 0;

  for (int y = 0; y < height - 1; ++y) {
    for (int x = 0; x < width - 1; ++x) {
      const uint8_t pixel = buffer[y * width + x];
      gradient += abs(pixel - buffer[y * width + x + 1]);
      gradient += abs(pixel - buffer[(y + 1) * width + x]);
    }
  }

  const uint32_t denominator = (width * height) / 12;
  return gradient / (denominator == 0 ? 1UL : denominator);
}

bool downsampleFrame(const camera_fb_t *frame, uint8_t *thumbnail) {
  if (frame == nullptr || frame->buf == nullptr || frame->format != PIXFORMAT_GRAYSCALE) {
    return false;
  }

  const int srcWidth = frame->width;
  const int srcHeight = frame->height;
  const uint8_t *buffer = frame->buf;

  for (uint8_t y = 0; y < kThumbHeight; ++y) {
    const int srcY = (static_cast<int>(y) * srcHeight) / kThumbHeight;
    for (uint8_t x = 0; x < kThumbWidth; ++x) {
      const int srcX = (static_cast<int>(x) * srcWidth) / kThumbWidth;
      thumbnail[y * kThumbWidth + x] = buffer[srcY * srcWidth + srcX];
    }
  }

  return true;
}

bool captureBestThumbnail(uint32_t eventId, uint8_t *thumbnail) {
  uint8_t bestThumbnail[kThumbPixelCount];
  uint32_t bestSharpness = 0;
  bool found = false;

  for (uint8_t i = 0; i < kFrameBurstCount; ++i) {
    camera_fb_t *frame = esp_camera_fb_get();
    if (frame == nullptr) {
      sendCaptureFail(eventId, "NO_FRAME");
      return false;
    }

    const uint32_t candidateSharpness = estimateSharpness(frame);
    uint8_t candidateThumbnail[kThumbPixelCount];
    const bool captured = downsampleFrame(frame, candidateThumbnail);
    esp_camera_fb_return(frame);

    if (captured && (!found || candidateSharpness > bestSharpness)) {
      memcpy(bestThumbnail, candidateThumbnail, sizeof(bestThumbnail));
      bestSharpness = candidateSharpness;
      found = true;
    }

    delay(25);
  }

  if (!found) {
    sendCaptureFail(eventId, "SEGMENTATION");
    return false;
  }

  memcpy(thumbnail, bestThumbnail, sizeof(bestThumbnail));
  return true;
}

bool sendFrameLine(uint32_t eventId, const uint8_t *thumbnail) {
  const size_t encodedCapacity = ((kThumbPixelCount + 2) / 3) * 4 + 1;
  unsigned char encoded[encodedCapacity];
  size_t encodedLength = 0;
  const int result = mbedtls_base64_encode(
      encoded,
      sizeof(encoded),
      &encodedLength,
      thumbnail,
      kThumbPixelCount);
  if (result != 0) {
    sendFault("BASE64");
    return false;
  }

  Serial.print("FRAME,");
  Serial.print(eventId);
  Serial.print(',');
  Serial.print(kThumbWidth);
  Serial.print(',');
  Serial.print(kThumbHeight);
  Serial.print(',');
  Serial.write(encoded, encodedLength);
  Serial.print('\n');
  return true;
}

void setIllumination(bool enabled) {
  digitalWrite(kIlluminationLedPin, enabled ? HIGH : LOW);
}

void handleCommand(char *line) {
  if (strcmp(line, "PING") == 0) {
    sendLine("READY");
    return;
  }

  if (strcmp(line, "LED_ON") == 0) {
    setIllumination(true);
    return;
  }

  if (strcmp(line, "LED_OFF") == 0) {
    setIllumination(false);
    return;
  }

  if (strcmp(line, "RESET_EVENT") == 0) {
    setIllumination(false);
    return;
  }

  if (strncmp(line, "CAPTURE_THUMB", strlen("CAPTURE_THUMB")) == 0) {
    char *payload = line + strlen("CAPTURE_THUMB");
    if (*payload == ',') {
      ++payload;
    }
    const uint32_t eventId = strtoul(payload, nullptr, 10);
    uint8_t thumbnail[kThumbPixelCount];
    setIllumination(true);
    const bool captured = captureBestThumbnail(eventId, thumbnail);
    setIllumination(false);
    if (captured) {
      sendFrameLine(eventId, thumbnail);
    }
    return;
  }

  sendFault("UNKNOWN_CMD");
}

void pollUnoSerial() {
  while (Serial.available() > 0) {
    const char incoming = static_cast<char>(Serial.read());
    if (incoming == '\r') {
      continue;
    }

    if (incoming == '\n') {
      commandBuffer[commandIndex] = '\0';
      if (commandIndex > 0) {
        handleCommand(commandBuffer);
      }
      commandIndex = 0;
      continue;
    }

    if (commandIndex < sizeof(commandBuffer) - 1) {
      commandBuffer[commandIndex++] = incoming;
    } else {
      commandIndex = 0;
    }
  }
}

}  // namespace

void setup() {
  pinMode(kIlluminationLedPin, OUTPUT);
  setIllumination(false);

  Serial.begin(115200);
  delay(250);
  while (!Serial && millis() < 2000) {
    delay(10);
  }

  cameraReady = initCamera();
  if (!cameraReady) {
    sendFault("CAMERA_INIT");
    Serial.println("camera_init_failed");
    return;
  }

  sendLine("READY");
  Serial.println("smart_toilet_xiao_boot");
}

void loop() {
  if (!cameraReady) {
    delay(1000);
    return;
  }

  pollUnoSerial();
}
