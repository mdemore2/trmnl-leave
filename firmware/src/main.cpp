#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <esp_sleep.h>
#include <stdlib.h>

#include "driver.h"
#include "secrets.h"
#include "frame_protocol.h"
#include <TFT_eSPI.h>  // Seeed_GFX (not Bodmer TFT_eSPI)

#ifndef EPAPER_ENABLE
#error "Seeed_GFX must select BOARD_SCREEN_COMBO 502 (UC8179)"
#endif

EPaper epaper;

namespace {
constexpr uint32_t kWifiTimeoutMs = 20000;
constexpr uint32_t kTransferTimeoutMs = 30000;

void wifiOff() {
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

[[noreturn]] void sleepForever() {
  // On a failed fetch, begin/update was never called: preserve the old image.
  epaper.sleep();
  wifiOff();
  esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
  Serial.flush();
  esp_deep_sleep_start();  // No timer or other wake source is enabled.
  for (;;) delay(1000);   // Defensive fallback if deep sleep unexpectedly returns.
}

bool fetchFrame(uint8_t *frame) {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const uint32_t wifiStarted = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - wifiStarted >= kWifiTimeoutMs) {
      Serial.println("WiFi timed out; keeping the old image");
      return false;
    }
    delay(100);
  }

  WiFiClient client;
  client.setTimeout(5000);
  HTTPClient http;
  http.setConnectTimeout(10000);
  http.setTimeout(5000);
  // No automatic redirects: the response must be exactly the raw frame.
  http.setFollowRedirects(HTTPC_DISABLE_FOLLOW_REDIRECTS);
  if (!http.begin(client, FRAME_URL)) {
    Serial.println("Invalid frame URL");
    return false;
  }
  http.addHeader("Accept", "application/octet-stream");
  http.setAcceptEncoding("identity");
  const char *trackedHeaders[] = {"Transfer-Encoding", "Content-Encoding"};
  http.collectHeaders(trackedHeaders, 2);
  const int status = http.GET();
  const int length = http.getSize();
  const String transferEncoding = http.header("Transfer-Encoding");
  const String contentEncoding = http.header("Content-Encoding");
  // getStreamPtr() exposes the raw socket, not an HTTP dechunker/decoder.
  const bool rawBody = transferEncoding.isEmpty() &&
      (contentEncoding.isEmpty() || contentEncoding.equalsIgnoreCase("identity"));
  bool ok = false;
  if (frame_protocol::acceptHeaders(status, length) && rawBody) {
    auto *stream = http.getStreamPtr();
    if (stream != nullptr) {
      stream->setTimeout(250);  // Bound a single stalled read independently of total time.
      const uint32_t started = millis();
      ok = frame_protocol::readExactly(*stream, frame, frame_protocol::kFrameBytes,
                                       [&] { return millis() - started >= kTransferTimeoutMs; },
                                       [] { delay(10); });
    }
  }
  http.end();
  if (!ok) Serial.printf("Frame rejected (HTTP %d, Content-Length %d)\n", status, length);
  return ok;
}
}  // namespace

void setup() {
  Serial.begin(115200);
  // The raw HTTP body lives in RAM until fully received; never display partial data.
  uint8_t *frame = static_cast<uint8_t *>(malloc(frame_protocol::kFrameBytes));
  if (frame == nullptr) {
    Serial.println("Unable to allocate 48000-byte frame");
    sleepForever();
  }
  const bool valid = fetchFrame(frame);
  wifiOff();
  if (!valid || epaper.getPointer() == nullptr) {
    if (valid) Serial.println("Unable to allocate Seeed_GFX display sprite");
    free(frame);
    sleepForever();
  }

  epaper.begin();
  // Seeed_GFX drawBitmap maps set bitmap bits to foreground; the wire format
  // packs BLACK pixels as bit 1, matching Seeed's BW bitmap loader example.
  epaper.drawBitmap(0, 0, frame, frame_protocol::kWidth,
                    frame_protocol::kHeight, TFT_BLACK, TFT_WHITE);
  free(frame);
  epaper.update();
  Serial.println("Frame displayed; sleeping until manual reset");
  sleepForever();
}

void loop() {}
