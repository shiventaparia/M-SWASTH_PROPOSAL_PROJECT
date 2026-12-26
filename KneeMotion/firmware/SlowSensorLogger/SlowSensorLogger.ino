// KneeMotion: slow diagnostic raw sensor logger for ESP32 and two MPU6050/MPU6500-compatible IMUs.
// Serial Monitor: 115200 baud. SDA=21, SCL=22; 3.3V only.
// THIGH AD0=GND (0x68), SHIN AD0=3.3V (0x69).
// Raw counts, +/-4g and +/-500 deg/s. No microphone or binary packets.
// NA means a missing/failed reading, NOT a measured zero.
#include <Wire.h>

const uint8_t THIGH = 0x68, SHIN = 0x69;
bool thighOK = false, shinOK = false;

bool writeReg(uint8_t addr, uint8_t reg, uint8_t value) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(value);
  int err = Wire.endTransmission();
  if (err != 0) Serial.printf("# Addr 0x%02X: write reg 0x%02X failed (%d)\n", addr, reg, err);
  return err == 0;
}

bool readRegs(uint8_t addr, uint8_t reg, uint8_t *data, uint8_t count) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, count) != count) return false;
  for (uint8_t i = 0; i < count; i++) data[i] = Wire.read();
  return true;
}

bool startMPU(uint8_t addr) {
  uint8_t who = 0;
  if (!readRegs(addr, 0x75, &who, 1)) {
    Serial.printf("# Addr 0x%02X: WHO_AM_I read failed\n", addr);
    return false;
  }
  if (who != 0x68 && who != 0x70) {
    Serial.printf("# Address 0x%02X: unsupported WHO_AM_I=0x%02X\n", addr, who);
    return false;
  }
  if (!writeReg(addr, 0x6B, 0x01)) return false; // Wake up
  delay(100);
  if (!writeReg(addr, 0x6C, 0x00) || // Enable all axes
      !writeReg(addr, 0x1A, 3) ||    // Gyroscope digital low-pass filter
      !writeReg(addr, 0x19, 0) ||
      !writeReg(addr, 0x1B, 8) ||    // Gyroscope: +/-500 deg/s
      !writeReg(addr, 0x1C, 8))      // Accelerometer: +/-4g
    return false;
  // MPU6500 has a separate accelerometer filter register.
  if (who == 0x70 && !writeReg(addr, 0x1D, 3)) return false;
  Serial.printf("# Address 0x%02X: WHO_AM_I=0x%02X (%s)\n",
                addr, who, who == 0x70 ? "MPU6500-compatible" : "MPU6050-compatible");
  return true;
}

bool printMPU(uint8_t addr, bool ready) {
  uint8_t data[14];
  if (!ready || !readRegs(addr, 0x3B, data, 14)) {
    Serial.print(",NA,NA,NA,NA,NA,NA");
    return false;
  }
  for (int i = 0; i < 7; i++) {
    if (i == 3) continue; // Skip temperature
    int16_t value = (int16_t)((uint16_t(data[2*i]) << 8) | data[2*i+1]);
    Serial.print(',');
    Serial.print(value);
  }
  return true;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22, 100000); // Slower I2C for breadboard bring-up
  Wire.setTimeOut(50);
  delay(1000);

  // Initialize once; loop retries failed sensors without resetting ESP32.
  thighOK = startMPU(THIGH);
  shinOK = startMPU(SHIN);
  Serial.print("# Thigh 0x68: ");
  Serial.println(thighOK ? "OK" : "INIT FAILED");
  Serial.print("# Shin 0x69: ");
  Serial.println(shinOK ? "OK" : "INIT FAILED");

  Serial.println("time_ms,thigh_ax,thigh_ay,thigh_az,thigh_gx,thigh_gy,thigh_gz,shin_ax,shin_ay,shin_az,shin_gx,shin_gy,shin_gz");
}

void loop() {
  static uint32_t last = 0, lastRetry = 0;
  static uint8_t thighFailures = 0, shinFailures = 0;
  uint32_t now = millis();
  if (now - lastRetry >= 2000) {
    lastRetry = now;
    if (!thighOK) {
      thighOK = startMPU(THIGH);
      thighFailures = 0;
    }
    if (!shinOK) {
      shinOK = startMPU(SHIN);
      shinFailures = 0;
    }
    now = millis();
  }
  if (now - last < 100) {
    delay(1);
    return;
  }
  last = now; // Approximately 10 samples per second
  Serial.print(now);
  bool thighReadOK = printMPU(THIGH, thighOK);
  delay(10); // Separate the thigh and shin I2C transactions
  bool shinReadOK = printMPU(SHIN, shinOK);
  Serial.println();
  // Reinitialize after three consecutive failed reads; preserve NA in the log.
  if (thighOK) {
    if (thighReadOK) thighFailures = 0;
    else if (++thighFailures >= 3) {
      thighOK = false;
      Serial.println("# 0x68 data reads failed; retrying initialization");
    }
  }
  if (shinOK) {
    if (shinReadOK) shinFailures = 0;
    else if (++shinFailures >= 3) {
      shinOK = false;
      Serial.println("# 0x69 data reads failed; retrying initialization");
    }
  }
}
