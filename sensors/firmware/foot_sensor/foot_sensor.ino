/*
 * foot_sensor.ino  —  ESP32 + MPU6050 foot unit (one per foot)
 *
 * Reads the MPU6050 at exactly 500 Hz and streams UDP JSON packets of
 * 25 samples (20 packets/s) to the laptop:
 *   {"foot": "L", "seq": 1042, "samples": [[t_us,ax,ay,az,gx,gy,gz], ...]}
 *   ax/ay/az in g, gx/gy/gz in deg/s, t_us = micros() when the sample was read.
 *
 * Architecture (two FreeRTOS tasks, both on core 1):
 *   samplerTask (priority 5)  : micros()-scheduled I2C reads -> fills 25-sample
 *                               blocks -> pushes them into a queue.
 *   loop()      (priority 1)  : takes blocks from the queue -> builds JSON ->
 *                               sends UDP; also Wi-Fi reconnect, LED, Serial stats.
 * Wi-Fi/UDP calls can block for milliseconds, so they never run inside the
 * timing-critical sampler; the queue decouples the two.
 *
 * Board: "ESP32 Dev Module" (DevKit V1). Works with ESP32 Arduino core 2.x and 3.x.
 * No external libraries: the MPU6050 is configured through its registers.
 */

#include <WiFi.h>
#include <WiFiUdp.h>
#include <Wire.h>

// ============================ USER CONFIG ===================================
#include "secrets.h"   // WIFI_SSID, WIFI_PASSWORD, LAPTOP_IP
const uint16_t LAPTOP_PORT = 5005;
const char FOOT[]         = "R";                // "L" or "R" — only the right foot is in use for now

// Lower this (e.g. WIFI_POWER_15dBm or WIFI_POWER_11dBm) if the board browns out
// when Wi-Fi starts. 19.5 dBm = max range.
const wifi_power_t WIFI_TX_POWER = WIFI_POWER_19_5dBm;
// ============================================================================

// ---------------------------- Hardware --------------------------------------
const uint8_t MPU_ADDR = 0x68;      // AD0 low on GY-521
const int SDA_PIN = 21;
const int SCL_PIN = 22;
const int LED_PIN = 2;              // onboard blue LED on DevKit V1

// ---------------------------- MPU6050 registers -----------------------------
const uint8_t REG_SMPLRT_DIV   = 0x19;
const uint8_t REG_CONFIG       = 0x1A;
const uint8_t REG_GYRO_CONFIG  = 0x1B;
const uint8_t REG_ACCEL_CONFIG = 0x1C;
const uint8_t REG_ACCEL_XOUT_H = 0x3B;
const uint8_t REG_PWR_MGMT_1   = 0x6B;
const uint8_t REG_WHO_AM_I     = 0x75;

// DLPF_CFG = 1 -> accel 184 Hz / gyro 188 Hz bandwidth, ~2 ms delay.
// Below the 250 Hz Nyquist limit of 500 Hz sampling, but wide enough to keep
// the sharp spike of a kick. (Use 2 = ~94 Hz if the data looks too noisy.)
const uint8_t DLPF_CFG = 1;
// SMPLRT_DIV = 0 -> internal rate 1 kHz (2x our poll rate), so every 500 Hz
// read gets a fresh sample instead of occasionally re-reading a stale one.
const uint8_t SMPLRT_DIV = 0;
const uint8_t GYRO_FS_2000DPS = 0x18;   // FS_SEL = 3
const uint8_t ACCEL_FS_16G    = 0x18;   // AFS_SEL = 3
const float ACCEL_LSB_PER_G   = 2048.0f;  // datasheet sensitivity at +/-16 g
const float GYRO_LSB_PER_DPS  = 16.4f;    // datasheet sensitivity at +/-2000 dps

// ---------------------------- Timing / packets -------------------------------
const uint32_t SAMPLE_PERIOD_US   = 2000;   // 500 Hz
const int      SAMPLES_PER_PACKET = 25;     // -> 20 packets/s
const int      QUEUE_DEPTH        = 20;     // 1 s of buffering if Wi-Fi stalls
const uint32_t RESYNC_IF_LATE_US  = 20000;  // if >20 ms behind, stop trying to catch up
const uint32_t SPIN_THRESHOLD_US  = 1200;   // sleep if more than this remains, else busy-wait

struct RawSample {
  uint32_t t_us;
  int16_t  a[3];
  int16_t  g[3];
};

struct Block {
  uint32_t  seq;
  RawSample s[SAMPLES_PER_PACKET];
};

// ---------------------------- Globals ---------------------------------------
QueueHandle_t blockQueue;
WiFiUDP udp;
IPAddress laptopIp;
float gyroOffset[3] = {0, 0, 0};      // raw LSB, from boot calibration

