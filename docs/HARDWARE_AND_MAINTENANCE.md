# Hardware Selection, Wiring & Maintenance Guide

## 1. Recommended Prototype Bill of Materials (1 Pilot Production Room)

| Component | Recommended Model | Qty | Priority | Selection Note |
|---|---|---:|---|---|
| Microcontroller | **ESP32-WROOM-32 DevKit v1** | 1–2 | Essential | Affordable, Wi-Fi built-in, dual-core, wide local availability |
| Air Temp & RH Sensor | **SHT31-D** (with PTFE dust/condensation filter) *(fallback: DHT22)* | 2 | Essential | **SHT31 strongly preferred** over DHT22 for sustained 80–95% RH mushroom fruiting rooms (lower drift, faster recovery) |
| Substrate Temp Probe | **DS18B20** waterproof stainless probe (1 m) | 1 | Recommended | Sealed for direct insertion into selected substrate bags/blocks |
| Local Display | **SSD1306 0.96" I²C OLED** (128×64) | 1 | Recommended | Immediate room-side reading of Temp, RH, Wi-Fi status, and offline queue count |
| Offline Storage | **microSD SPI module + 4–16 GB FAT32 card** | 1 | Essential | Preserves readings as `/queue.jsonl` during internet/power interruptions |
| CO₂ Sensor | **Sensirion SCD41** (I²C) or MH-Z19B | 1 | Optional | Recommended where forced/passive ventilation tuning is studied |
| Light Sensor | **BH1750** (I²C) | 1 | Optional | Logs lux levels during fruiting |
| Power & Enclosure | 5 V / 2 A USB adapter + 18650 Li-ion UPS HAT (optional) + **IP65 junction box** + cable glands + silica desiccant | 1 set | Essential | Protects ESP32 & SD contacts from misting moisture |
| Connectivity | Local Wi-Fi router / mobile 4G hotspot | 1 | Essential | Connects ESP32 nodes to laptop/local server or cloud API |

---

## 2. ESP32 Wiring & Pinout Table

| Peripheral | Pin / Wire | ESP32 GPIO | Notes |
|---|---|---|---|
| **SHT31-D** (0x44) | VIN / GND / SDA / SCL | `3V3` / `GND` / `GPIO 21` / `GPIO 22` | Shared I²C bus |
| **SSD1306 OLED** (0x3C) | VCC / GND / SDA / SCL | `3V3` / `GND` / `GPIO 21` / `GPIO 22` | Shared I²C bus |
| **DS18B20 Probe** | VCC / GND / DATA | `3V3` / `GND` / `GPIO 4` | Add **4.7 kΩ pull-up resistor** between DATA and `3V3` |
| **microSD Module** | VCC / GND / CS / SCK / MOSI / MISO | `5V` (module reg) / `GND` / `GPIO 5` / `GPIO 18` / `GPIO 23` / `GPIO 19` | Format card FAT32 |
| **DHT22** *(optional fallback)* | VCC / GND / DATA | `3V3` / `GND` / `GPIO 15` | Set `#define USE_DHT22 1` in `config.h` |
| **SCD41 CO₂** *(optional)* | VDD / GND / SDA / SCL | `3V3` / `GND` / `GPIO 21` / `GPIO 22` | Enable `ENABLE_CO2_SCD41 1` |

---

## 3. Flashing Firmware

1. Open `iot/esp32_firmware/` in **PlatformIO (VS Code)** or Arduino IDE.
2. Copy `config.example.h` → `config.h`.
3. Set `WIFI_SSID`, `WIFI_PASSWORD`, `BACKEND_BASE_URL`, `DEVICE_UID`, and `DEVICE_API_KEY` (generated via Dashboard → **IoT Monitoring → ESP32 Devices → Register**).
4. Upload to ESP32 and open Serial Monitor at `115200` baud to verify `[SD] microSD initialized`, `[WiFi] Connected`, and `[HTTP] POST ... -> 201`.

---

## 4. Calibration & Verification Procedure

- Compare SHT31 / DHT22 readings side-by-side against a calibrated reference hygrometer inside a stabilized box for 30 minutes before mounting.
- Expected accuracy: SHT31 **±0.2 °C / ±2% RH**; DHT22 **±0.5 °C / ±2–5% RH** (note DHT22 drifts faster near 95% RH).
- Mount ambient sensors at mid-rack height **away from direct misting nozzles, doorways, and heat sources**.
- Never submerge the SHT31 sensor body; mount it inside a breathable shield/PTFE-filtered opening outside the sealed electronics box.

---

## 5. Humid-Environment Maintenance Schedule

| Interval | Task |
|---|---|
| **Daily** | Glance at OLED display for plausible Temp/RH and verify `ON` status or expected queue count. |
| **Weekly** | Wipe condensation off IP65 box exterior; check sensor status badge in web dashboard. |
| **Bi-weekly** | Inspect cable glands, rubber lid gasket, and replace/recharge silica desiccant inside enclosure. |
| **Monthly** | Test offline resilience: switch off router for 15 minutes, confirm `Queue > 0` on OLED, restore Wi-Fi, verify readings appear in dashboard labeled `offline-synced`. |
| **Per Batch** | Sanitize DS18B20 stainless probe with 70% isopropyl alcohol before inserting into a new substrate block. |
| **Quarterly** | Re-check sensor readings against reference hygrometer; inspect power adapter cables for corrosion. |

---

## 6. Scaling from 1 Pilot Room to 3 Community Units

No platform redesign is required:
1. Create or enable each community unit in **Governance & Hardware → Production Units**.
2. Register one or more ESP32 nodes per unit under **IoT Monitoring → ESP32 Devices** (each gets a unique hashed `X-Device-Key`).
3. Create scoped `community_leader` and `data_entry` accounts assigned to each unit so cooperatives manage only their own records while ECUSTA-HLI monitors project-wide progress.

