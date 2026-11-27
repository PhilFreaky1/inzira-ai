# INZIRA AI • Rwanda National Command — Thesis and Five-Year ROI

**Formal research report and business proposal for RURA, MININFRA, RNP and partner ministries**

---

## Title page

| Field | Entry |
|---|---|
| **Document title** | INZIRA AI • Rwanda National Command — Thesis and Five-Year Return on Investment |
| **Canonical brand** | **INZIRA AI** / **INZIRA Smart Mobility** |
| **Product identity** | Logo `IZ`; header `INZIRA AI — Smart Traffic & Emergency Corridor Control` |
| **Version** | 1.0 |
| **Date** | Thursday, 26 November 2026 |
| **Status** | **Prototype validated; production pending approvals** |
| **Document type** | University-defensible technical thesis + RURA/MININFRA discussion proposal |
| **Evidence base** | Local prototype in this repository: dependency-free Python stdlib server, browser dashboard, ESP32/LoRa firmware definitions, 26 automated tests; no field deployment and no live operator credentials |
| **Financial caveat** | All monetary figures are transparent discussion estimates, not audited financial advice, not a funding offer, and not certified carbon accounting |

> **Incamake nyacyo (Kinyarwanda):** INZIRA AI ni sisitemu y'amatara y'umuhanda isoma ubucucike bwa PCU (moto 0.4, imodoka 1.0, bisi 2.5, ikamyo 3.0), ikagurura inzira ku mbangukiragutabara binyuze kuri LoRa nta interineti, ikamenyesha Polisi ibyabaye bya ANPR, kandi ikagera kuri telephone isanzwe binyuze kuri USSD `*801#`. Itsinda ry'igihugu ririmo kumenyekanisha Irembo/RNP, ER/SAMU 912 n'uhindura inzira (East/North/South). Prototype yatsinze ibizamini 26/26; gushyira mu muhanda bisaba ibyemezo bya RURA, amakuru y'agateganyo n'ubwemeranywa bwa politiki y'ibanga.

---

## Executive summary

INZIRA AI addresses a specifically Rwandan traffic-control problem: signal timing that ignores vehicle mix, emergency corridors that depend on cloud connectivity, and violation enforcement that happens only after the fact. The prototype in this repository demonstrates a single shared decision "Hub" that fuses PCU-weighted vision, LoRa emergency packets, acoustic siren fallback, ANPR-style plate events and four national service layers — USSD `*801#`, an Irembo/RNP-style verification ledger with appeals, hospital ER/SAMU 912 pre-notification, and a switchable East/North/South national corridor.

The contribution is not a claim of superior artificial intelligence in the abstract; it is the **combination** of (1) Rwanda-specific PCU weighting where motorbikes dominate, (2) an offline LoRa V2X corridor that does not require 4G, (3) evidence-led enforcement with a driver-visible reference number and appeal path, and (4) voice-first and basic-phone access patterns appropriate to the Rwandan market. The system is deliberately implemented in the Python standard library for the command path, so the decision logic can be executed, inspected and unit-tested without vendor frameworks; an optional FastAPI adapter exposes the same routes against the same Hub.

Validation performed on 26 November 2026: **26/26 unit tests passed**, Python compilation succeeded, `node --check web/app.js` succeeded, and browser checks confirmed the canonical title/logo/header, zero `undefined` strings and zero console errors. Endpoint probes confirmed the corridor switcher, USSD parser, ER sync, verification and appeal flows. These results validate a **prototype**, not a certified field system: there are no trained ambulance YOLO weights, no licensed Rwandan plate dataset, no official Irembo/RNP/MTN/SAMU credentials, only demo coordinates, and no 220 V relay safety certification.

The five-year model covers 50 intersections across Kigali and the Kayonza–Rusumo corridor. With $750,000 capex, $165,000 Year-1 opex and $809,000 Year-1 gross benefit, the Year-1 net benefit is $644,000 and simple payback is approximately **14 months**. With the stated growth assumptions, cumulative net position after capex reaches **$2,988,550 by the end of Year 5**, equivalent to a five-year ROI of approximately **398%**. These numbers are inputs to a pilot negotiation with RURA and MININFRA; they must be replaced with surveyed, audited pilot data before any procurement decision.

---

# Chapter 1 — Introduction / Problem Statement

## 1.1 Background

Kigali and the national corridors connecting Kayonza–Rusumo, Musanze and Huye carry a mixed fleet: a high share of motorbikes, an expanding bus fleet including Tap&Go services, private cars and heavy trucks. Conventional fixed-time signals assign the same green interval to an empty approach and to a queue. Camera-based counting systems that treat every detected vehicle as one unit systematically misrepresent a motorbike-heavy approach. Meanwhile, emergency medical transport must cross multiple junctions under time pressure, and evidence for traffic violations is frequently captured after the event rather than at the moment of the offence.

Rwanda's digital-public-service direction creates an opportunity to join these domains: a command platform can expose results to a police dashboard, to a driver's basic phone through USSD, to a hospital emergency department through a webhook, and to a regulator through a verifiable CSV evidence export. INZIRA AI is a prototype of such a platform.

## 1.2 Problem statement

1. **Timing mismatch.** Fixed timers do not respond to the actual road-space demand of a mixed fleet; a queue of twenty motorbikes is not equivalent to twenty cars.
2. **Cloud dependency for safety.** Emergency green waves that require a wide-area network fail exactly when connectivity is congested or unavailable; patient care must not depend on backhaul uptime.
3. **Fragmented situational awareness.** Camera detections, radio telemetry, siren audio, police alerts and hospital readiness are normally displayed on different systems, so no single operator has a coherent live picture.
4. **Weak evidence chain.** Post-hoc manual enforcement is slow, difficult for a driver to verify, and poorly suited to an appeals process.
5. **Access asymmetry.** Smartphone-only public interfaces exclude basic-phone users, including drivers, nurses and police officers in the field.
6. **National variation.** A single city-centric junction model does not represent the East, North and South referral corridors, each with different nodes, hospitals and emergency gates.

## 1.3 Objectives

| # | Objective | National layer |
|---|---|---|
| O1 | Reduce the waiting time of an authorised emergency unit at signalised junctions by opening a corridor ahead of the unit. | Emergency corridor |
| O2 | Replace raw vehicle counts with Passenger Car Unit (PCU) weighting for motorbikes, cars, buses and trucks. | Vision / AI |
| O3 | Fuse camera, LoRa radio, siren audio and operator commands in one Hub so the dashboard and API can never disagree. | Core platform |
| O4 | Provide immediate, evidence-bearing violation alerts to RNP dispatch with a stable verification code. | Enforcement |
| O5 | **National layer 1:** expose corridor selection and hazard reporting on basic phones through USSD `*801#`, with no internet or smartphone. | USSD `*801#` |
| O6 | **National layer 2:** give drivers an Irembo/RNP-style lookup and appeal path against a timestamped evidence snapshot. | Verification + appeals |
| O7 | **National layer 3:** pre-notify the receiving emergency department with an ETA and gate status at green-wave activation and at each corridor advance. | ER / SAMU 912 |
| O8 | **National layer 4:** switch the National Command between Eastern, Northern and Southern corridors, updating nodes, ETA, hospital target and ER gate atomically. | Corridor switcher |
| O9 | Report transparent impact indicators — ETA, fuel, time saved, RSSI, siren Hz/dB and an explicitly non-certified CO₂ estimate. | Measurement |
| O10 | Produce an auditable, dependency-free test suite that a university examiner or regulator can rerun on an offline laptop. | Assurance |

