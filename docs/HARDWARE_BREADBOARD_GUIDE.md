# INZIRA AI — Hardware Breadboard Guide (Physical Miniature Model)

**Canonical brand:** INZIRA AI / INZIRA Smart Mobility — `IZ` — *INZIRA AI — Smart Traffic & Emergency Corridor Control*  
**Version:** 1.0 — **Date:** Thursday, 26 November 2026  
**Status:** Bench-assembly guide for a low-voltage miniature model; not a certified traffic-signal installation.

This guide builds a tabletop model of the INZIRA AI emergency corridor: one ESP32-WROOM-32 reads an emergency pushbutton, transmits a LoRa packet, and drives a three-lamp signal head through a RED → ALL-RED → GREEN sequence with a 10-second watchdog. A second board (or a PC gateway) receives the packet and the INZIRA server displays it on `http://127.0.0.1:8000`.

---

## 1. Safety warnings — read before wiring

1. **Power off while wiring.** Disconnect USB and remove the supply before moving any jumper wire. Re-check the wiring with a multimeter before applying power.
2. **3.3 V only for the SX1278 / RFM95.** Connect the LoRa module's VCC to ESP32 `3V3`. **Never connect it to 5 V** — the radio can be permanently damaged.
3. **Attach the 433 MHz antenna before powering the LoRa module.** Transmitting without an antenna can damage the power amplifier and creates spurious emissions.
4. **Use a current-limited supply.** A USB port or bench supply limited to ~500 mA is sufficient for LEDs and radio. Do not power relays from the ESP32 pin.
5. **Common ground is mandatory.** ESP32, SX1278, LEDs and button must share one GND rail, otherwise logic levels and radio SPI will be unreliable.
6. **One 220 Ω resistor in series with each LED.** Never drive an LED directly from a GPIO pin.
7. **No mains / 220 V relay testing without a certified electrician.** The optional 2-channel relay section is for low-voltage demonstration only. Do not connect it to a real traffic light, mains load or public road equipment. A real installation requires ALL-RED interlocks, type approval and RURA/MININFRA safety sign-off.
8. **Bench use only.** Keep the assembly dry, on an insulated surface, and away from fuel, water and patient-care equipment.

---

## 2. Bill of materials

| # | Item | Qty | Notes |
|---:|---|---:|---|
| 1 | ESP32-WROOM-32 development board | 1–2 | One transmitter/controller; a second board is useful for RX tests |
| 2 | SX1278 / RFM95 433 MHz LoRa module | 1–2 | 3.3 V logic/power only; fitted with a 433 MHz antenna |
| 3 | LED — red | 1 | 5 mm, any standard colour/forward voltage |
| 4 | LED — yellow (amber) | 1 | Used for the caution state in manual tests |
| 5 | LED — green | 1 | Corridor-open indicator |
| 6 | 220 Ω resistor | 3 | One in series with **each** LED |
| 7 | Pushbutton (tactile, normally open) | 1 | Emergency trigger; uses internal `INPUT_PULLUP` |
| 8 | Breadboard (half-size or full-size) | 1 | Two power rails plus signal area |
| 9 | Jumper wires (male–male) | ~15 | Short wires for SPI and LED runs |
| 10 | USB cable (data-capable) | 1 | For flashing and serial monitoring |
| 11 | 2-channel relay module (optional) | 1 | RED + GREEN relay demonstration, low-voltage loads only |
| 12 | GPS NEO-6M module (optional) | 1 | Ambulance-unit position on the bench; UART `RX=16`, `TX=17` |
| 13 | Siren amplifier + small speaker / siren-sense input (optional) | 1 | Acoustic backup demonstration |
| 14 | Digital multimeter | 1 | Continuity, rail voltage and resistor checks |

---

## 3. Exact pinout

### 3.1 Traffic LEDs

| LED | ESP32 pin | Series component | Other leg |
|---|---|---|---|
| **Red** | **GPIO 25** | **220 Ω resistor** (GPIO 25 → resistor → LED anode) | Cathode → **GND** |
| **Yellow** | **GPIO 26** | **220 Ω resistor** (GPIO 26 → resistor → LED anode) | Cathode → **GND** |
| **Green** | **GPIO 27** | **220 Ω resistor** (GPIO 27 → resistor → LED anode) | Cathode → **GND** |