// Counters: each is written by exactly one task (32-bit writes are atomic on ESP32)
volatile uint32_t samplesRead   = 0;  // sampler
volatile uint32_t i2cErrors     = 0;  // sampler
volatile uint32_t mpuReinits    = 0;  // sampler
volatile uint32_t queueDrops    = 0;  // sampler: block lost because queue was full
volatile uint32_t resyncs       = 0;  // sampler: fell >20 ms behind schedule
volatile uint32_t maxLateUs     = 0;  // sampler: worst lateness since last print
uint32_t packetsSent = 0;             // loop
uint32_t sendFails   = 0;             // loop
uint32_t netDrops    = 0;             // loop: block discarded because Wi-Fi was down
uint32_t reconnects  = 0;             // loop

static char jsonBuf[2048];

// ============================ MPU6050 helpers ===============================
bool writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

bool readRegs(uint8_t reg, uint8_t* buf, uint8_t len) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;       // repeated start
  if (Wire.requestFrom((uint8_t)MPU_ADDR, len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

bool initMPU() {
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);                // 400 kHz fast mode: 14-byte read ~0.4 ms
  Wire.setTimeOut(5);                   // ms — don't hang forever on a bad bus

  if (!writeReg(REG_PWR_MGMT_1, 0x80)) return false;   // device reset
  delay(100);
  if (!writeReg(REG_PWR_MGMT_1, 0x01)) return false;   // wake, clock = PLL with X gyro (more stable than internal 8 MHz)
  delay(50);

  uint8_t who = 0;
  readRegs(REG_WHO_AM_I, &who, 1);
  if (who != 0x68) {
    // Many GY-521 clones report 0x70/0x72/0x98 but behave the same.
    Serial.printf("[MPU] WHO_AM_I = 0x%02X (expected 0x68) — continuing, may be a clone\n", who);
  }

  bool ok = writeReg(REG_CONFIG, DLPF_CFG)
         && writeReg(REG_SMPLRT_DIV, SMPLRT_DIV)
         && writeReg(REG_GYRO_CONFIG, GYRO_FS_2000DPS)
         && writeReg(REG_ACCEL_CONFIG, ACCEL_FS_16G);
  if (!ok) return false;

  // Read back to prove the config actually landed
  uint8_t g = 0, a = 0;
  readRegs(REG_GYRO_CONFIG, &g, 1);
  readRegs(REG_ACCEL_CONFIG, &a, 1);
  if ((g & 0x18) != GYRO_FS_2000DPS || (a & 0x18) != ACCEL_FS_16G) {
    Serial.printf("[MPU] config readback mismatch: gyro=0x%02X accel=0x%02X\n", g, a);
    return false;
  }
  return true;
}

// One 14-byte burst read: accel XYZ, temperature, gyro XYZ.
// A burst read guarantees all 6 values come from the same internal sample.
bool readMPU(RawSample& s) {
  uint8_t b[14];
  if (!readRegs(REG_ACCEL_XOUT_H, b, 14)) return false;
  s.a[0] = (int16_t)((b[0]  << 8) | b[1]);
  s.a[1] = (int16_t)((b[2]  << 8) | b[3]);
  s.a[2] = (int16_t)((b[4]  << 8) | b[5]);
  // b[6], b[7] = temperature (unused)
  s.g[0] = (int16_t)((b[8]  << 8) | b[9]);
  s.g[1] = (int16_t)((b[10] << 8) | b[11]);
  s.g[2] = (int16_t)((b[12] << 8) | b[13]);
  return true;
}

// Wait until 'deadline' (micros). Sleep in 1-tick steps while far away so
// loop() gets CPU time, then busy-wait the last ~1 ms for microsecond accuracy.
void waitUntil(uint32_t deadline) {
  for (;;) {
    int32_t remaining = (int32_t)(deadline - micros());   // signed: handles micros() wrap
    if (remaining <= 0) return;
    if (remaining > (int32_t)SPIN_THRESHOLD_US) vTaskDelay(1);
  }
}

// ============================ Gyro calibration ==============================
// 2 s @ 500 Hz = 1000 samples. Mean = offset; std-dev tells us if it was moved.
bool calibrateGyro() {
  const int N = 1000;
  const float MAX_STD_DPS = 1.0f;     // more than this = someone moved the sensor
  double sum[3] = {0, 0, 0}, sumSq[3] = {0, 0, 0};
  int good = 0;
  uint32_t next = micros();
  RawSample s;

  for (int i = 0; i < N; i++) {
    waitUntil(next);
    next += SAMPLE_PERIOD_US;
    if (!readMPU(s)) continue;
    for (int k = 0; k < 3; k++) { sum[k] += s.g[k]; sumSq[k] += (double)s.g[k] * s.g[k]; }
    good++;
  }
  if (good < N * 0.9) { Serial.println("[CAL] too many I2C errors"); return false; }

  bool still = true;
  for (int k = 0; k < 3; k++) {
    double mean = sum[k] / good;
    double var  = sumSq[k] / good - mean * mean;
    double stdDps = sqrt(var > 0 ? var : 0) / GYRO_LSB_PER_DPS;
    gyroOffset[k] = (float)mean;
    Serial.printf("[CAL] gyro %c offset = %+.2f dps  (std %.2f dps)\n",
                  "XYZ"[k], mean / GYRO_LSB_PER_DPS, stdDps);
    if (stdDps > MAX_STD_DPS) still = false;
  }
  return still;
}

// ============================ Sampler task ==================================
void samplerTask(void*) {
  Block blk;
  int idx = 0;
  uint32_t seq = 0;
  uint32_t consecutiveErrors = 0;
  uint32_t next = micros() + SAMPLE_PERIOD_US;

  for (;;) {
    waitUntil(next);

    uint32_t now = micros();
    uint32_t late = now - next;
    if (late > maxLateUs) maxLateUs = late;
    if (late > RESYNC_IF_LATE_US) { next = now; resyncs++; }   // don't burst-read to catch up
    next += SAMPLE_PERIOD_US;      // fixed grid: average rate stays exactly 500 Hz

    RawSample& s = blk.s[idx];
    s.t_us = now;                  // timestamp at the moment the read starts
    if (!readMPU(s)) {
      i2cErrors++;
      if (++consecutiveErrors >= 50) {            // 100 ms of failures -> re-init the bus + sensor
        Wire.end();
        initMPU();
        mpuReinits++;
        consecutiveErrors = 0;
        next = micros() + SAMPLE_PERIOD_US;
      }
      continue;                    // skip this slot; the t_us gap shows it in the data
    }
    consecutiveErrors = 0;
    samplesRead++;

    if (++idx == SAMPLES_PER_PACKET) {
      blk.seq = seq++;             // seq assigned here, so ANY lost block shows as a seq gap
      if (xQueueSend(blockQueue, &blk, 0) != pdTRUE) queueDrops++;
      idx = 0;
    }
  }
}

// ============================ Networking ====================================
int buildJson(const Block& blk, char* buf, size_t cap) {
  int n = snprintf(buf, cap, "{\"foot\": \"%s\", \"seq\": %lu, \"samples\": [",
                   FOOT, (unsigned long)blk.seq);
  for (int i = 0; i < SAMPLES_PER_PACKET && n < (int)cap; i++) {
    const RawSample& s = blk.s[i];
    // 3 decimals for g (1 mg) and 1 decimal for dps (0.1 dps) match the sensor's
    // resolution/noise and keep the packet inside one Wi-Fi frame (~1.5 KB).
    n += snprintf(buf + n, cap - n, "%s[%lu,%.3f,%.3f,%.3f,%.1f,%.1f,%.1f]",
                  i ? "," : "",
                  (unsigned long)s.t_us,
                  s.a[0] / ACCEL_LSB_PER_G,
                  s.a[1] / ACCEL_LSB_PER_G,
                  s.a[2] / ACCEL_LSB_PER_G,
                  (s.g[0] - gyroOffset[0]) / GYRO_LSB_PER_DPS,
                  (s.g[1] - gyroOffset[1]) / GYRO_LSB_PER_DPS,
                  (s.g[2] - gyroOffset[2]) / GYRO_LSB_PER_DPS);
  }
  if (n < (int)cap) n += snprintf(buf + n, cap - n, "]}");
  return (n < (int)cap) ? n : -1;
}

void startWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);            // modem sleep adds 100+ ms latency and drops UDP bursts
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  WiFi.setTxPower(WIFI_TX_POWER);
}

