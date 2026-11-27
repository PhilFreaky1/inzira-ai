/*
 * INZIRA AI - Ambulance / Police Unit (ESP32 transmitter)
 * ---------------------------------------------------------------
 * Hardware: ESP32 + NEO-6M GPS + SX1278 (RFM95) 433 MHz + optional siren GPIO
 *
 * Libraries (Arduino IDE Library Manager):
 *   - RadioHead (RH_RF95)
 *   - TinyGPS++
 *
 * Sends one JSON packet per second. The packet travels over LoRa, NOT over
 * the internet, so the green wave keeps working when mobile data is down.
 *
 * NOTE: confirm 433 MHz operation and power limits with RURA before deployment.
 */

#include <Arduino.h>
#include <SPI.h>
#include <RH_RF95.h>
#include <TinyGPS++.h>
#include <HardwareSerial.h>

#define RFM95_CS   5
#define RFM95_RST  14
#define RFM95_INT  26
#define RF95_FREQ  433.0
#define GPS_RX     16
#define GPS_TX     17
#define SIREN_PIN  25     // HIGH when the audio siren amplifier is active

#define UNIT_ID    "AMB_01"

RH_RF95 rf95(RFM95_CS, RFM95_INT);
TinyGPSPlus gps;
HardwareSerial gpsSerial(1);

uint32_t seq = 0;
uint32_t lastSend = 0;
double lastLat = 0, lastLon = 0;

void setup() {
  Serial.begin(115200);

  pinMode(RFM95_RST, OUTPUT);
  pinMode(SIREN_PIN, INPUT_PULLDOWN);
  digitalWrite(RFM95_RST, HIGH);
  delay(100);
  digitalWrite(RFM95_RST, LOW);
  delay(10);
  digitalWrite(RFM95_RST, HIGH);
  delay(100);

  while (!rf95.init()) {
    Serial.println("LoRa init failed - check wiring");
    delay(1000);
  }
  rf95.setFrequency(RF95_FREQ);
  rf95.setTxPower(17, false);       // adjust to local regulation + antenna
  rf95.setSpreadingFactor(7);       // SF7 = low latency for emergency corridor
  rf95.setSignalBandwidth(125000);
  rf95.setCodingRate4(5);
  Serial.println("INZIRA AI ambulance unit ready");

  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
}

void loop() {
  while (gpsSerial.available() > 0) {
    gps.encode(gpsSerial.read());
  }

  if (millis() - lastSend >= 1000) {
    lastSend = millis();

    // Keep last known position if the GPS fix drops (tunnels, tall buildings).
    if (gps.location.isValid()) {
      lastLat = gps.location.lat();
      lastLon = gps.location.lng();
    }

    char packet[256];
    snprintf(packet, sizeof(packet),
      "{\"id\":\"%s\",\"lat\":%.6f,\"lon\":%.6f,\"speed\":%.1f,"
      "\"heading\":%.1f,\"emergency\":true,\"siren\":%s,"
      "\"gps_valid\":%s,\"seq\":%lu}",
      UNIT_ID,
      lastLat, lastLon,
      gps.location.isValid() ? gps.speed.kmph() : 0.0,
      gps.location.isValid() ? gps.course.deg() : 0.0,
      digitalRead(SIREN_PIN) ? "true" : "false",
      gps.location.isValid() ? "true" : "false",
      (unsigned long)seq++
    );

    rf95.send((uint8_t *)packet, strlen(packet));
    rf95.waitPacketSent();
    Serial.println(packet);
  }
}