The flat side of a 5 mm LED is normally the cathode (−); the longer leg is the anode (+). Verify with the multimeter's diode test if uncertain.

### 3.2 SX1278 / RFM95 433 MHz (SPI)

| SX1278 / RFM95 pin | ESP32 pin | Note |
|---|---|---|
| **3.3V / VCC** | **3V3** | **Never 5 V** |
| **GND** | **GND** | Common ground with all modules |
| **SCK** | **GPIO 18** | SPI clock |
| **MISO** | **GPIO 19** | SPI master-in / slave-out |
| **MOSI** | **GPIO 23** | SPI master-out / slave-in |
| **NSS / CS** | **GPIO 5** | Chip select |
| **RST** | **GPIO 14** | Reset |
| **DIO0** | **GPIO 2** | TX-done / RX-done interrupt |

Attach the antenna before powering this module. SF7 / BW125 at 433.0 MHz is the INZIRA firmware context.

> **Pin-map note:** `firmware/README.md` records an older sketch convention (`INT=26`, `RED=26`, `GREEN=25`). This breadboard guide is the authoritative miniature-model map: `DIO0=2`, `RED=25`, `YELLOW=26`, `GREEN=27`. If you reuse an older sketch, update its `#define` values to match the tables above before powering the board.

### 3.3 Emergency button

| Connection | ESP32 pin | Mode | Logic |
|---|---|---|---|
| Pushbutton leg 1 | **GPIO 4** | `INPUT_PULLUP` | Unpressed = **HIGH**, pressed = **LOW** |
| Pushbutton leg 2 | **GND** | Common ground | Completes the circuit when pressed |

No external pull-up resistor is required because the ESP32 internal pull-up is enabled in the sketch.

---

## 4. Assembly sequence (numbered checklist)

1. [ ] Place the ESP32 and breadboard on a dry, non-conductive surface. **USB disconnected.**
2. [ ] Bridge the breadboard power rails if required and label them `3V3` and `GND`.
3. [ ] Run GND from ESP32 `GND` to the `-` rail; run `3V3` from ESP32 `3V3` to the `+` rail. Measure: the rails must read ≈3.3 V only after power is applied in step 11.
4. [ ] Seat the SX1278/RFM95 module. Connect **VCC → 3V3 only**, then **GND → GND**. Double-check that no wire touches 5 V.
5. [ ] Screw on / clip the 433 MHz **antenna before any LoRa power-up**.
6. [ ] Wire SPI: `SCK→18`, `MISO→19`, `MOSI→23`, `NSS→5`, `RST→14`, `DIO0→2`.
7. [ ] Insert three 220 Ω resistors. Wire `25 → resistor → RED anode`, `26 → resistor → YELLOW anode`, `27 → resistor → GREEN anode`.
8. [ ] Wire all three LED **cathodes → GND** rail. Confirm each LED has exactly one resistor in series.
9. [ ] Place the pushbutton across the signal area: one leg to **GPIO 4**, the other leg to **GND**.
10. [ ] Optional modules: NEO-6M to `RX=16`, `TX=17` plus 3.3 V/GND; siren-sense input to a free GPIO; relay IN pins to a separately powered relay module with common ground. Keep relay contacts away from mains.
11. [ ] With power still **off**, perform the multimeter continuity checks in Section 5.1. Only then connect USB and apply power.
12. [ ] Flash the illustrative sketch from Section 5 and open the Serial Monitor at 115200 baud.

### Simple ASCII wiring map