const char* wifiStatusStr(wl_status_t s) {
  switch (s) {
    case WL_CONNECTED:      return "CONNECTED";
    case WL_NO_SSID_AVAIL:  return "NO_SSID (hotspot off / wrong name / 5GHz?)";
    case WL_CONNECT_FAILED: return "CONNECT_FAILED (wrong password?)";
    case WL_CONNECTION_LOST:return "CONNECTION_LOST";
    case WL_DISCONNECTED:   return "DISCONNECTED";
    case WL_IDLE_STATUS:    return "IDLE";
    default:                return "OTHER";
  }
}

// ============================ setup / loop ==================================
void setup() {
  Serial.begin(115200);
  delay(200);
  pinMode(LED_PIN, OUTPUT);
  Serial.printf("\n=== Foot sensor %s ===\n", FOOT);

  if (!laptopIp.fromString(LAPTOP_IP)) {
    Serial.printf("[CFG] LAPTOP_IP '%s' is not a valid IP!\n", LAPTOP_IP);
  }

  // 1) Sensor
  while (!initMPU()) {
    Serial.println("[MPU] init failed — check wiring (SDA=21, SCL=22, VCC=3V3). Retrying...");
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(500);
  }
  Serial.println("[MPU] OK: +/-16 g, +/-2000 dps, DLPF 184 Hz, I2C 400 kHz");

  // 2) Gyro calibration BEFORE Wi-Fi: Wi-Fi start-up causes current spikes,
  //    and the user is most likely to be holding still right after power-on.
  digitalWrite(LED_PIN, HIGH);     // solid LED = calibrating, keep still
  Serial.println("[CAL] Hold still for 2 seconds...");
  bool calOk = false;
  for (int attempt = 1; attempt <= 3 && !calOk; attempt++) {
    calOk = calibrateGyro();
    if (!calOk) Serial.printf("[CAL] movement detected, retry %d/3\n", attempt);
  }
  if (!calOk) Serial.println("[CAL] WARNING: using offsets from a noisy calibration");
  digitalWrite(LED_PIN, LOW);

  // 3) Start sampling (data is queued even before Wi-Fi is up)
  blockQueue = xQueueCreate(QUEUE_DEPTH, sizeof(Block));
  xTaskCreatePinnedToCore(samplerTask, "sampler", 4096, nullptr, 5, nullptr, 1);

  // 4) Wi-Fi
  startWiFi();
  Serial.printf("[WIFI] connecting to '%s', sending to %s:%u\n", WIFI_SSID, LAPTOP_IP, LAPTOP_PORT);
}