## 1.4 Scope

**In scope.** The decision logic (`ai/`), the stdlib HTTP/SSE/UDP server (`server/`), the optional FastAPI adapter, the operator and driver web interfaces (`web/`), the national service adapters (`integrations/`), illustrative ESP32 firmware definitions (`firmware/`), the SQLite demonstration ledger, and the five-year financial discussion model.

**Out of scope.** Certified radio equipment, trained production vision weights, licensed ANPR data, live Irembo/RNP/MTN/Africa's Talking/SAMU connections, physical signal-controller safety approval, GIS-grade mapping, civil works, procurement contracts and certified carbon accounting. The map in the dashboard is a stylised SVG with demo coordinates, not an RURA survey product.

## 1.5 Research questions

| ID | Question | Evidence location |
|---|---|---|
| RQ1 | Does PCU weighting materially change the green-time allocation compared with raw vehicle counting on motorbike-heavy approaches? | Chapter 4 formula; PCU test cases; Chapter 5 traceability |
| RQ2 | Can an emergency corridor be opened without wide-area connectivity, using 433 MHz LoRa packets and a local controller state machine? | Chapters 3–4; firmware context; offline failover tests |
| RQ3 | Does a single Hub eliminate conflicting state between the dashboard, `/api/status` and `/api/trigger`? | Chapter 3 architecture; API tests |
| RQ4 | Can evidence-led violation records be made verifiable and appealable by a driver? | Ledger design; `/api/verify`, `/api/appeal`, `/api/export_rnp` tests |
| RQ5 | Can basic-phone USSD and hospital webhook channels be integrated without making patient care dependent on external uptime? | Chapter 3 data flow; USSD and ER tests |
| RQ6 | Under explicitly stated assumptions, is a 50-intersection national pilot financially plausible? | Five-year financial and ROI model |

## 1.6 Significance

For RURA, the work frames a concrete spectrum and type-approval conversation around 433 MHz LoRa V2X for traffic safety. For MININFRA and city authorities, it offers PCU-based timing that reflects Rwandan vehicle mix rather than imported assumptions. For RNP, it shortens the loop between detection, dispatch and a defensible evidence record. For hospitals and SAMU 912, it converts an approaching ambulance into an actionable countdown. For academia, the value is the reproducible, dependency-free prototype and the transparent separation between measured test results and estimated benefits.

## 1.7 Definition of terms

| Term | Definition used in this report |
|---|---|
| **PCU** | Passenger Car Unit; a weighting factor expressing road-space occupancy relative to one car. INZIRA AI uses moto 0.4, car 1.0, Tap&Go bus 2.5, truck 3.0. |
| **Green wave** | A sequence of junctions held green ahead of an authorised emergency unit, opened locally from radio/audio evidence. |
| **LoRa V2X** | Long-range, low-power vehicle-to-everything signalling; here 433 MHz SX1278/RFM95, SF7, BW125, with a 1 Hz ambulance packet. |
| **RSSI** | Received Signal Strength Indication, e.g. `-74 dBm (MESH OK)`, used as a mesh-health indicator. |
| **ANPR** | Automatic Number Plate Recognition; optional Tesseract OCR in the prototype, with mock plates in demonstration mode. |
| **Watchlist hit** | A plate matching the demonstration stolen-vehicle set; production must consume a secure RNP service instead. |
| **Triage** | Ranking active emergency units so the highest medical priority owns the corridor; lower-priority units are released to normal timing. |
| **ETA** | In this prototype, `max(1, (node_count − 1 − node_index) × 3)` minutes — a planning estimate, not a traffic simulation. |
| **USSD `*801#`** | A session menu accessible from basic phones; Africa's Talking posts text without `*`/`#`, so `1`, `801*2` and `*801*2#` are all accepted. |
| **ER / SAMU 912** | Receiving emergency department and pre-hospital emergency service; integration is a webhook adapter with safe no-op behaviour. |
| **Evidence snapshot** | Timestamped record bound to an `IRM-#####` reference: camera, snapshot id, intersection, corridor, ambulance id and LoRa RSSI. |
| **ALL-RED** | A safety transition in which green is removed before the next green is granted; in the miniature model red is asserted for 2 s. |
| **Rain safety mode** | Operator/weather state that adds a 6 s braking buffer to the allocated green. |
| **Demo estimate** | A figure computed from stated assumptions for discussion; it is not an audited measurement or certified accounting. |

---

# Chapter 2 — Literature Review

## 2.1 Comparative analysis

| Dimension | Fixed-timer signals | Adaptive / cloud-only systems | INZIRA AI prototype |
|---|---|---|---|
| Timing basis | Pre-set split, independent of demand | Usually sensor- or queue-derived, often centralised | PCU-weighted occupancy: moto 0.4, car 1.0, bus 2.5, truck 3.0 |
| Mixed-fleet sensitivity | None | Depends on detector calibration; raw counts common | Explicit Rwandan vehicle-class weights |
| Emergency priority | Manual override | Cloud decision and backhaul round-trip | Local LoRa packet + heading/400 m gate; siren audio backup |
| Behaviour without internet | Continues fixed cycle, no prioritisation | Priority logic may be unavailable | Green wave and fail-safe continue locally; 10 s packet-loss fallback |
| Enforcement | Separate post-hoc process | Often analytics after the event | Event-time ANPR alert, `IRM-#####`, evidence snapshot, driver appeal |
| Citizen access | None | Smartphone app / web | USSD on basic phones, Kinyarwanda voice pattern, web `/verify` |
| Hospital coordination | Phone call after departure | Optional external integration | ETA countdown and gate message pushed at activation and advance |
| Failure posture | Predictable but unresponsive | Dependency on connectivity and vendor platform | Deterministic Hub, safe no-op external adapters, all-red transition |
| Readiness in this repository | N/A | N/A | Prototype validated; production pending approvals |

The comparison is deliberately conservative: INZIRA AI does not claim a trained production detector or field-proven signal safety. Its advantage in this review is architectural — offline emergency control, demand-weighted timing and a complete evidence/notification path in one inspectable state model.

## 2.2 PCU versus raw vehicle count

