# INZIRA AI — Project Report (Prototype y'ubu)

**Izina ry'umushinga:** INZIRA AI (izina ry'ubucuruzi: **INZIRA Smart Mobility**)  
**Itariki:** 25 Nov 2026  
**Aho ukorerwa:** Rwanda (demo: Eastern `Kayonza — Rwamagana — Kigali`, Northern `Musanze — Nyabugogo — Kigali`, Southern `Huye — Muhanga — Kigali`; referral targets CHUK / King Faisal / Rwanda Military Hospital)  
**Status:** Prototype ikora, nta hardware yemewe muri production;coordinates z'igereranyo.

---

## 1. Incamake y'ubuyobozi

INZIRA AI ni sisitemu yo kugenzura amatara y'umuhanda ishingiye ku bwenge bwa artificele, yibanda ku **inzira z'ubutabazi**. Igereranya ubucucike bwa PCU (Passenger Car Unit) kuri kamera, yakira ibimenyetso by'ambulance biva kuri LoRa mesh cyangwa microphone, igafungura **green wave** ku masangano ari imbere y'ambulance, kandi yohereza amakuru ya ANPR kuri Polisi y'u Rwanda (RNP) mu Kinyarwanda. Muri iyi verisiyo hiyongereyeho urwego rw'igihugu: kuminika kwa **USSD `*801#`** kuri telephone isanzwe, **Irembo/RNP verification ledger** ifite evidence snapshots na appeals, **ER/SAMU 912 sync**, na **national corridor switcher**.

Impinduka y'izina (kuva kuri izina ryari ribanzwe kuri **INZIRA AI**) yashingiwe ku mpamvu ebyiri: (1) ijambo *inzira* risobanura umuhanda, icyerekezo no gufungura inzira y'ambulance; (2) hari **Ingabo.AI (iai.rw)** izwi muri Kigali mu compliance/risk — kwirinda kuvangwa n'izindi serivisi no kubungabunga IP/trademark.

---

## 2. Intego

1. Kugabanya igihe ambulance itegereza ku masangano.
2. Gukoresha PCU nyayo (moto, imodoka, bisi za Tap&Go, amakamyo) aho kuba timer ihamye.
3. Guhuza kamera (YOLOv8), LoRa (ESP32), na command centre kuri ecran imwe.
4. Kumenyesha RNP vuba: lane obstruction, red-light, n'ibinyabiziga biri kuri stolen-plate watchlist.
5. Gutanga ibipimo by'ingaruka: ETA, RSSI, siren Hz/dB, CO₂/fuel/time yizigamiwe.
6. Kugeza inzira y'ubutabazi kuri telephone isanzwe binyuze muri USSD `*801#`, nta internet.
7. Guha umushoferi uburenganzira bwo kumenya icyaha no gutanga ubujurire kuri `/verify` (Irembo/RNP pattern).
8. Kumenyesha ER countdown kuri 912/SAMU no guhindura corridor y'igihugu (East/North/South).

---

## 3. Imiterere ya sisitemu

```
Camera / YOLOv8  ──POST /api/event──┐
ESP32 (LoRa UDP 5005) ──────────────┤
Microphone (siren AI) ──────────────┼──► Hub (single source of truth)
Basic phone *801# ──POST /api/ussd──┤            │
Dashboard (SSE /api/stream) ◄───────┘        │
Operator buttons ──POST /api/trigger─────────┤
                                             ├─ /api/status (FastAPI-compatible)
                                             ├─ /api/state  (full live state)
                                             ├─ /api/brand  (canonical brand strings)
                                             ├─ /api/corridors (E/N/S nodes)
├─ /api/verify + /api/appeal + /verify
├─ /api/export_rnp (CSV evidence)
└─ web/index.html + verify.html + app.js + styles.css
```

**Entry point:** `main.py`. Ikora mu buryo bubiri busesha Hub imwe:

- `py -3 main.py --simulate` — server ya stdlib, nta dependency.
- `INZIRA_SIMULATE=1` (na `INZIRA_NO_UDP=1` niba UDP idakenewe); `uvicorn main:app --reload --port 8000` uko FastAPI yashyizweho (`py -3 -m pip install fastapi uvicorn`).

---

## 4. Ibice byashyizwe mu bikorwa

### 4.1 PCU Vision & Dynamic Green Time
`ai/core.py` ikoresha: moto `0.4`, imodoka `1.0`, bisi `2.5`, camion `3.0`.  
`green_time = min(90, max(15, round(15 + PCU × 1.4)))`. `ai/vision.py` yohereza density + breakdown (`moto/car/bus/truck`) kuri `/api/event`.

