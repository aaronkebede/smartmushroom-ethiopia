/*
 * SmartMushroom-Ethiopia (SCBM-PMS) — ESP32 Environmental Monitoring Firmware
 * ECUSTA-HLI / GEF SGP OP8 Prototype
 *
 * Sensors supported:
 *   - SHT31-D (I2C 0x44) Temperature & Relative Humidity [RECOMMENDED for 80-95% RH]
 *     (or set USE_DHT22 1 in config.h to fall back to DHT22)
 *   - DS18B20 Waterproof Substrate Temperature Probe (1-Wire GPIO 4) [RECOMMENDED]
 *   - SCD41 CO2 sensor (I2C) [OPTIONAL]
 *   - BH1750 Light sensor (I2C 0x23) [OPTIONAL]
 *   - SSD1306 128x64 OLED Display (I2C 0x3C) [RECOMMENDED]
 *   - microSD card module (SPI CS=5) for offline buffering [ESSENTIAL]
 *
 * Offline-First Sync:
 *   If Wi-Fi or the backend server is unreachable, readings are appended as JSONL
 *   to /queue.jsonl on the microSD card with a unique client_reading_id.
 *   When connectivity returns, buffered records are sent in batches to
 *   POST /api/v1/ingest/batch and cleared only after HTTP 200/201 confirmation.
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <SD.h>
#include <ArduinoJson.h>
#include <time.h>

#include "config.h"

#if USE_DHT22
  #include <DHT.h>
  DHT dht(DHT_PIN, DHT22);
#else
  #include <Adafruit_SHT31.h>
  Adafruit_SHT31 sht31 = Adafruit_SHT31();
#endif

#if ENABLE_SUBSTRATE_PROBE
  #include <OneWire.h>
  #include <DallasTemperature.h>
  OneWire oneWire(DS18B20_PIN);
  DallasTemperature subProbe(&oneWire);
#endif

#if ENABLE_OLED
  #include <Adafruit_GFX.h>
  #include <Adafruit_SSD1306.h>
  Adafruit_SSD1306 display(128, 64, &Wire, -1);
  bool oledReady = false;
#endif

#if ENABLE_CO2_SCD41
  #include <SensirionI2CScd4x.h>
  SensirionI2CScd4x scd4x;
#endif

#if ENABLE_LIGHT_BH1750
  #include <BH1750.h>
  BH1750 lightMeter;
#endif

const char* QUEUE_PATH = "/queue.jsonl";
const char* QUEUE_TMP_PATH = "/queue.tmp";
bool sdReady = false;
uint32_t seqCounter = 0;

String getIsoTimestamp() {
  struct tm timeinfo;
  if (getLocalTime(&timeinfo, 200)) {
    char buf[32];
    strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
    return String(buf);
  }
  return "";
}

String makeReadingId() {
  seqCounter++;
  uint32_t rnd = esp_random();
  char buf[64];
  snprintf(buf, sizeof(buf), "%s-%lu-%06lx", DEVICE_UID, (unsigned long)millis(), (unsigned long)(rnd & 0xFFFFFF));
  return String(buf);
}

int countQueuedLines() {
  if (!sdReady || !SD.exists(QUEUE_PATH)) return 0;
  File f = SD.open(QUEUE_PATH, FILE_READ);
  if (!f) return 0;
  int lines = 0;
  while (f.available()) {
    if (f.read() == '\n') lines++;
  }
  f.close();
  return lines;
}

bool appendToQueue(const String& jsonLine) {
  if (!sdReady) {
    Serial.println("[SD] Unavailable — cannot buffer offline reading.");
    return false;
  }
  File f = SD.open(QUEUE_PATH, FILE_APPEND);
  if (!f) {
    Serial.println("[SD] Failed to open queue file for append.");
    return false;
  }
  f.println(jsonLine);
  f.close();
  Serial.println("[SD] Buffered reading offline.");
  return true;
}

bool postJson(const String& url, const String& payload) {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  http.begin(url);
  http.setTimeout(8000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_API_KEY);
  int code = http.POST(payload);
  http.end();
  Serial.printf("[HTTP] POST %s -> %d\n", url.c_str(), code);
  return code == 200 || code == 201;
}

void flushOfflineQueue() {
  if (!sdReady || WiFi.status() != WL_CONNECTED || !SD.exists(QUEUE_PATH)) return;

  File f = SD.open(QUEUE_PATH, FILE_READ);
  if (!f) return;

  String batchPayload = "{\"readings\":[";
  int batchCount = 0;
  String leftover = "";
  bool first = true;

  while (f.available()) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() < 5) continue;
    if (batchCount < OFFLINE_BATCH_SIZE) {
      if (!first) batchPayload += ",";
      batchPayload += line;
      first = false;
      batchCount++;
    } else {
      leftover += line + "\n";
    }
  }
  f.close();

  if (batchCount == 0) {
    SD.remove(QUEUE_PATH);
    return;
  }

  batchPayload += "]}";
  String url = String(BACKEND_BASE_URL) + "/api/v1/ingest/batch";
  if (postJson(url, batchPayload)) {
    Serial.printf("[SYNC] Successfully flushed %d buffered reading(s).\n", batchCount);
    if (leftover.length() == 0) {
      SD.remove(QUEUE_PATH);
    } else {
      File tmp = SD.open(QUEUE_TMP_PATH, FILE_WRITE);
      if (tmp) {
        tmp.print(leftover);
        tmp.close();
        SD.remove(QUEUE_PATH);
        SD.rename(QUEUE_TMP_PATH, QUEUE_PATH);
      }
    }
  } else {
    Serial.println("[SYNC] Flush failed — keeping readings on microSD.");
  }
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("[WiFi] Connecting to %s", WIFI_SSID);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 10000) {
    delay(400);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[WiFi] Connected, IP: %s, RSSI: %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
  } else {
    Serial.println("[WiFi] Unavailable — operating in offline buffered mode.");
  }
}

void updateDisplay(float tempC, float humPct, float subC, bool hasSub, int queueCount) {
#if ENABLE_OLED
  if (!oledReady) return;
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.printf("SmartMushroom %s", WiFi.status() == WL_CONNECTED ? "ON" : "OFF");
  display.drawLine(0, 10, 128, 10, SSD1306_WHITE);

  display.setTextSize(2);
  display.setCursor(0, 15);
  display.printf("%.1fC", tempC);
  display.setCursor(70, 15);
  display.printf("%.0f%%", humPct);

  display.setTextSize(1);
  display.setCursor(0, 38);
  if (hasSub) display.printf("Substrate: %.1f C", subC);
  else display.print("Substrate: N/A");

  display.setCursor(0, 52);
  display.printf("Queue:%d  RSSI:%d", queueCount, WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : 0);
  display.display();
#endif
}

void setup() {
  Serial.begin(115200);
  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);

#if USE_DHT22
  dht.begin();
#else
  if (!sht31.begin(0x44)) {
    Serial.println("[SHT31] Warning: Sensor not found at 0x44 (trying 0x45).");
    sht31.begin(0x45);
  }
#endif

#if ENABLE_SUBSTRATE_PROBE
  subProbe.begin();
#endif

#if ENABLE_CO2_SCD41
  scd4x.begin(Wire);
  scd4x.startPeriodicMeasurement();
#endif

#if ENABLE_LIGHT_BH1750
  lightMeter.begin();
#endif

#if ENABLE_OLED
  if (display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    oledReady = true;
    display.clearDisplay();
    display.setTextSize(1);
    display.setTextColor(SSD1306_WHITE);
    display.setCursor(0, 20);
    display.println("SmartMushroom-Ethiopia");
    display.println("Booting sensors...");
    display.display();
  }
#endif

  SPI.begin(SD_SCK_PIN, SD_MISO_PIN, SD_MOSI_PIN, SD_CS_PIN);
  if (SD.begin(SD_CS_PIN)) {
    sdReady = true;
    Serial.println("[SD] microSD initialized for offline buffering.");
  } else {
    Serial.println("[SD] Warning: microSD card not detected!");
  }

  connectWiFi();
}

void loop() {
  float tempC = NAN, humPct = NAN;
#if USE_DHT22
  tempC = dht.readTemperature();
  humPct = dht.readHumidity();
#else
  tempC = sht31.readTemperature();
  humPct = sht31.readHumidity();
#endif

  float subC = NAN;
  bool hasSub = false;
#if ENABLE_SUBSTRATE_PROBE
  subProbe.requestTemperatures();
  float val = subProbe.getTempCByIndex(0);
  if (val > -50.0 && val < 100.0) {
    subC = val;
    hasSub = true;
  }
#endif

  JsonDocument doc;
  doc["client_reading_id"] = makeReadingId();
  String ts = getIsoTimestamp();
  if (ts.length() > 0) doc["recorded_at"] = ts;
  if (!isnan(tempC)) doc["temperature_c"] = roundf(tempC * 10.0) / 10.0;
  if (!isnan(humPct)) doc["humidity_pct"] = roundf(humPct * 10.0) / 10.0;
  if (hasSub) doc["substrate_temp_c"] = roundf(subC * 10.0) / 10.0;

#if ENABLE_CO2_SCD41
  uint16_t co2 = 0; float t_s = 0, h_s = 0;
  bool ready = false;
  if (scd4x.getDataReadyFlag(ready) == 0 && ready && scd4x.readMeasurement(co2, t_s, h_s) == 0 && co2 > 0) {
    doc["co2_ppm"] = co2;
  }
#endif

#if ENABLE_LIGHT_BH1750
  doc["light_lux"] = roundf(lightMeter.readLightLevel() * 10.0) / 10.0;
#endif

  doc["rssi_dbm"] = (WiFi.status() == WL_CONNECTED) ? WiFi.RSSI() : 0;

  connectWiFi();
  String line;
  if (WiFi.status() == WL_CONNECTED) {
    doc["synced_from_offline"] = false;
    serializeJson(doc, line);
    String url = String(BACKEND_BASE_URL) + "/api/v1/ingest";
    if (!postJson(url, line)) {
      doc["synced_from_offline"] = true;
      line = "";
      serializeJson(doc, line);
      appendToQueue(line);
    } else {
      flushOfflineQueue();
    }
  } else {
    doc["synced_from_offline"] = true;
    serializeJson(doc, line);
    appendToQueue(line);
  }

  updateDisplay(isnan(tempC) ? 0 : tempC, isnan(humPct) ? 0 : humPct, hasSub ? subC : 0, hasSub, countQueuedLines());
  delay((unsigned long)SAMPLING_INTERVAL_SEC * 1000UL);
}