A raw count assigns one unit to a motorbike and one unit to a truck. On an approach with 20 motorbikes, 4 cars, 1 bus and 0 trucks, the raw count is 25; the PCU score is `20×0.4 + 4×1.0 + 1×2.5 + 0×3.0 = 14.5`. Conversely, a single bus-plus-truck approach scores 5.5 from only two detections. Because green allocation is derived from the weighted score, the signal follows occupied road space rather than detection headcount. The literature case for PCU is strong in mixed-traffic environments; the open research question is local calibration of the weights against surveyed saturation flow, which is why the prototype's weights are documented constants rather than claimed optimal values.

## 2.3 LoRa V2X offline advantage

A 433 MHz SX1278/RFM95 link at SF7/BW125 transmits a compact JSON telemetry packet from an ambulance at 1 Hz. The receiving controller evaluates distance and approach geometry locally, so no IP path, SIM or cloud service is on the critical path for the green wave. Mesh forwarding extends the packet to successive junctions with a hop limit of 4, and duplicate packets are suppressed. When packets stop for 10 seconds, or when a siren detector fires, the controller falls back predictably. The design target for packet-to-decision latency is under 1 second; this is a target, not a measured field result.

## 2.4 ANPR and evidence-led enforcement

The enforcement chain in the prototype is: detection event → plate normalisation → optional watchlist match → SQLite ledger record with `IRM-#####` → dispatch alert → driver lookup and appeal → CSV export for RNP. The important literature-aligned property is not recognition accuracy (no licensed Rwandan plate dataset is bundled) but **due process**: a stable reference, a timestamped evidence snapshot, a stated offence and a route to contest it. Production ANPR accuracy must be measured against a locally sourced, authorised dataset before any fine is issued.

## 2.5 Voice-first and basic-phone patterns

A voice-first pattern is reported in Rwandan operator material: MTN Rwanda's `Miss Baza`, dialled on **845**, is referenced in `docs/PITCH_RURA.md` as an example of Kinyarwanda voice interaction. INZIRA AI reuses the pattern rather than the product: `integrations/mtn_voice.py` formats Kinyarwanda alerts, and `integrations/ussd.py` serves `*801#`. No official partnership or endorsement is claimed.

**Sources requiring official confirmation before being presented as facts to RURA** (all listed in `docs/PITCH_RURA.md`; they are web research notes, not bundled certifications):

| Source | Date | Subject | Status |
|---|---|---|---|
| ITWeb Africa, *MTN Rwanda leans on AI to run its network* | 30 Sep 2026 | Operator AI/edge context | **To be verified** with the publisher and MTN Rwanda |
| MTN Rwanda, *AI for Everyone: MTN Rwanda Launches Miss Baza* | 2 Nov 2026 | Voice-first service, dial 845 | **To be verified** with MTN Rwanda |
| IGIHE, *Kagame, MTN Group chief discuss AI opportunities…* | 20 Nov 2026 | National AI policy context | **To be verified** with the publisher |
| Ingabo.AI — `http://www.iai.rw/` | n/a | Unrelated organisation using the former project name | Verify trademark/IP position with counsel |

No official Irembo/RNP, MTN/Africa's Talking or SAMU credentials, endpoints or letters of support are bundled with this prototype. All such integrations are safe no-ops when their environment variables are absent.

## 2.6 USSD basic-phone reach

`*801#` requires no smartphone, no mobile data and no app installation. `integrations/ussd.py` accepts the operator-normalised forms `1`, `801*2` and the full `*801*2#`, serving a Kinyarwanda menu with options for Kayonza→CHUK, Rwamagana→King Faisal, Musanze→CHUK, Huye→Kigali, road hazard reporting and cancellation. Selection triggers a corridor switch, green wave and ER notification. The adapter is a parser and demonstration flow; session handling, callback registration and operator approval remain production tasks.

## 2.7 Emergency-department pre-notification

A green wave is useful to the road user; an ETA is useful to the clinician. `integrations/hospital_sync.py` builds `Trauma Unit arriving in {eta} min — {gate} cleared` and posts it to `HOSPITAL_ER_WEBHOOK` when configured. If the webhook is unreachable or unset, the notification remains visible on the command dashboard and patient care continues — a deliberate safety property. SAMU/912 must supply an authorised endpoint and data-protection approval before field use.

## 2.8 Corridor switching

National ambulance flow is not one-dimensional. `ai/corridors.py` defines Eastern (`Kayonza — Rwamagana — Kigali`), Northern (`Musanze — Nyabugogo — Kigali`) and Southern (`Huye — Muhanga — Kigali`) node sets, each with a hospital target and ER gate. Switching updates nodes, signals, ETA, destination and gate together, preventing the inconsistent state that arises when a route is changed in one subsystem only. The coordinates are demo values awaiting RTDA/RURA survey.

## 2.9 Naming conflict and brand rationale

An unrelated Kigali organisation, **Ingabo.AI** (`http://www.iai.rw/`), is associated in the project's web research with compliance/risk management. Continuing with the former project name would create confusion for RNP, RURA, investors and intellectual-property review. The canonical name is therefore **INZIRA AI** (business name **INZIRA Smart Mobility**): *inzira* means road, direction, and opening the corridor — a term easy for RNP, RURA and foreigners to pronounce. The brand strings are centralised in `server/brand.py` and enforced on the served HTML: title `INZIRA AI • Rwanda National Command`, logo `IZ`, header `INZIRA AI — Smart Traffic & Emergency Corridor Control`. This report describes INZIRA AI only; it makes no claim about Ingabo.AI's activities beyond the source note above.

---

# Chapter 3 — System Architecture

## 3.1 Layered architecture

```
┌──────────────────────────────── SENSING & INPUT ────────────────────────────────┐
│ Camera/YOLOv8  │ ESP32 GPS+LoRa 1 Hz │ Siren mic/GPIO │ USSD *801# │ Operator │
└───────┬────────────────┬────────────────┬───────────────┬───────────┬──────────┘
        │ POST /api/event│ UDP 5005       │ event/telemetry│ POST /api/ussd│ /api/trigger
        ▼                ▼                ▼               ▼           ▼
┌──────────────────────────── INZIRA HUB (single source of truth) ────────────────┐
│ Thread-safe state + RLock · event log (last 60) · stats · SSE fan-out            │
│ ai/core.py decision logic · ai/features.py triage/ETA/CO2 · ai/corridors.py      │
└───────┬───────────────┬───────────────┬───────────────┬──────────────────────────┘
        │               │               │               │
        ▼               ▼               ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────────────────┐
│ Signal state │ │ Ledger SQLite│ │ External     │ │ Read models /api/status,     │
│ NORMAL /     │ │ IRM-#####    │ │ adapters     │ │ /api/state, /api/stream      │
│ GREEN_WAVE   │ │ evidence +   │ │ MTN voice,   │ │ FastAPI-compatible contract  │
│ ALL-RED safe │ │ appeals, CSV │ │ USSD, ER 912 │ │                              │
└──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────────────┬───────────────┘
       ▼                ▼                ▼                      ▼
┌──────────────────────── PRESENTATION ───────────────────────────────────────────┐
│ web/index.html command dashboard (SSE) · web/verify.html driver portal · CSV    │
└──────────────────────────────────────────────────────────────────────────────────┘

Entry points: py -3 main.py --simulate  |  INZIRA_SIMULATE=1 uvicorn main:app
Both modes instantiate the SAME Hub from server/ingabo_server.py.
```

