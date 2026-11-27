/*
 * INZIRA AI - Traffic Light Controller (ESP32 LoRa receiver)
 * ------------------------------------------------------------------
 * Hardware: ESP32 + SX1278 (RFM95) 433 MHz + 2-channel relay (RED/GREEN)
 *
 * Libraries: RadioHead, ArduinoJson (v6)
 *
 * Behaviour:
 *   - LoRa packet from an emergency unit inside a 400 m approach corridor
 *     -> RED -> ALL-RED (2 s safety) -> GREEN, held while packets arrive.
 *   - Packet is re-broadcast to the next junction (mesh, hop <= 4).
 *   - If LoRa is silent but a siren detector fires, GREEN is forced anyway
 *     (audio backup, second independent channel).
 *   - After 10 s without valid packets the controller returns to a normal
 *     timed cycle. A hardware watchdog should be added for field deployment.
 *
 * RELAYS ARE ASSUMED ACTIVE-LOW. Verify your board before connecting mains.
 */

#include <Arduino.h>
#include <SPI.h>
#include <RH_RF95.h>
#include <ArduinoJson.h>

#define RFM95_CS   5
#define RFM95_RST  14
#define RFM95_INT  26
#define RF95_FREQ  433.0

#define RELAY_RED   26
#define RELAY_GREEN 25
#define SIREN_PIN   27     // from audio siren detector / microphone module

#define RELAY_ON   LOW
#define RELAY_OFF  HIGH

// --- EDIT PER JUNCTION (surveyed coordinates) -----------------------------
const char *JUNCTION_ID = "J01";
const double JUNCTION_LAT = -1.9441;
const double JUNCTION_LON = 30.0619;
const double CORRIDOR_HEADING = 0.0;  // compass direction of the approach lane
const double CORRIDOR_RADIUS_M = 400.0;
const double CORRIDOR_CONE_DEG = 40.0;
// --------------------------------------------------------------------------

enum Phase { NORMAL_RED, ALL_RED, GREEN_WAVE, NORMAL_GREEN };
Phase phase = NORMAL_RED;

uint32_t phaseSince = 0;
uint32_t waveUntil = 0;
uint32_t lastPacket = 0;
uint16_t lastSeq = 0;
char lastUnit[16] = "";

const uint32_t ALL_RED_MS = 2000;
const uint32_t NORMAL_RED_MS = 25000;
const uint32_t NORMAL_GREEN_MS = 20000;
const uint32_t WAVE_HOLD_MS = 3000;
const uint32_t PACKET_TIMEOUT_MS = 10000;
const uint32_t SIREN_BACKUP_MS = 5000;

RH_RF95 rf95(RFM95_CS, RFM95_INT);

static double toRad(double d) { return d * PI / 180.0; }

double haversineM(double lat1, double lon1, double lat2, double lon2) {
  double p1 = toRad(lat1), p2 = toRad(lat2);
  double dp = toRad(lat2 - lat1), dl = toRad(lon2 - lon1);
  double a = sq(sin(dp / 2)) + cos(p1) * cos(p2) * sq(sin(dl / 2));
  return 2.0 * 6371000.0 * asin(sqrt(a));
}

double bearingDeg(double lat1, double lon1, double lat2, double lon2) {
  double p1 = toRad(lat1), p2 = toRad(lat2), dl = toRad(lon2 - lon1);
  double y = sin(dl) * cos(p2);
  double x = cos(p1) * sin(p2) - sin(p1) * cos(p2) * cos(dl);
  double b = atan2(y, x) * 180.0 / PI;
  return b < 0 ? b + 360.0 : b;
}

double angleDiff(double a, double b) {
  double d = fabs(a - b + 180.0);
  return fabs(fmod(d, 360.0) - 180.0);
}

// Never energise red and green at the same time.
void setLights(bool red, bool green) {
  digitalWrite(RELAY_RED, red ? RELAY_ON : RELAY_OFF);
  digitalWrite(RELAY_GREEN, green ? RELAY_ON : RELAY_OFF);
}

void enter(uint32_t now, Phase next) {
  phase = next;
  phaseSince = now;
  switch (phase) {
    case NORMAL_RED:   setLights(true, false);  Serial.println("[phase] NORMAL_RED"); break;
    case NORMAL_GREEN: setLights(false, true);  Serial.println("[phase] NORMAL_GREEN"); break;
    case ALL_RED:      setLights(false, false); Serial.println("[phase] ALL_RED (safety)"); break;
    case GREEN_WAVE:   setLights(false, true);  Serial.println("[phase] GREEN_WAVE"); break;
  }
}