```
                ESP32-WROOM-32                 Breadboard / devices
              ┌──────────────────┐
   3V3  ──────┤ 3V3              ├──────────► (+) rail ──► SX1278 VCC (3.3V ONLY)
   GND  ──────┤ GND              ├──────────► (-) rail ──► SX1278 GND
               │                  │                    ├── LED cathodes (R/Y/G)
   GPIO25 ─────┤ GPIO25           ├──220Ω──────────────► RED anode
   GPIO26 ─────┤ GPIO26           ├──220Ω──────────────► YELLOW anode
   GPIO27 ─────┤ GPIO27           ├──220Ω──────────────► GREEN anode
   GPIO18 ─────┤ GPIO18 / SCK     ├────────────────────► SX1278 SCK
   GPIO19 ─────┤ GPIO19 / MISO    ├────────────────────► SX1278 MISO
   GPIO23 ─────┤ GPIO23 / MOSI    ├────────────────────► SX1278 MOSI
   GPIO5  ─────┤ GPIO5  / NSS     ├────────────────────► SX1278 NSS/CS
   GPIO14 ─────┤ GPIO14 / RST     ├────────────────────► SX1278 RST
   GPIO2  ─────┤ GPIO2  / DIO0    ├────────────────────► SX1278 DIO0
   GPIO4  ─────┤ GPIO4            ├────────────────────► BUTTON leg 1
   GND    ─────┤ GND              ├────────────────────► BUTTON leg 2 (pressed = LOW)

   433 MHz ANTENNA ──► SX1278 antenna connector (attach before power)

   Signal head sequence:  RED ──(ALL-RED 2 s)── GREEN ──(10 s no packet)── RED
```

---

## 5. Illustrative firmware snippet (benchmark only)

> **This sketch is illustrative and clearly labelled as such. It is not the flashed production firmware and has not been certified for roadside use.** It requires the Arduino `LoRa.h` library (or an equivalent RadioHead `RH_RF95` adaptation) and an "ESP32 Dev Module" board selection. Keep the 3.3 V and antenna rules above.

```cpp
// INZIRA AI — ILLUSTRATIVE BENCH SKETCH (not production firmware)
// Board: ESP32 Dev Module. Radio: SX1278/RFM95, 433.0 MHz, SF7, BW125.
#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>

// Breadboard map from this guide (authoritative for the miniature model)
static const int PIN_RED    = 25;
static const int PIN_YELLOW = 26;
static const int PIN_GREEN  = 27;
static const int PIN_BUTTON = 4;    // INPUT_PULLUP, pressed = LOW
static const int PIN_SCK    = 18;
static const int PIN_MISO   = 19;
static const int PIN_MOSI   = 23;
static const int PIN_NSS    = 5;
static const int PIN_RST    = 14;
static const int PIN_DIO0   = 2;

static const uint8_t PACKET_MAGIC = 0x9A;   // INZIRA packet marker
static const unsigned long WATCHDOG_MS = 10000; // no valid packet -> RED

unsigned long lastPacket = 0;
int seq = 1;
bool buttonLatched = false;

void setLights(bool red, bool yellow, bool green) {
  digitalWrite(PIN_RED,    red    ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_GREEN,  green  ? HIGH : LOW);
}

// RED -> ALL-RED (2 s) -> GREEN, matching the controller safety transition.
// On this single miniature head, ALL-RED means RED asserted, GREEN removed,
// YELLOW off. With relays, green is de-energised for the full 2 s first.
void openCorridor() {
  setLights(true, false, false);   // RED
  delay(2000);                     // ALL-RED transition (2 s)
  setLights(false, false, true);   // GREEN
  lastPacket = millis();
}

void sendEmergencyPacket() {
  // JSON fields required by the INZIRA UDP gateway / Hub:
  // {id, lat, lon, heading, emergency, seq}
  char payload[256];
  snprintf(payload, sizeof(payload),
           "{\"id\":\"AMB_01\",\"lat\":-1.9451,\"lon\":30.0619,"
           "\"heading\":0,\"emergency\":true,\"seq\":%d}", seq++);

  LoRa.beginPacket();
  LoRa.write(PACKET_MAGIC);        // leading 0x9A packet marker
  LoRa.print(payload);
  LoRa.endPacket();
  Serial.print("TX 0x9A: "); Serial.println(payload);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  setLights(true, false, false);   // start safely at RED

  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_NSS);
  LoRa.setPins(PIN_NSS, PIN_RST, PIN_DIO0);
  if (!LoRa.begin(433E6)) {
    Serial.println("LoRa init FAILED — check wiring and 3.3 V");
    while (true) { delay(1000); }  // fail closed, keep RED
  }
  LoRa.setSpreadingFactor(7);      // SF7 if available in your library build
  Serial.println("LoRa ready: 433 MHz, SF7, BW125");
  lastPacket = millis();
}

void loop() {
  bool pressed = (digitalRead(PIN_BUTTON) == LOW);
  if (pressed && !buttonLatched) {
    buttonLatched = true;          // send once per press (simple debounce latch)
    sendEmergencyPacket();
    openCorridor();                // local demonstration of the green wave
  } else if (!pressed) {
    buttonLatched = false;
  }

  // Receive path: second board or gateway can acknowledge/inject a packet.
  int packetSize = LoRa.parsePacket();
  if (packetSize > 0) {
    uint8_t magic = LoRa.read();
    if (magic == PACKET_MAGIC) {
      String body = "";
      while (LoRa.available()) body += (char)LoRa.read();
      int rssi = LoRa.packetRssi();
      Serial.print("RX 0x9A: "); Serial.print(body);
      Serial.print(" | RSSI "); Serial.print(rssi); Serial.println(" dBm");
      if (body.indexOf("\"emergency\":true") >= 0) openCorridor();
    }
  }

  // Fail-safe: 10 s without a valid packet returns to RED / normal timing.
  if (millis() - lastPacket > WATCHDOG_MS) {
    setLights(true, false, false);
    lastPacket = millis();         // avoid hammering the output every loop
    Serial.println("Watchdog: no packet for 10 s — returned to RED");
  }

  // Optional manual LED sequence check with a second button on a free pin:
  // RED -> ALL-RED 2 s -> GREEN can also be triggered by openCorridor().
}
```