## 3.2 Hub as single source of truth

`Hub` in `server/ingabo_server.py` owns all mutable state under a re-entrant lock. Every input path — HTTP event, UDP gateway packet, operator trigger, USSD selection or simulator tick — calls `Hub.apply()` or a Hub method. `/api/status`, `/api/state`, the SSE stream and the browser all derive from the same snapshot. This removes the classic failure where a dashboard shows green while the API reports normal. The maintenance loop releases expired green waves every second, drops units stale for more than 30 seconds, advances the corridor index during an active wave, and re-syncs the ER countdown.

## 3.3 Module map

| Directory | Responsibility | Representative files |
|---|---|---|
| `ai/` | Dependency-free decision logic, PCU weights, corridor geometry, triage, ETA, CO₂ estimate, optional vision/ANPR | `core.py`, `features.py`, `corridors.py`, `vision.py`, `plate_reader.py` |
| `server/` | Stdlib HTTP server, SSE, UDP gateway, simulator, Hub, brand enforcement, SQLite ledger | `ingabo_server.py`, `brand.py`, `ledger.py` |
| `integrations/` | External-channel adapters with safe no-op defaults | `ussd.py`, `mtn_voice.py`, `hospital_sync.py` |
| `web/` | Operator dashboard, verification portal, ER triage tablet and driver PWA | `index.html`, `app.js`, `styles.css`, `verify.html`, `hospital.html`, `driver.html`, `manifest.webmanifest`, `sw.js`, `icon.svg` |
| `firmware/` | ESP32 ambulance transmitter and traffic-controller sketches plus hardware notes | `ambulance_tx/`, `traffic_controller/`, `README.md` |
| Root | Single entry point and optional FastAPI adapter | `main.py` |
| `docs/` | Pitch, project report, thesis/ROI and breadboard guide | `PITCH_RURA.md`, `PROJECT_REPORT_INZIRA.md`, `INZIRA_AI_THESIS_AND_ROI.md`, `HARDWARE_BREADBOARD_GUIDE.md` |

## 3.4 API contract

| Route | Method | Purpose / representative payload |
|---|---|---|
| `/` | GET | Operator command dashboard with enforced canonical brand strings |
| `/verify` | GET | Driver-facing plate/reference lookup and appeal portal |
| `/hospital` | GET | ER triage tablet: P1 priority, countdown, telemetry, readiness checklist |
| `/driver` | GET | Moto-taxi/car PWA: GPS or 500 m demo red flash and Kinyarwanda voice warning |
| `/manifest.webmanifest`, `/sw.js`, `/icon.svg` | GET | Installable offline shell for the companion views |
| `/api/status` | GET | FastAPI-compatible derived status: PCU, green duration, mode, corridor, hospital, ETA, telemetry, KPIs, brand |
| `/api/state` | GET | Full live Hub snapshot: units, signals, events, stats, ledger-linked fields |
| `/api/stream` | GET | Server-Sent Events; snapshot then event fan-out with keep-alive |
| `/api/event` | POST | Ingest camera/gateway/microphone event, e.g. `{"type":"density","density":10.5,"vehicles":{...}}` |
| `/api/trigger` | POST | Operator actions: `green_wave`, `event`, `anpr`, `stolen_plate`, `triage`, `siren_backup`, `switch`, `ussd`, `rain`, `er_sync`, `verify`, `appeal`, `reset` |
| `/api/ussd` | POST | `{"text":"*801*2#","msisdn":"0788..."}` → corridor + hospital + green wave + ER |
| `/api/corridors` | GET | Eastern / Northern / Southern node definitions |
| `/api/verify` | GET | `?plate=RAG 412 B` or `?ref=IRM-12345` → records with evidence and appeal |
| `/api/appeal` | POST | `{"ref":"IRM-12345","reason":"..."}` |
| `/api/export_rnp` | GET | CSV evidence export for RNP |
| `/api/health` | GET | Liveness: `{"ok":true,"name":"INZIRA AI"}` |
| `/api/brand` | GET | Canonical title, logo, header and short name |

## 3.5 State keys and actions

**State keys (Hub / `/api/state`):** `corridor`, `corridor_label`, `nodes`, `hospital`, `er_gate`, `amb_idx`, `amb_id`, `speed`, `rain_mode`, `solar_pct`, `aqi`, `time_saved_min`, `er_sync`, `ussd`, `verification`, `last_violation`, `units`, `signals` (per-node `state`, `green_seconds`, `green_until`, `unit_id`, `distance_m`), `events`, `stats` (`events_total`, `violations`, `green_waves`, `peak_density`, `density_samples`, `watchlist_hits`), `server_time`, plus telemetry `lora_rssi`, `siren_db`, `siren_hz`.

**Derived `/api/status` keys:** `pcu`, `green_duration`, `green_waves`, `events`, `mode` (`NORMAL`, `EMERGENCY`, `SIREN_BACKUP`), `green_wave_active`, `patient_priority` (`P1 Trauma` / `P2 Urgent`), `er_countdown_seconds`, `active_node`, `active_lat`, `active_lon`, `ambulance`, `ambulances`, `selected_unit`, `vehicles`, `co2`, `logs`, `brand` and the corridor/hospital/ER fields above. The companion views read these keys directly: `/hospital` uses the countdown and triage fields; `/driver` uses the active flag plus node coordinates for a 500 m haversine radius.

**Actions (`/api/trigger`):** `green_wave`, `event` / `obstruction` / `anpr`, `stolen_plate`, `triage`, `siren` / `siren_backup`, `switch` / `corridor`, `ussd`, `rain` / `rain_mode`, `hospital` / `hospital_sync` / `er_sync`, `verify`, `appeal`, `reset` / `normal`. Unknown actions are logged and ignored rather than changing state.

## 3.6 Data flow: USSD → green wave → ER

1. A basic phone dials `*801*2#`; the operator posts `2` (or `801*2`) to `/api/ussd` with an `msisdn`.
2. `parse_ussd()` resolves option 2 to corridor `EAST`, hospital `King Faisal Hospital` and gate `Gate B`.
3. `Hub._switch_corridor()` atomically replaces `nodes`, `signals`, `amb_idx`, `er_sync` and `ussd`, then records a `corridor_switch` event.
4. The selected hospital/gate override is applied and `Hub._lock_green_wave(source="ussd")` sets the active junction to `GREEN_WAVE`, increments `time_saved_min` and records the green-wave event.
5. `Hub._sync_er()` builds `Trauma Unit arriving in {eta} min — Gate B cleared` and calls the ER adapter; with no webhook configured the message is still stored in `er_sync` and shown on the dashboard.
6. The maintenance loop advances `amb_idx` every 4 seconds during an active wave and repeats the ER notification, so the countdown follows the unit.
7. All events are broadcast over `/api/stream`; `/api/status` reflects the new corridor, gate and ETA on the next read.