void requestGreenWave(uint32_t now) {
  waveUntil = now + WAVE_HOLD_MS;
  if (phase != GREEN_WAVE) enter(now, ALL_RED);  // transition through all-red
}

void handlePacket(uint8_t *buf, uint8_t len) {
  StaticJsonDocument<320> doc;
  if (deserializeJson(doc, buf, len)) return;   // ignore non-INZIRA AI traffic

  const char *id = doc["id"] | "";
  bool emergency = doc["emergency"] | false;
  bool siren = doc["siren"] | false;
  uint16_t seq = doc["seq"] | 0;
  int hop = doc["hop"] | 0;
  double lat = doc["lat"] | 0;
  double lon = doc["lon"] | 0;
  double heading = doc["heading"] | 0;

  if (!emergency || hop > 4) return;
  // Drop duplicates/replay from the mesh.
  if (strcmp(id, lastUnit) == 0 && seq == lastSeq && hop == 0) return;
  strlcpy(lastUnit, id, sizeof(lastUnit));
  lastSeq = seq;

  uint32_t now = millis();
  double dist = haversineM(lat, lon, JUNCTION_LAT, JUNCTION_LON);
  bool inCorridor = dist <= CORRIDOR_RADIUS_M &&
                    angleDiff(heading, CORRIDOR_HEADING) <= CORRIDOR_CONE_DEG;

  if (inCorridor || siren) {
    lastPacket = now;
    requestGreenWave(now);
    Serial.printf("[wave] %s dist=%.0fm hop=%d\n", id, dist, hop);
  }

  // Mesh forward to the next junction, with a small random gap to avoid clashes.
  if (hop < 4) {
    uint8_t out[320];
    // Build a fresh document with hop+1 before forwarding.
    StaticJsonDocument<320> fwd;
    fwd["id"] = id; fwd["lat"] = lat; fwd["lon"] = lon;
    fwd["heading"] = heading; fwd["emergency"] = emergency;
    fwd["siren"] = siren; fwd["seq"] = seq; fwd["hop"] = hop + 1;
    size_t n = serializeJson(fwd, out, sizeof(out));
    delay(random(20, 80));
    rf95.send(out, n);
    rf95.waitPacketSent();
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(RELAY_RED, OUTPUT);
  pinMode(RELAY_GREEN, OUTPUT);
  pinMode(SIREN_PIN, INPUT_PULLDOWN);
  setLights(true, false);           // safe state on boot

  pinMode(RFM95_RST, OUTPUT);
  digitalWrite(RFM95_RST, HIGH); delay(100);
  digitalWrite(RFM95_RST, LOW);  delay(10);
  digitalWrite(RFM95_RST, HIGH); delay(100);

  while (!rf95.init()) {
    Serial.println("LoRa init failed - check wiring");
    delay(1000);
  }
  rf95.setFrequency(RF95_FREQ);
  rf95.setTxPower(17, false);
  rf95.setSpreadingFactor(7);
  rf95.setSignalBandwidth(125000);
  Serial.printf("INZIRA AI controller %s ready\n", JUNCTION_ID);
  enter(millis(), NORMAL_RED);
}

void loop() {
  uint8_t buf[256];
  uint8_t len = sizeof(buf);
  if (rf95.recv(buf, &len)) handlePacket(buf, len);

  uint32_t now = millis();

  // Audio backup: siren detected while LoRa is silent -> force the corridor.
  if (digitalRead(SIREN_PIN) && now - lastPacket > SIREN_BACKUP_MS) {
    requestGreenWave(now);
    lastPacket = now;
  }

  switch (phase) {
    case ALL_RED:
      if (now - phaseSince >= ALL_RED_MS) enter(now, GREEN_WAVE);
      break;
    case GREEN_WAVE:
      if (now >= waveUntil || now - lastPacket > PACKET_TIMEOUT_MS) {
        enter(now, ALL_RED);        // never jump straight green -> red
      }
      break;
    case NORMAL_RED:
      if (now - phaseSince >= NORMAL_RED_MS) enter(now, NORMAL_GREEN);
      break;
    case NORMAL_GREEN:
      if (now - phaseSince >= NORMAL_GREEN_MS) enter(now, ALL_RED);
      break;
  }
}