For an ArduinoJson-based controller variant, parse the JSON body into fields `id`, `lat`, `lon`, `heading`, `emergency`, `seq`; the packet marker remains `0x9A`. RadioHead users can substitute `RH_RF95` with the same pin map and 433E6/SF7/BW125 settings.

---

## 6. Testing procedure

### 6.1 Continuity and power checks (power OFF)

| Check | Expected result |
|---|---|
| GND rail to every module/button ground | Near 0 Ω continuity |
| SX1278 VCC rail | Connected to `3V3`, **not** 5 V; near 0 Ω to the 3V3 pin |
| Each LED anode path | One 220 Ω resistor between GPIO and anode; near 0 Ω across the wire runs |
| GPIO 4 to button leg 1; other leg to GND | Near 0 Ω on each path |
| Adjacent breadboard rows | No unintended shorts between `+` and `-` rails or SPI lines |
| After power-on, measured 3V3 rail | ≈3.3 V (typical 3.25–3.40 V) |

### 6.2 LED blink / signal sequence

1. Upload the illustrative sketch and open Serial Monitor (115200 baud).
2. On power-up, RED must be on and GREEN off.
3. Press the button: RED stays on for the 2 s ALL-RED transition, then GREEN turns on. The sketch logs the transmitted packet containing `"emergency":true`.
4. Release and wait 10 seconds without a new packet: GREEN must return to RED and the log must show `Watchdog: no packet for 10 s — returned to RED`.
5. If a relay module is attached, verify with a multimeter (not mains) that the green output is de-energised during the 2 s transition.

### 6.3 LoRa TX/RX checks

- **Two boards:** flash the sketch on both. Press the button on board A; board B should print `RX 0x9A` with the JSON body and an RSSI value, then run the LED sequence.
- **Board + PC gateway:** a Raspberry Pi or ESP32 with a LoRa module can forward received packet JSON to the INZIRA server as UDP on port 5005. The server accepts `{id, lat, lon, heading, emergency, seq}` and sets `type: emergency_unit` when `emergency` is true.

### 6.4 Button packet capture

Confirm the Serial Monitor shows exactly one `TX 0x9A` line per press. Repeated lines from a single press indicate a debounce problem; use the latch in the snippet or add a 50 ms delay. Confirm `seq` increments and that `emergency` is `true`.

### 6.5 RSSI check

Read `LoRa.packetRssi()` on the receiver. A strong bench link is typically better than about −70 dBm; values approaching −100 dBm or packet loss indicate antenna, distance or obstructions. Note the value alongside the test: the dashboard displays `lora_rssi` (for example `-74 dBm (MESH OK)`).

### 6.6 Green-wave timing and fail-safe