## 3.7 Security, privacy and ledger design

- **Brand/state integrity:** brand strings live in one module and are enforced at HTML render and in `/api/brand`; the Hub is the only writer of operational state.
- **Event authenticity controls in the prototype:** unit id allowlisting is a production requirement; the current filters are packet sequence, `emergency` flag, 400 m radius, approach cone/bearing and hop limit ≤4. `heading` rejection prevents units moving away from opening a corridor.
- **Ledger:** SQLite tables `logs`, `violations` and `appeals`; `IRM-#####` references are checked for uniqueness before insert; `evidence` is stored as JSON containing `camera`, `ambulance_id`, `intersection`, `timestamp`, `corridor`, `snapshot_id` and `lora_rssi`. `INZIRA_DB_FILE` relocates the database.
- **Driver due process:** `/verify` accepts plate or reference, displays the evidence and any appeal, while `/api/appeal` records a reason and returns status `under review`. `GET /api/export_rnp` produces a deterministic CSV with timestamp, reference, plate, corridor, intersection, offence and fine in RWF.
- **External-channel safety:** no credentials or endpoints are hard-coded; absent `HOSPITAL_ER_WEBHOOK` or MTN settings produce safe no-ops. Production requires TLS, role-based access on the dashboard, retention limits for plate data, an audit trail for evidence access and a data-protection review before any real plate or patient information is processed. The demo watchlist and demo plates are not a lawful enforcement source.

## 3.8 Offline failover

| Condition | Behaviour |
|---|---|
| 4G/Wi-Fi unavailable | Green wave still triggered by local 433 MHz LoRa packet and controller logic; dashboard may be local-only |
| LoRa packets lost for 10 s | Controller returns to normal timed operation; Hub releases stale green waves on its 1 s tick |
| Siren detected without valid packet | Backup green wave via audio/GPIO path; mode shown as `SIREN_BACKUP` |
| ER webhook offline | Notification retained on dashboard; patient care does not depend on transport |
| USSD/MTN unavailable | Operator dashboard and `/api/trigger` remain available; USSD parser can still be exercised locally |
| GPS unavailable in firmware | Controller uses surveyed junction approach bearing / live bearing fallback; production needs a documented policy |

---

# Chapter 4 — Methodology

## 4.1 PCU and green-time algorithms

For a set of detections with class identifiers, the weighted demand is:

```
PCU = 0.4 × moto + 1.0 × car + 2.5 × bus + 3.0 × truck
```

Normal (non-emergency) green duration is bounded:

```
green = clamp(15 + PCU × 1.4, 15, 90) seconds
if rain_mode: green = min(90, green + 6)
```

Worked example: `PCU = 10.5` → `15 + 14.7 = 29.7 s ≈ 30 s`; in rain, `≈36 s`. The lower bound of 15 s protects pedestrian and clearance intervals; the 90 s ceiling prevents starvation of conflicting approaches; rain adds a 6 s braking buffer.

**Calibration note:** `ai/core.py::green_time()` now implements the same 1.4× formula with rounding to the nearest second, and the offline dashboard fallback in `web/app.js` matches it; `green_time(10.5) = 30 s` is covered by a unit test. Field calibration of the multiplier against observed queue discharge is still required before deployment. The API additionally accepts `green_seconds`, `green_time` or `duration` aliases from camera/gateway producers to avoid `undefined` values in the dashboard.

## 4.2 Emergency detection and corridor geometry

```
distance_m   = haversine(unit_lat, unit_lon, junction_lat, junction_lon)
bearing      = compass bearing from unit to junction (or surveyed approach bearing)
approaching  = distance <= 400 m AND angular_diff(heading, bearing) <= 40°
decision     = GREEN_WAVE if emergency AND approaching
               HOLD       if emergency but not yet approaching
               EXTEND     if phase_remaining < 5 s and demand > 0
               NORMAL     otherwise
```

The emergency override uses a hold sentinel until the unit clears; the controller enforces a RED → ALL-RED (2 s) → GREEN transition and a hardware-level interlock is a production requirement. A 10 s watchdog in firmware returns to normal timing when packets stop.

## 4.3 ETA, triage and impact estimates

```
eta_minutes(node_index, node_count) = max(1, (node_count - 1 - node_index) * 3)
```

Examples: 5 nodes, index 0 → 12 min; index 4 → 1 min. For 4 nodes, index 2 → 3 min.

**Triage rule:** units are sorted by descending `priority`, then ascending ETA, then id. The highest-priority unit owns the corridor; any junction currently green for a different unit is released to `NORMAL` with a `signal_release` event. The demonstration unit `AMB_02` uses priority 3 / severity `critical` against `AMB_01` priority 2.

**CO₂ / fuel / time basis (transparent demo estimate):**

```
1 green wave ≈ 30 vehicles × 18 s idle avoided = 540 vehicle-seconds
            = 0.15 vehicle-hours
fuel saved  ≈ 0.15 × 0.55 L/h = 0.0825 L ≈ 0.08 L per wave
CO₂ avoided ≈ 0.08 × 2.31 kg/L ≈ 0.19 kg per wave
```

The dashboard also reports `time_saved_min` from corridor advances (+3 min per advance, +6 min on a manual green-wave lock). These are comparison indicators for a pilot, **not certified carbon accounting** and not a substitute for measured fuel or emission data.

## 4.4 USSD parser formats

`parse_ussd()` strips `#` and `*`, drops the leading service code `801`, and accepts:

| Input from operator | Meaning |
|---|---|
| empty, `801`, `*801#` | Menu: 1 Kayonza→CHUK, 2 Rwamagana→King Faisal, 3 Musanze→CHUK, 4 Huye→Kigali, 9 road hazard, 0 cancel |
| `1` / `801*1` / `*801*1#` | Eastern corridor, CHUK Kigali, Emergency Gate A |
| `2` / `801*2` / `*801*2#` | Eastern corridor, King Faisal Hospital, Gate B |
| `3` / `801*3` / `*801*3#` | Northern corridor, CHUK Kigali, Emergency Gate A |
| `4` / `801*4` / `*801*4#` | Southern corridor, Kigali Referral / CHUK, Trauma Gate C |
| `9` / `801*9` / `*801*9#` | Road hazard to RTDA + RNP |
| `0` / `801*0` / `*801*0#` | Session cancelled |

## 4.5 Ledger and evidence recording

