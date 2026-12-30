#pragma once
// Copy this file to config.h and update credentials before flashing ESP32.

#define WIFI_SSID             "ECUSTA-Mushroom-WiFi"
#define WIFI_PASSWORD         "CHANGE_ME"

// FastAPI server URL (no trailing slash)
#define BACKEND_BASE_URL      "http://192.168.1.50:8000"

// Unique device identifier & secret API key generated via Dashboard -> IoT Devices
#define DEVICE_UID            "ESP32-ECUSTA-01"
#define DEVICE_API_KEY        "sme_demo_ecusta_room_01_key"

// Sampling interval (seconds) — 300s (5 min) recommended for field units, 10s for bench demo
#define SAMPLING_INTERVAL_SEC 60
#define OFFLINE_BATCH_SIZE    25

// Sensor selection
#define USE_DHT22             0   // 0 = SHT31 (recommended for humid rooms), 1 = DHT22
#define ENABLE_SUBSTRATE_PROBE 1  // DS18B20 waterproof probe
#define ENABLE_OLED           1   // SSD1306 128x64 I2C OLED
#define ENABLE_CO2_SCD41      0   // Optional CO2 sensor
#define ENABLE_LIGHT_BH1750   0   // Optional light sensor

// Pinout (ESP32-WROOM-32 DevKit v1)
#define I2C_SDA_PIN           21
#define I2C_SCL_PIN           22
#define DS18B20_PIN           4
#define DHT_PIN               15
#define SD_CS_PIN             5
#define SD_SCK_PIN            18
#define SD_MISO_PIN           19
#define SD_MOSI_PIN           23