| Test | Action | Expected |
|---|---|---|
| ALL-RED timing | Trigger `openCorridor()` and time RED before GREEN | 2 s transition; never RED and GREEN simultaneously on conflicting circuits |
| Green hold | Send packets while the corridor is active | Green remains until packets stop or the watchdog expires |
| Packet-loss fallback | Stop transmitting for >10 s | Return to RED / normal timing |
| Siren backup (optional) | Fire the siren-sense GPIO while radio is silent | Backup green-wave path engaged; log `SIREN_BACKUP` on the server |

### 6.7 Observing the result on the INZIRA dashboard

Start the server with simulation and the UDP gateway enabled:

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"
py -3 main.py --simulate
# open http://127.0.0.1:8000 in a browser
```

Inject a test packet through the UDP gateway from another terminal:

```powershell
py -3 -c "import socket,json; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); d=json.dumps({'id':'AMB_01','lat':-1.9451,'lon':30.0619,'heading':0,'emergency':True,'seq':1}).encode(); s.sendto(d,('127.0.0.1',5005)); print('sent')"
```

Alternatively use FastAPI mode with `INZIRA_SIMULATE=1` and (if UDP is not needed) `INZIRA_NO_UDP=1`. In the dashboard, confirm: `GREEN DURATION` is displayed (never "GREEN SEASON" or `undefined`), a `LORA V2X` log shows `Packet 0x9A -> Green Wave locked ahead of ...`, the corridor strip advances, and the ER 912 banner shows `Trauma Unit arriving in N min — Gate cleared`. The console should show zero errors.

---

## 7. Troubleshooting

| Symptom | Likely cause | Corrective action |
|---|---|---|
| No LED lights | Missing GND, reversed LED polarity, wrong GPIO, or resistor not seated | Check cathode → GND, anode → resistor → GPIO; verify with diode test and `digitalWrite` test |
| LED very dim or GPIO resets | Missing/too-large resistor or board brownout | Use the specified 220 Ω; check supply current and common ground |
| `LoRa init FAILED` | Wrong pin map, no 3.3 V, bad SPI wiring, or module not seated | Confirm `NSS=5`, `RST=14`, `DIO0=2`, `SCK=18`, `MISO=19`, `MOSI=23`; measure VCC = 3.3 V |
| Packet not received | Antenna missing/loose, different frequency/SF/BW, magic byte mismatch, or receiver not in RX mode | Attach 433 MHz antenna; both ends at 433E6/SF7/BW125; check `0x9A` prefix and Serial logs |
| RSSI weak / intermittent | Distance, walls, poor antenna, or supply noise | Shorten bench distance, reposition antenna, add decoupling near radio VCC, re-measure RSSI |
| Button always triggered | Floating input (pull-up not enabled) or wire shorted to GND permanently | Confirm `INPUT_PULLUP`, pressed = LOW; check button legs are across GPIO4 and GND, not bypassed |
| Button never triggers | Wrong GPIO, button wired to 3V3 instead of GND, latch stuck | Verify GPIO 4 and GND connection; ensure `buttonLatched` resets when released |
| Green stays on after packet loss | `lastPacket` refreshed by unrelated traffic or watchdog skipped | Only refresh `lastPacket` for valid `0x9A`/emergency packets; verify the 10 s branch executes |
| ESP32 brownout / random reboot | Drawing relay or LED current from GPIO/supply under capacity | Power relays from a separate supply with common ground; use a current-limited 5 V→3.3 V path rated for the board |
| Dashboard shows no UDP packet | Server started with `--no-udp` / `INZIRA_NO_UDP=1`, wrong port, or JSON malformed | Enable UDP 5005; send valid JSON with `emergency:true`; check the server terminal for `bad packet ignored` |

---

## 8. Compliance note

433 MHz LoRa operation, module type approval, transmit power, duty cycle and antenna limits are regulated. Before any Kigali field trial or roadside installation, obtain RURA spectrum/type-approval guidance and written safety authorisation; use surveyed junction coordinates and approach bearings rather than the demo values bundled in the software; and have a certified electrician approve all signal and relay wiring, including ALL-RED interlocks and fail-safe red on lost communications. This bench guide covers a low-voltage miniature model only and makes no representation of regulatory compliance. The canonical platform identity for any submission is **INZIRA AI** / **INZIRA Smart Mobility** (`IZ`), not any similarly named organisation.

**Related document:** `docs/INZIRA_AI_THESIS_AND_ROI.md` — thesis, architecture, validation results and five-year ROI model.