Every `violation` event is normalised, assigned `node_idx` from the nearest active corridor node, and written to SQLite with a unique `IRM-#####` reference. Evidence fields: `camera` (default `CAM_KG_01`), `ambulance_id`, `intersection`, `timestamp` (ISO, seconds), `corridor`, `snapshot_id` (`EVD-######`) and `lora_rssi`. Watchlist hits set `officer_notified = "RNP Dispatch"` and `kind = stolen_plate`. Lookup is by plate (case/space normalised, last 10) or by exact reference; an appeal is attached by reference and exported via CSV. The `IRM-` prefix is an Irembo-style demonstration convention, not a confirmed official code format.

## 4.6 ER notification

```
message = f"Trauma Unit arriving in {eta} min — {gate} cleared"
payload = {type, channel:"SAMU / 912 webhook", hospital, unit_id,
           eta_min, gate, message, destination}
```

`notify_er()` POSTs JSON to `HOSPITAL_ER_WEBHOOK` with a 3-second timeout; absence or failure returns `sent:false` with a reason and the notification is preserved locally. This is deliberately fail-open for clinical operations and fail-visible for operators.

## 4.7 Simulator and test procedure

1. Start the dependency-free server with the built-in simulator: `py -3 main.py --simulate`; open `http://127.0.0.1:8000`.
2. Run the automated suite: `py -3 -m unittest discover -s tests -v` (core logic + HTTP/API + national layers).
3. Compile all Python sources: `py -3 -m py_compile main.py ai/*.py server/*.py integrations/*.py tests/*.py`; check the browser script with `node --check web/app.js`.
4. Exercise browser controls: ANPR Alert, Stolen plate, Add critical AMB, ER 912 Sync, Rain Safety, USSD trigger, corridor switch and Reset / Normal; confirm no `undefined` and no console errors.
5. Probe HTTP routes directly (`/api/status`, `/api/state`, `/api/trigger`, `/api/ussd`, `/api/verify`, `/api/appeal`, `/api/export_rnp`, `/api/corridors`, `/api/brand`, `/api/health`) and the companion views (`/hospital`, `/driver`, `/manifest.webmanifest`, `/sw.js`, `/icon.svg`). Confirm the ER board shows `P1 TRAUMA` with a counting ETA and the driver view shows `WARN_DISTANCE = 500` plus the Kinyarwanda warning after pressing the 500 m demo button during a green wave.
6. Optionally inject a UDP gateway packet on port 5005 to emulate an ESP32/Raspberry Pi LoRa gateway and confirm it appears in the live event feed.
7. For physical boards, follow `docs/HARDWARE_BREADBOARD_GUIDE.md`: continuity checks, LED sequence, LoRa TX/RX, button packet capture, RSSI check, all-red transition and 10 s watchdog.

## 4.8 Validation criteria

| Criterion | Target | Evidence |
|---|---|---|
| Functional correctness | All automated tests pass | 26/26 unit tests |
| Static integrity | Python compiles; JS parses | `py_compile` OK; `node --check` OK |
| Brand consistency | Title, logo `IZ`, header exact; no `undefined` | Browser checks + `/api/brand` |
| State consistency | One Hub for stdlib and FastAPI adapters | Shared `HUB` import in `main.py` |
| Route completeness | All live API and page routes respond | HTTP route tests including `/hospital`, `/driver` and PWA shell |
| Emergency logic | 400 m/heading gate, triage ownership, release | Core and API tests |
| Packet-to-decision latency | <1 s design target at SF7/433 MHz | Design target; not field-measured |
| Emergency fallback | 10 s loss → normal; siren → backup | Firmware state machine (bench test pending) |
| Evidence chain | `IRM-#####`, snapshot fields, appeal, CSV | Ledger tests and route probes |
| Financial reproducibility | Assumptions explicit and arithmetic checkable | Chapter 5 model |

---

# Chapter 5 — Testing Results & Evaluation

## 5.1 Test results

| Check | Command / method | Result (26 Nov 2026) |
|---|---|---|
| Unit and API suite | `py -3 -m unittest discover -s tests -v` | **26/26 passed** (`tests/test_core.py`, `tests/test_server_api.py`) |
| Python syntax | `py -3 -m py_compile` over `main.py`, `ai/`, `server/`, `integrations/`, `tests/` | OK |
| Browser script syntax | `node --check web/app.js` | OK |
| Brand rendering | Browser inspection of `http://127.0.0.1:8000` | Title `INZIRA AI • Rwanda National Command`; logo `IZ`; header `INZIRA AI — Smart Traffic & Emergency Corridor Control` |
| Undefined values | Browser DOM scan | `undefined` count **0** |
| Console health | Browser console | **0 errors** |
| Live telemetry | `/api/status` sample | `PCU 10.5 → Kigali CBD allocated 30s Green (NORMAL)`; RSSI and siren fields present |
| Alert path | `/api/trigger {"action":"stolen_plate"}` | `STOLEN PLATE → RNP Dispatch`; Kinyarwanda `VOICE AI` log |
| USSD path | `/api/ussd {"text":"*801*2#"}` | `Rwamagana → King Faisal`, hospital `King Faisal Hospital`, gate `Gate B` |
| ER path | `/api/trigger {"action":"er_sync"}` | `Trauma Unit arriving in N min — Gate cleared`; safe no-op without webhook |
| Ledger path | `/api/verify`, `/api/appeal`, `/api/export_rnp` | `IRM-#####`, evidence snapshot and appeal present; CSV export produced |
| Companion ER view | `/hospital` returns 200 | Triage board contains `P1 TRAUMA`, countdown and telemetry fields |
| Companion driver view | `/driver` returns 200 | PWA contains `WARN_DISTANCE = 500`, red-flash class and Kinyarwanda speech |
| PWA shell | `/manifest.webmanifest`, `/sw.js`, `/icon.svg` return 200 | Installable shell and offline static caching; API/SSE always network-first |
| Fail-safe state | `reset` / `normal` action | Signals restored to dynamic PCU `NORMAL`; transient layers cleared |

Browser and endpoint checks were executed against the local simulator. They are repeatable on any machine with Python 3 and, for the JS check, Node.

## 5.2 Performance estimates

| Measure | Estimate / bound | Basis |
|---|---|---|
| LoRa packet → decision | **<1 s design target** | SF7, BW125, 433 MHz, 1 Hz ambulance packet, local controller decision; not a measured field latency |
| Green duration | 15–90 s, `clamp(15 + PCU×1.4, 15, 90)` | Chapter 4; rain adds up to +6 s (bounded by 90 s) |
| Example PCU 10.5 | ≈30 s (≈36 s in rain) | `15 + 10.5×1.4 = 29.7` |
| ETA | `max(1, (node_count−1−node_index)×3)` min | 5 nodes: 12, 9, 6, 3, 1 min by index; minimum 1 min |
| Triage | Highest priority owns corridor | `AMB_02` P3 critical outranks `AMB_01` P2 |
| Mesh depth | ≤4 hops | Firmware context; duplicates suppressed |
| Radio fallback | 10 s without valid packet → normal | Firmware state machine |
| Fuel/CO₂ per wave | ≈0.08 L, ≈0.19 kg CO₂ | 30 vehicles × 18 s, 0.55 L/h, 2.31 kg/L — demo estimate only |
| Uptime design intent | ≥99% controller availability | Watchdog + local timed fallback; requires field measurement |