void loop() {
  static uint32_t lastReconnectMs = 0, lastLedMs = 0, lastPrintMs = 0;
  static uint32_t lastSamples = 0, lastPackets = 0;
  static bool wasConnected = false;
  uint32_t nowMs = millis();
  bool connected = (WiFi.status() == WL_CONNECTED);

  // ---- Send any finished blocks ----
  Block blk;
  while (xQueueReceive(blockQueue, &blk, 0) == pdTRUE) {
    if (!connected) { netDrops++; continue; }   // drain so data is fresh after reconnect
    int len = buildJson(blk, jsonBuf, sizeof(jsonBuf));
    if (len < 0) { sendFails++; continue; }
    if (udp.beginPacket(laptopIp, LAPTOP_PORT) &&
        udp.write((const uint8_t*)jsonBuf, len) == (size_t)len &&
        udp.endPacket()) {
      packetsSent++;
    } else {
      sendFails++;
    }
  }

  // ---- Wi-Fi reconnect (non-blocking) ----
  if (connected && !wasConnected) {
    Serial.printf("[WIFI] connected, ESP32 IP = %s, RSSI = %d dBm\n",
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());
  }
  wasConnected = connected;
  if (!connected && nowMs - lastReconnectMs > 8000) {
    // Built-in auto-reconnect usually works; this is the backup if it gets stuck.
    lastReconnectMs = nowMs;
    reconnects++;
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }

  // ---- LED: fast blink = connecting, slow blink = streaming ----
  uint32_t half = connected ? 500 : 100;
  if (nowMs - lastLedMs >= half) {
    lastLedMs = nowMs;
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
  }

  // ---- Serial status once per second ----
  if (nowMs - lastPrintMs >= 1000) {
    float dt = (nowMs - lastPrintMs) / 1000.0f;
    uint32_t s = samplesRead, p = packetsSent;
    float rate = (s - lastSamples) / dt;
    float pps  = (p - lastPackets) / dt;
    lastSamples = s; lastPackets = p; lastPrintMs = nowMs;

    Serial.printf("[%s] rate=%.1f Hz | pkts=%.1f/s total=%lu | drops q=%lu net=%lu fail=%lu | "
                  "i2cErr=%lu reinit=%lu resync=%lu maxLate=%luus | WiFi=%s",
                  FOOT, rate, pps, (unsigned long)p,
                  (unsigned long)queueDrops, (unsigned long)netDrops, (unsigned long)sendFails,
                  (unsigned long)i2cErrors, (unsigned long)mpuReinits, (unsigned long)resyncs,
                  (unsigned long)maxLateUs, wifiStatusStr(WiFi.status()));
    if (connected) Serial.printf(" ip=%s rssi=%d", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    Serial.println();
    maxLateUs = 0;
  }

  vTaskDelay(1);   // yield; sampler has higher priority anyway
}