### 4.2 LoRa Green Wave (offline)
UDP port `5005`: packet `{"id","lat","lon","heading","emergency":true}` → isangano riri muri radius `400 m` rihinduka `GREEN_WAVE` (999 s hold kugeza TTL ishaje). Firmware ya ESP32 iri muri `firmware/`.

### 4.3 Multi-Ambulance Triage
Buri unit ifite `priority` na `severity`. Ufite priority yo hejuru ni we uyobora corridor; iyindi isubira muri `NORMAL`. `triage` API yinjiza `AMB_02 (P3, critical)` kugira ngo bigeragezwe.

### 4.4 ANPR + Stolen Plate Watchlist
`ai/plate_reader.py` (Tesseract n'ubusa, `--mock-plate` kuri demo). Iyo plate ihuye na `RAG 412 B`, `RAK 975 K`, cyangwa `RAD 318 C` → tag `STOLEN PLATE`, `watchlist_hits` +1, no kumenyesha RNP Dispatch.

### 4.5 Kinyarwanda Voice Alerts
`integrations/mtn_voice.py` ikora alert muri Kinyarwanda kuri SMS/USSD (`MTN USSD 845 / SMS`). Nta credentials muri code; `MTN_SMS_ENDPOINT` na `MTN_API_TOKEN` byashyirwa muri environment. Iyo endpoint itarabonetse, sisitemu ikomeza gukora (safe no-op).

### 4.6 Acoustic Siren + LoRa Telemetry
`920 Hz / 102 dB` na `-74 dBm (MESH OK)` byerekanwa kuri ecran. Siren backup ikora nta interineti; LoRa ikomeza kugeza RSSI ipfuye.

### 4.7 Hospital Routing & ETA
Corridor: `Kayonza Axis → Gikomero → Kacyiru → Kigali CBD → Nyarugenge / CHUK`. ETA `max(1, (len(NODES) - 1 - idx) × 3)` min; destination `CHUK / King Faisal Hospital`.

### 4.8 CO₂ Tracker
Estimation yumvikana: green wave imwe izigama idling ya ~30 vehicles × 18 s; fuel `0.55 L/h`; emission `2.31 kg CO₂/L`. Ibi **si certified carbon accounting** — ni igipimo cyo kugereranya impinduka muri pilot. Dashboard yongeraho litiro za fuel n'iminota byizigamiwe.

### 4.9 USSD `*801#` (basic phone, zero internet)
`integrations/ussd.py` isoma USSD text yoherejwe na Africa's Talking (cyangwa `*801*2#` yandikishijwe na operator). Menu: `1=Kayonza→CHUK`, `2=Rwamagana→King Faisal`, `3=Musanze→CHUK`, `4=Huye→Kigali`, `9=road hazard → RTDA/RNP`, `0=cancel`. Ihitamo rya corridor rihindura nodes, hospital target na ER gate, rikurikirwa na green wave + ER 912 notification. Nta smartphone, nta mobile data bisabwa.

### 4.10 Irembo / RNP verification & appeals
`server/ledger.py` ibika buri ANPR violation muri SQLite: `ref_code` (`IRM-#####`), plate, corridor, intersection, itariki, offense, `fine_rwf`, na `evidence` (camera, snapshot id, ambulance id, LoRa RSSI). `GET /api/verify?plate=...` cyangwa `?ref=...` isubiza ibimenyetso; `POST /api/appeal` yandika ubujurire; `GET /api/export_rnp` itanga CSV. Portal y'umushoferi iri kuri `/verify`. Iri ni **Irembo-style demo ledger**, si connection yemewe kuri Irembo.

### 4.11 Hospital ER / SAMU 912 sync
`integrations/hospital_sync.py` ikora payload: `Trauma Unit arriving in {eta} min — {gate} cleared`, yohereza kuri `HOSPITAL_ER_WEBHOOK` niba yashyizweho. Iyo webhook itaboneka, notification iguma kuri dashboard (safe no-op) — patient care ntibigirwa interineti. Buri green wave cyangwa advance ya ambulance ivugaza ER countdown.

### 4.12 National Corridor Switcher
`ai/corridors.py` ifite Eastern (`Kayonza — Rwamagana — Kigali`), Northern (`Musanze — Nyabugogo — Kigali`) na Southern (`Huye — Muhanga — Kigali`).Dropdown ya dashboard cyangwa `POST /api/trigger {"action":"switch","corridor":"NORTH"}` ihindura nodes, signals, ETA, hospital target na ER gate. Simulator ikurikira corridor yatoranyijwe. Coordinates ni izo gereranyo; surveying ya RURA irakenewe.

### 4.13 Companion Views (`/hospital` na `/driver`)
`web/hospital.html` ni ecran ya tablet ya ER: countdown ya `er_countdown_seconds`, priority `P1 Trauma`, ambulance ya triage, telemetry (RSSI, siren, solar, AQI), queue hamwe na checklist y'iteguro. `web/driver.html` ni PWA y'abamotari: ikoresha GPS (haversine) cyangwa demo ya 500 m; iyo Green Wave ikora muri radius ya 500 m, ecran izaka itukura kandi ivuge mu Kinyarwanda *"Hagarika! Inzira y'ubutabazi iri hafi — tega inzira."* `manifest.webmanifest`, `sw.js` na `icon.svg` bituma izi ecran zishyirwa kuri telephone. `/api/status` yongeraho `patient_priority`, `green_wave_active`, `er_countdown_seconds`, `active_lat`, `active_lon`.

---

## 5. API (contract)

| Endpoint | Ibisobanuro |
|---|---|
| `GET /api/status` | `pcu`, `green_duration`, `green_waves`, `events`, `mode`, `green_wave_active`, `patient_priority`, `er_countdown_seconds`, `active_node`, `active_lat`, `active_lon`, `corridor`, `corridor_label`, `nodes`, `hospital_target`, `er_gate`, `er_sync`, `ussd`, `verification`, `last_violation`, `ambulance`, `ambulances`, `selected_unit`, `vehicles`, `lora_rssi`, `siren_db`, `siren_hz`, `watchlist_hits`, `co2`, `time_saved_min`, `solar_pct`, `aqi`, `rain_mode`, `logs`, `brand` |
| `POST /api/trigger` | `{"action":"green_wave" \| "event" \| "anpr" \| "stolen_plate" \| "triage" \| "siren_backup" \| "switch" \| "ussd" \| "rain" \| "er_sync" \| "verify" \| "appeal" \| "reset", "corridor":"EAST\|NORTH\|SOUTH"}` |
| `POST /api/ussd` | `{"text":"*801*2#","msisdn":"0788..."}` → corridor + hospital + green wave + ER |
| `GET /api/corridors` | Eastern / Northern / Southern node definitions |
| `GET /api/verify` | `?plate=RAG 412 B` cyangwa `?ref=IRM-12345` → records + evidence + appeal |
| `POST /api/appeal` | `{"ref":"IRM-12345","reason":"..."}` |
| `GET /api/export_rnp` | CSV y'ibimenyetso kuri RNP |
| `GET /verify` | Driver verification portal |
| `GET /hospital` | ER triage tablet view |
| `GET /driver` | Moto-taxi PWA view |
| `GET /manifest.webmanifest`, `/sw.js`, `/icon.svg` | PWA shell y' companion views |
| `GET /api/state` | State yose (units, signals, events, stats) |
| `POST /api/event` | Kwinjiza camera / gateway / microphone event |
| `GET /api/stream` | Server-Sent Events (live feed) |
| `GET /api/health`, `GET /api/brand` | Health n'izina ryemewe |

Brand yemewe muri `server/brand.py`:

- `<title>INZIRA AI • Rwanda National Command</title>`
- Logo: `IZ`
- Header: `INZIRA AI — Smart Traffic & Emergency Corridor Control`

---

## 6. Ibyemezo by'igerageza (verified)

- `py -3 -m unittest discover -s tests -v` → **26/26 tests passed** (core + API + HTTP routes + national layers).
- `py -3 -m py_compile ...` → OK kuri `main.py`, `ai/`, `server/`, `integrations/`, `tests/`; `node --check web/app.js` → OK.
- Browser (`http://127.0.0.1:8000`): `GREEN DURATION`, `undefineds:false`, console errors `0`; buto zose zitanga state yitezwe.
- `/api/status`: keys zose ziriho, example log `PCU 10.5 → Kigali CBD allocated 30s Green (NORMAL)`.
- `/api/trigger` `stolen_plate`: `STOLEN PLATE → RNP Dispatch`, `VOICE AI` muri Kinyarwanda.
- `/api/ussd` `*801*2#`: `Rwamagana → King Faisal`, hospital `King Faisal Hospital`, gate `Gate B`.
- `/api/trigger` `er_sync`: `Trauma Unit arriving in N min — Gate cleared` (webhook safe no-op).
- `/api/verify` + `/api/appeal` + `/api/export_rnp`: ref `IRM-#####`, evidence snapshot na appeal byagaragaye muri HTTP route test.
- `/hospital`, `/driver`, `/manifest.webmanifest`, `/sw.js`, `/icon.svg`: byose bisubiza 200 muri HTTP route test; driver ifite `WARN_DISTANCE = 500`.
- Thesis package: `docs/INZIRA_AI_THESIS_AND_ROI.md` (Chapters 1–5 + ROI) na `docs/HARDWARE_BREADBOARD_GUIDE.md` (pin-by-pin assembly).

---

## 7. Limitation z'ubu (zitavugwa nka zimaze gukemuka)

1. YOLO model ntabwo yahuguwe ku mabara y'ambulance z'u Rwanda; iyemezwa ry'ambulance rishingiye kuri class names/LoRa/siren hook.
2. Nta dataset yemewe ya plaque z'u Rwanda; ANPR ni optional (Tesseract) kandi demo ikoresha mock.
3. Coordonnées z'amasangano ni izo gereranyo; zigomba gusimbuzwa surveyed coordinates za RURA.
4. Watchlist ni list ya demo; production igomba kuva kuri RNP secure service.
5. CO₂ ni estimate yo kugereranya, si audit ya karuboni.
6. Firmware ntiyageragejwe ku relay ya 220 V; RURA/RNP bagomba kwemeza wiring n'umutekano.
7. `*801#` ni adapter/parser; nta Africa's Talking / MTN USSD credentials zashyizweho — production igomba kwemeza callback URL na session handling.
8. Ledger ya Irembo ni SQLite y'igereranyo; nta connection yemewe kuri Irembo/RNP, kandi appeal processing ni demo.
9. Hospital sync ni safe no-op nta `HOSPITAL_ER_WEBHOOK`; SAMU/912 igomba gutanga endpoint yemewe na data-protection review.
10. Coordonnées za corridor nodes ni izo gereranyo; nodes za Northern/Southern zigomba gupimwa na RURA/RTDA.
11. Ecran ya `/driver` isaba GPS/ijwi byemewe na browser; demo ya 500 m ni iy'igaregarezo, ntabwo ari geofencing yemewe. `/hospital` ikoresha countdown ya demo; ntibigomba gusimbuza uburyo bwa SAMU bwo kwakira abarwayi.

---

## 8. Inzira ya nyuma (roadmap)

| Icyiciro | Igihe | Ibyo |
|---|---|---|
| Pilot junjctions 5 | 6 weeks | surveyed coordinates, live kamera 1, LoRa gateway 1 |
| RNP integration | +4 weeks | secure watchlist, SMS/USSD gateway, audit log |
| RURA certification | +8 weeks | signal safety interlocks, fail-safe red on lost comms |
| National layers | +6 weeks | Africa's Talking `*801#`, Irembo/RNP ledger + appeals, SAMU 912 webhook, surveyed corridor nodes |
| Scale Kigali | +6 months | edge 5G inference (MTN pattern), 20 junctions, command centre |

---

## 9. Ibyo dusaba kugira ngo pilot itangire

1. Amasangano 5 yatoranyijwe na RURA + coordonnées zayo.
2. Amabwiriza y'umutekano w'amatara (fail-safe) yemewe na RURA.
3. RNP: uburenganzira bwo kumenyesha no kubona watchlist.
4. MTN/Viamo: inzira ya USSD/SMS (credentials muri environment, nta code).
5. Icyemezo cy'izina **INZIRA AI** kwa nyir'umushinga (ryemewe muri iyi verisiyo).
6. Africa's Talking/USSD callback na MTN SMS credentials (muri environment gusa) kugira ngo `*801#` ikore ku mbuga.
7. Irembo/RNP: format yemewe ya verification code n'uburyo bwo kwakira appeals; SAMU: `HOSPITAL_ER_WEBHOOK` kuri buri referral hospital.

---

## 10. Imanzi z'inyandiko

- `README.md` — quickstart, architecture, API n'env vars.
- `docs/PITCH_RURA.md` — isesengura rya RURA/Polisi/MININFRA n'izina rihanganye.
- `docs/PITCH_SCRIPT_INZIRA.md` — script ya pitch mu minota 3 (harimo national layers).
- Iyi raporo — `docs/PROJECT_REPORT_INZIRA.md`.
- `docs/INZIRA_AI_THESIS_AND_ROI.md` — Chapters 1–5, ibizamini, na modeli y'imari y'imyaka 5 (RURA/MININFRA).
- `docs/HARDWARE_BREADBOARD_GUIDE.md` — wiring pin-by-pin, BOM, safety n'uburyo bwo gupima mini-model.
- Modules z'urwego rw'igihugu: `ai/corridors.py`, `integrations/ussd.py`, `integrations/hospital_sync.py`, `server/ledger.py`, `web/verify.html`, `web/hospital.html`, `web/driver.html`.