## 5.3 Limitations

1. No trained YOLO weights for Rwandan ambulances; detection relies on class names, LoRa packets or siren hooks in the prototype.
2. No licensed Rwandan plate dataset; ANPR uses optional Tesseract and demonstration plates.
3. No official Irembo/RNP, MTN/Africa's Talking or SAMU credentials/endpoints; all external adapters are safe no-ops.
4. Junction and corridor coordinates are demo values; surveyed RTDA/RURA coordinates and approach bearings are required.
5. CO₂ and fuel figures are transparent estimates, **not certified carbon accounting**.
6. Firmware has not been tested against a certified 220 V relay installation; only a low-voltage breadboard model is documented.
7. The 1.4× green-time multiplier is a planning assumption, not a value calibrated against measured Rwanda queue-discharge data.
8. `*801#` is a parser/adapter; operator callback registration, session state and numbering approval are open tasks.
9. The ledger's `IRM-#####` format and appeals workflow are demonstrations, not confirmed Irembo/RNP interfaces.
10. Dashboard has no authentication; TLS and role-based access are production prerequisites.
11. The cited 2026 news/operator items in Chapter 2 require official confirmation before being stated as facts to RURA; no endorsements are claimed.

## 5.4 Requirements-to-evidence traceability

| Requirement | Implementation evidence | Validated by |
|---|---|---|
| PCU-weighted demand | `ai/core.py::pcu_score`, weights 0.4/1.0/2.5/3.0 | Unit tests; density log showing PCU 10.5 |
| Bounded green time | `green_time()` / documented clamp 15–90 s | Unit tests; browser `GREEN DURATION` |
| Rain +6 s buffer | `rain_mode` in Hub and status payload | `rain` trigger + browser check |
| Emergency corridor | `approaching_junction()` 400 m/heading gate; `GREEN_WAVE` state | Core + API tests |
| Multi-ambulance triage | `triage_rows()` priority sort; release of lower-priority green | `triage` trigger test |
| ANPR + watchlist | `ai/features.py` watchlist; `stolen_plate` action | RNP dispatch log test |
| Kinyarwanda voice | `integrations/mtn_voice.py::format_alert` | `VOICE AI` log in API test |
| Siren / RSSI telemetry | `telemetry` keys and `siren_backup` action | `/api/status` field presence |
| ETA rule | `eta_minutes()` | Core test; ER countdown text |
| CO₂/time/fuel tracker | `co2_saved()`, `time_saved_min` | `/api/status` KPI check |
| USSD `*801#` | `parse_ussd()` accepted formats | `/api/ussd` route test |
| Verification + appeals | `server/ledger.py` SQLite tables and CSV | Verification/appeal/export tests |
| ER 912 sync | `build_notification()` exact message | `er_sync` trigger test |
| Corridor switcher | `ai/corridors.py` EAST/NORTH/SOUTH | `switch` route test |
| Single source of truth | `HUB` shared by stdlib and FastAPI | API state/status tests |
| Canonical brand | `server/brand.py` + HTML enforcement | Browser + `/api/brand` checks |
| ER triage companion | `web/hospital.html`, `patient_priority`, `er_countdown_seconds` | `/hospital` route test; live browser check |
| Driver 500 m warning | `web/driver.html`, `green_wave_active`, `active_lat/lon`, haversine | `/driver` route test; demo button check |
| Offline failover | 10 s watchdog, siren backup, safe no-ops | Firmware design; bench test pending |

---

# 5-Year Financial & ROI Model

> **Discussion estimate only.** These figures are not audited financial advice, not a tender price and not a commitment of public funds. They exist to make the pilot conversation with RURA/MININFRA numerically checkable. Currency is USD unless stated.

## Model boundary

Fifty intersections across Kigali and the Kayonza–Rusumo corridor, with one central command platform and four integration workstreams. Benefits are bounded to three explicitly modelled sources; wider economic effects are **not** monetised here.

## Capital expenditure (Year 0)

| Item | Amount (USD) |
|---|---:|
| 50 × $10,000 field hardware and installation | $500,000 |
| Central command, API and dashboards | $140,000 |
| RNP/Irembo/SAMU/MTN integrations and security | $60,000 |
| Training, survey and contingency | $50,000 |
| **Total capex** | **$750,000** |

## Annual operating expenditure — Year 1

| Item | Amount (USD) |
|---|---:|
| Maintenance and spares | $30,000 |
| Connectivity, SIM and LoRa backhaul | $36,000 |
| Cloud, SMS, USSD and webhook services | $24,000 |
| Staff: 2 operators + 1 field engineer | $60,000 |
| Security and audits | $15,000 |
| **Total Year-1 opex** | **$165,000** |

## Year-1 gross benefit

| Source | Volume × unit value | Benefit (USD) |
|---|---|---:|
| RNP recovery fees | 165,000 validated violations × $3.20 | $528,000 |
| Fuel savings | 54,450 L × $1.30 = $70,785, rounded for the headline model | $71,000 |
| Emergency response value | 1,400 responses × 4 min × $37.50/min | $210,000 |
| **Total Year-1 gross benefit** | | **$809,000** |

Year-1 net benefit = `$809,000 − $165,000 = $644,000`. Simple payback = `$750,000 ÷ $644,000 × 12 ≈ 14 months`.

## Growth assumptions (Years 2–5)

- Violation fee volume: **+8% per year** (from the $528,000 base).
- Fuel savings: **+5% per year** (from the $71,000 base).
- Emergency response value: **+5% per year** (from the $210,000 base).
- Opex: **+5% per year** (from the $165,000 base).
- Components are rounded to the nearest $10 before summation; capex is charged once in Year 0.

## Detailed five-year table (USD thousands)

| Year | Violation fees | Fuel | Emergency | Gross | Opex | Net | Cumulative incl. capex |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | — | — | — | — | — | — | −750.00 |
| 1 | 528.00 | 71.00 | 210.00 | 809.00 | 165.00 | 644.00 | −106.00 |
| 2 | 570.24 | 74.55 | 220.50 | 865.29 | 173.25 | 692.04 | 586.04 |
| 3 | 615.86 | 78.28 | 231.53 | 925.67 | 181.91 | 743.76 | 1,329.80 |
| 4 | 665.13 | 82.19 | 243.10 | 990.42 | 191.01 | 799.41 | 2,129.21 |
| 5 | 718.34 | 86.30 | 255.26 | 1,059.90 | 200.56 | 859.34 | 2,988.55 |

Cumulative gross benefit = $4,650.28k; cumulative opex = $911.73k; five-year net benefit before capex = $3,738.55k. Five-year ROI on capex = `(3,738.55 − 750) ÷ 750 ≈ 398%`.

## Headline table (rounded to nearest $1,000)

| Year | Gross benefit | Opex | Net benefit | Cumulative incl. capex |
|---:|---:|---:|---:|---:|
| 1 | $809,000 | $165,000 | $644,000 | −$106,000 |
| 2 | $865,000 | $173,000 | $692,000 | $586,000 |
| 3 | $926,000 | $182,000 | $744,000 | $1,330,000 |
| 4 | $990,000 | $191,000 | $799,000 | $2,129,000 |
| 5 | $1,060,000 | $201,000 | $859,000 | $2,989,000 |

## Sensitivity and payback

| Case | Annual gross | Annual net (opex applied) | Payback on net | Payback on gross recovery only* |
|---|---:|---:|---:|---:|
| Baseline: $3.20 fee, 165,000 violations, $750k capex | $809,000 | $644,000 | ≈14 months | ≈11 months |
| Reduced recovery fee: $2.00 per violation | $611,000 | $446,000 | **≈20 months** | ≈15 months |
| Lower volume: 6 violations/day/intersection (109,500/yr) | $631,400 | $466,400 | **≈19 months** | ≈14 months |
| Higher capex: $1,000,000, baseline benefits | $809,000 | $644,000 | **≈19 months** | ≈15 months |

\*Gross-recovery payback excludes opex and is shown for comparison only: `capex ÷ gross × 12`. The commonly quoted "≈20 months" sensitivity is produced by the **net** payback in the reduced-fee case (`750,000 ÷ 446,000 × 12 ≈ 20 months`), which is also the column used for budgeting and approvals. None of these cases includes financing cost, tax, replacement cycles, inflation or revenue-share arrangements with public agencies.

**Indicative FX note:** 1 USD ≈ 1,080 RWF, **to be confirmed** with the central bank or the tender's official rate. At that indicative rate: capex ≈ RWF 810 million; Year-1 opex ≈ RWF 178.2 million; Year-1 net ≈ RWF 695.5 million; five-year cumulative ≈ RWF 3.23 billion. These conversions are for discussion only.

## Deployment phases

| Phase | Scope | Gate |
|---|---|---|
| 0 — Laboratory (complete) | Code, simulator, dashboard, firmware definitions, 26/26 tests | Reproducible offline demo |
| 1 — Kigali pilot | 5 surveyed junctions, 2 ambulances, 1 LoRa gateway, live camera at one site | Safety sign-off, RURA trial authorisation |
| 2 — Kayonza corridor | 8–12 junction mesh, Tap&Go bus PCU calibration, RNP alert channel | Measured latency and false-trigger rate |
| 3 — National layers | Live `*801#`, licensed Irembo/RNP format and appeals, SAMU webhooks, surveyed E/N/S nodes | Data-protection review and operator agreements |
| 4 — Scale | 50 intersections, central command, analytics licence, maintenance model | Procurement and audited benefit report |

## Asks of RURA / MININFRA and partners

1. Spectrum and equipment type-approval guidance for 433 MHz LoRa traffic safety devices, including antenna limits and Kigali field-trial conditions.
2. Authorisation and safety rules for a 5-junction pilot, including the ALL-RED transition and fail-safe red on lost communications.
3. Data-protection review covering plate images, retention periods, access control and audit logging.
4. Confirmed Irembo/RNP verification-code format, evidence acceptance criteria and appeals workflow.
5. SAMU/912 webhook endpoint at each referral hospital and an authorised contact for clinical validation of the countdown message.
6. MTN/Africa's Talking USSD callback registration, SMS credentials and numbering approval for `*801#`.
7. Surveyed junction coordinates and approach bearings for the first five sites and all three national corridors.
8. A nominated RURA/RNP/MININFRA contact to validate KPIs and replace the estimates in this model with pilot measurements.

---

## Conclusion

INZIRA AI demonstrates that a low-dependency command platform can unite mixed-fleet signal timing, offline emergency prioritisation, evidence-led enforcement and basic-phone/hospital national layers in one coherent state model. The prototype is validated by 26 passing tests, clean static checks and repeatable browser/endpoint probes, but it is explicitly **not** a production deployment: approvals, credentials, licensed data, surveyed coordinates and electrical certification remain outstanding. Under the stated assumptions, a 50-intersection programme is financially plausible with approximately 14-month simple payback and ~398% five-year ROI; the value of the model is that every assumption is visible and can be replaced with measured pilot evidence. The recommended next step is a constrained five-junction Kigali pilot with RURA safety oversight, followed by a corridor extension and only then a national procurement decision.

---

## Appendix — New files and environment variables

### Files added for this delivery

| Path | Purpose |
|---|---|
| `docs/INZIRA_AI_THESIS_AND_ROI.md` | This thesis, evaluation and five-year ROI proposal |
| `docs/HARDWARE_BREADBOARD_GUIDE.md` | Pin-by-pin miniature breadboard assembly, testing and compliance guide |
| `web/hospital.html` | ER triage tablet view at `/hospital` |
| `web/driver.html` | Moto-taxi/car PWA view at `/driver` |
| `web/manifest.webmanifest`, `web/sw.js`, `web/icon.svg` | Installable PWA shell for the companion views |

Existing modules (`main.py`, `server/ingabo_server.py`, `ai/core.py`, `web/app.js`, `README.md` and `docs/PROJECT_REPORT_INZIRA.md`) were extended to register the routes, expose the companion status keys and align the green-time formula with this report.

### Environment variables referenced by the platform

| Variable | Purpose | Behaviour when unset |
|---|---|---|
| `MTN_SMS_ENDPOINT` | Endpoint for MTN-style Kinyarwanda SMS/voice alert delivery | Alert formatting remains local; no network call |
| `MTN_API_TOKEN` | Token for the SMS/voice adapter | Adapter cannot authenticate; dashboard continues |
| `HOSPITAL_ER_WEBHOOK` | SAMU/912 or hospital ER webhook URL | Safe no-op; ER message retained on dashboard |
| `INZIRA_DB_FILE` | Path to the SQLite evidence ledger (default `inzira_ai_national.db` at repository root) | Default local database is used |
| `INZIRA_SIMULATE` | Set to `1` to start the simulator under the optional FastAPI/uvicorn mode | Standard `--simulate` flag can be used instead |
| `INZIRA_NO_UDP` | Set to `1` to disable the UDP 5005 gateway thread in FastAPI mode | UDP gateway listens on port 5005 |

**Endnote:** The 2026 source items in Chapter 2 are web research notes recorded in `docs/PITCH_RURA.md`. They require official confirmation before being presented to RURA as facts. Official Irembo/RNP, MTN/Africa's Talking and SAMU credentials or endpoints are not bundled with this repository.
