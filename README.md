# INZIRA AI — prototype ikora nonaha

Sisitemu y'ikoranabuhanga rihanitse ku muhanda: **PCU-aware AI vision**, **LoRaWAN emergency green wave**, **instant violation alert**, plus four national layers: **USSD `*801#`**, **Irembo/RNP verification + appeals**, **hospital ER / SAMU 912 sync**, and a **national corridor switcher**. Harimo kandi companion views ebyiri: **`/hospital` ER triage tablet** na **`/driver` moto-taxi PWA**. Iyi repo irimo prototype wneguza ukoresheje mudasobwa yawe, nta kamera nta ESP32 bitarasetsa.

## Icyo wakora mbere (iminota 2)

Inzira yoroshye (project isanzwe, nta mashya):

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"
.\START.ps1 -OpenBrowser
```

Cyangwa intambwe ku yindi:

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"

# 1. Kugenzura ubwonko bwa AI (nta library ziyongera zikenewe)
py -3 -m unittest discover -s tests -v

# 2. Gutegura Admin wa mbere (password ≥12, phone ya Rwanda)
py -3 server/auth.py create-admin "Admin" admin@inzira.local 0788000000 "ChangeThisPassword123!"

# 3. Gutangiza server + simulator (entry point imwe)
py -3 main.py --simulate

# 4. Kwinjira: http://127.0.0.1:8000/login  (uzajya utwarwa kuri dashboard)
#    Public demo (nta account): http://127.0.0.1:8000/demo
```

Dashboard izerekana: ikarita ya Kigali, **corridor switcher** (Eastern / Northern / Southern), USSD simulator `*801#`, ambulance ebyiri muri **triage**, amatara ahinduka icyatsi (green wave), ANPR/stolen-plate alerts, **ER 912 banner**, Kinyarwanda voice alerts, CO₂/fuel/time-saved KPIs na telemetry. Kanda **ANPR Alert**, **Stolen plate**, **Add critical AMB**, **ER 912 Sync**, **Rain Safety**, **USSD trigger**, cyangwa **Reset / Normal** kugira ngo ubone uburyo bwose. Irembo/RNP verification iri kuri `http://127.0.0.1:8000/verify` no mu panel yo ku ruhande. Ecran ya ER iri kuri `http://127.0.0.1:8000/hospital`; PWA y'abamotari iri kuri `http://127.0.0.1:8000/driver` (ifite GPS cyangwa demo ya 500 m).

Niba ufite kamera gusa (nta server): fungura `web/index.html` muri browser — dashboard ikoresha simulator y'imbere (offline mode).

## Imiterere

| File | Icyo ikora |
|---|---|
| `main.py` | Entry point: `py -3 main.py --simulate` cyangwa optional `uvicorn main:app`; ifite `BRAND_TITLE/BRAND_LOGO/BRAND_HEADER` |
| `server/brand.py` | Izina ryemewe: `INZIRA AI • Rwanda National Command`, logo `IZ`, header `INZIRA AI — Smart Traffic & Emergency Corridor Control` |
| `ai/core.py` | Ubwonko: PCU, green time, haversine, 400 m corridor, decision logic (nta dependency) |
| `ai/features.py` | Stolen-plate watchlist, multi-ambulance triage, ETA, CO₂ estimate |
| `ai/corridors.py` | Eastern / Northern / Southern corridor nodes, hospital target, ER gate |
| `ai/vision.py` | YOLOv8 + OpenCV, ANPR, kohereza events kuri server. `--simulate` ikora nta model |
| `ai/plate_reader.py` | ANPR optional (Tesseract); isubiza `None` niba itaboneka |
| `server/ingabo_server.py` | HTTP + SSE + UDP gateway (stdlib gusa), state live, simulator |
| `web/` | Dashboard y'u Polisi: ikarita, corridor strip, USSD, ER sync, Irembo panel, alerts |
| `web/verify.html` | Driver-facing `/verify` portal: plate/ref lookup, evidence, appeals, RNP CSV |
| `web/hospital.html` | `/hospital` ER triage tablet: P1 Trauma countdown, telemetry, triage queue, readiness |
| `web/driver.html` | `/driver` moto PWA: red flash + Kinyarwanda speech within 500 m of Green Wave |
| `web/manifest.webmanifest`, `web/sw.js`, `web/icon.svg` | Installable PWA shell for the driver/ER companion views |
| `firmware/ambulance_tx/` | ESP32 + GPS + LoRa: packet ya 1 Hz |
| `firmware/traffic_controller/` | ESP32 + LoRa + relay: green wave, mesh, safety all-red |
| `integrations/mtn_voice.py` | Kinyarwanda voice/SMS alert adapter (MTN USSD/SMS pattern) |
| `integrations/ussd.py` | Africa's Talking `*801#` menu parser (basic phones, zero internet) |
| `integrations/hospital_sync.py` | SAMU/912 ER webhook payload + safe no-op sender |
| `server/ledger.py` | SQLite violation ledger: evidence snapshots, verification codes, appeals, CSV |
| `server/auth.py` | Accounts, PBKDF2 password hashing, sessions, roles, resets, audit log (users DB yihariye) |
| `server/auth_http.py` | Cookies, CSRF, RBAC checks, security headers, rate limit — ikoreshwa na server zombi |
| `web/common.js` | Browser CSRF helper, session/demo banner, read-only demo guard |
| `web/auth.js` | Login / register / forgot / reset / account logic |
| `web/login.html`, `register.html`, `forgot.html`, `reset.html`, `account.html` | Account UI (nta dashboard nshya yubatswe) |
| `docs/PITCH_RURA.md` | Uko byatandukanywa na RURA / Polisi / MININFRA + izina rihanganye na Ingabo.AI |
| `docs/PITCH_SCRIPT_INZIRA.md` | Pitch script y'iminota 3 mu izina rya INZIRA AI |
| `docs/PROJECT_REPORT_INZIRA.md` | Project report y'ibice byose byashyizwe mu bikorwa |
| `docs/INZIRA_AI_THESIS_AND_ROI.md` | Chapters 1–5, testing evidence, 5-year ROI model na RURA/MININFRA proposal |
| `docs/HARDWARE_BREADBOARD_GUIDE.md` | Pin-by-pin ESP32 + SX1278 + LED wiring, assembly, testing na safety |
| `docs/DEPLOYMENT_SECURITY.md` | Public demo, accounts/RBAC, HTTPS reverse proxy, database protection, go-live checklist |

## Kosora kwa code ya mbere

Muri code wohereje, `emergency_detected` yari `False` buri gihe — nta hantu yahindurwaga — bityo `calculate_green_time()` ntizigera isubiza `999`. Muri `ai/core.py` no muri `ai/vision.py`, emergency iterwa na:

1. **LoRa packet** (ESp32 iri muri Ambulance) → `decide_signal()`;
2. **Custom YOLO model** yongeraho class `ambulance`/`police` (COCO ntabwo ifite ambulance);
3. **Audio siren backup** (ESP32 microphone/_gpio) igihamya igihe LoRa itakiri.

## AI nyayo (kora nyuma yo kwishyiriraho)

```powershell
# Ibi ni ibyo kamera gusa; ntibikenewe kuri server ya internet.
py -3 -m pip install -r requirements-vision.txt
py -3 ai/vision.py --source 0 --server http://127.0.0.1:8000 --junction-lat -1.9441 --junction-lon 30.0619
```

`--source` ishobora kuba `0` (webcam), inzira ya video, cyangwa `rtsp://...`. Koresha `--headless` kuri Raspberry Pi. Kugira ngo hamenyekane ambulance, training ya YOLO igomba kongeramo class yabyo; niba ubiteganya, shiraho `--model path/to/ambulance_yolov8.pt`.

## Hardware (ESP32)

- Ambulance Unit: ESP32 + NEO-6M GPS + SX1278 433 MHz. Iohereza JSON buri segonda: `id, lat, lon, speed, heading, emergency, seq`.
- Traffic Controller: ESP32 + SX1278 + relay 2. Ihindura RED → **ALL-RED (2 s)** → GREEN. Ikwirakwiza packet ku matara akurikiraho (mesh, `hop` ≤ 4).
- Iyo LoRa itakiri (10 s), controller isubira ku cyiciro gisanzwe; audio siren detection iba backup.

Inyandiko za Arduino ziri muri `firmware/`. Pin-by-pin wiring, BOM, safety n'uburyo bwo gupima mini-model biri muri `docs/HARDWARE_BREADBOARD_GUIDE.md`. Kugenzura ibyemezo bya radio na data protection mu Rwanda (RURA / Polisi / MININFRA) ni intambwe ya mbere mbere yo gushyira mu muhanda — biri muri pitch doc.

## API compatibility (FastAPI-style endpoints)

Server yacu ni stdlib, ariko ifite endpoints zisanzwe z'uko wabitekerezaga:

```
GET  /api/status     -> {pcu, green_duration, green_waves, events, mode,
                         active_node, corridor, corridor_label, nodes[],
                         hospital_target, er_gate, er_sync, ussd, verification[],
                         last_violation, ambulance, ambulances[], selected_unit,
                         vehicles{moto,car,bus,truck}, lora_rssi, siren_db,
                         siren_hz, watchlist_hits, co2{saved_kg,...},
                         patient_priority, green_wave_active, er_countdown_seconds,
                         active_lat, active_lon,
                         time_saved_min, solar_pct, aqi, rain_mode, logs[], brand}
POST /api/trigger    -> {"action": "green_wave" | "event" | "anpr" | "stolen_plate"
                         | "triage" | "siren_backup" | "switch" | "ussd"
                         | "rain" | "er_sync" | "verify" | "appeal" | "reset",
                         "corridor": "EAST"|"NORTH"|"SOUTH", ...}
POST /api/ussd       -> {"text": "*801*2#", "msisdn": "0788..."}
GET  /api/corridors  -> Eastern / Northern / Southern node definitions
GET  /api/verify     -> ?plate=RAG 412 B or ?ref=IRM-12345 (evidence + appeal)
POST /api/appeal     -> {"ref": "IRM-12345", "reason": "..."}
GET  /api/export_rnp -> CSV evidence export for RNP
GET  /verify         -> driver verification portal
GET  /hospital       -> ER triage tablet (P1 Trauma countdown + telemetry)
GET  /driver         -> moto-taxi PWA (red flash + Kinyarwanda warning within 500 m)
GET  /manifest.webmanifest, /sw.js, /icon.svg -> installable companion PWA shell
GET  /api/state      -> live full state (units, signals, events)
POST /api/event      -> ingest camera / gateway event
GET  /api/stream     -> Server-Sent Events (dashboard live feed)
GET  /api/brand      -> canonical INZIRA AI brand strings

# Accounts (hybrid public demo + signed-in platform)
GET  /demo           -> public read-only simulated dashboard (sets demo cookie)
GET  /login, /register, /forgot, /reset, /account -> account pages
GET  /api/auth/me    -> {authenticated, user, demo, csrf, roles}
POST /api/auth/register -> {full_name, email, phone, password, confirm}
POST /api/auth/login    -> {email, password}  (HttpOnly session cookie + CSRF)
POST /api/auth/logout, /api/auth/profile, /api/auth/password
POST /api/auth/forgot, /api/auth/reset -> {email} / {token, password, confirm}
GET  /api/auth/users, POST /api/auth/role -> Admin yonyine (RBAC)
```

**Security rule:** buri POST isaba `X-CSRF-Token` ihuye na cookie na session ya user.
`/demo` yemera GET gusa; POST zose zisubiza `403`. API z'ingenzi (`/api/status`,
`/api/state`, `/api/stream`, `/api/verify`, `/api/export_rnp`, `/api/trigger`,
`/api/event`, `/api/ussd`, `/api/appeal`) zisaba login cyangwa demo idasoma gusa.
Database ebyiri zitandukanye: `inzira_ai_national.db` (ibimenyetso) na
`inzira_ai_users.db` (konti) — nta nzira ya HTTP izigeraho.

Niba ukunda uvicorn: `py -3 -m pip install fastapi uvicorn` hanyuma
`INZIRA_SIMULATE=1 uvicorn main:app --reload --port 8000`. `main.py` ikoresha Hub imwe,
nka server isanzwe — nta state ibiri itandukanye.

Environment vars zidashyirwa muri code: `MTN_SMS_ENDPOINT`, `MTN_API_TOKEN`, `HOSPITAL_ER_WEBHOOK`, `INZIRA_DB_FILE`, `INZIRA_USERS_DB`, `INZIRA_ADMIN_EMAIL`, `INZIRA_ADMIN_PASSWORD`, `INZIRA_PUBLIC_DEMO`, `INZIRA_HOST`, `INZIRA_PORT`. Ikarita nyayo irakoresha **Leaflet yaho + CARTO Dark Matter** (igihugu cyose cy'u Rwanda, nta token). Ushaka Mapbox: `INZIRA_MAP_PROVIDER=mapbox` na `INZIRA_MAP_TOKEN=pk....` (browser token, ihindurwa na domain). Amakuru y'ukuri: `INZIRA_GPS_TOKEN` na `INZIRA_TRAFFIC_TOKEN` (ntibishyirwa muri browser). Umurongo w'umuhondo "SIMULATION ONLY" ukurwaho gusa iyo `INZIRA_LIVE_MODE=1`, `INZIRA_SIMULATE=0`, na izo token zombi zishyizweho — ntibyemewe kugeza habonetse uburenganzira bwa RURA/RNP/MININFRA. Nta endpoint yashyizweho, USSD/SMS/ER portals zikora neza muri dashboard (safe no-op).

### Konti n'uburenganzira (hybrid)

| Role (izina mu UI) | Iyo yemera |
|---|---|
| Admin | Sisitemu yose, panel ya "Gerageza sisitemu", guhindura roles za abandi |
| Traffic Officer (Traffic Police / RNP) | Dashboard + verify, RNP CSV, events/USSD/appeals, green wave, corridor, siren |
| Hospital (Hospital ER) | `/hospital` gusa, telemetry, ER sync/triage/green-wave request |
| Driver (Ambulance Driver) | `/driver` gusa, status/stream; nta verify, nta green wave, nta ANPR |
| Public User | `/verify` gusa, appeal, status; nta dashboard/ER/driver, nta control |
| Anonymous demo | `/demo` gusa: simulation, GET gusa, nta ledger, nta hardware |

Abiyandikisha bashya bahabwa **Public User**. Admin ni we wenyine ushobora
kuzamura umuntu ku yindi role muri `/account` (cyangwa `py -3 server/auth.py set-role ID ROLE`).
Guhindura role kuvana session zose z'umuntu kugira ngo uburenganzira bushya bushake gusubirwamo.
Kwibagirwa password: `/forgot` ikora token y'iminota 30 ikoreshwa rimwe; kohereza
ukoresheje SMTP/API ni intambwe yo kushyira kuri internet (token irerekanwa muri demo).

Uburyo bwo kuyishyira kuri internet (HTTPS, reverse proxy, cookies `Secure`,
firewall ya UDP 5005, gutangiza `--host 0.0.0.0`, no-real-hardware disclaimer)
biri muri `docs/DEPLOYMENT_SECURITY.md`.

Inshingano za Admin (kwezwa abakoresha, GPS/LoRa devices, monitoring, reports,
data privacy) ziri muri `docs/ADMIN_OPERATIONS.md`. Icyiciro cya Pilot na
Public launch kiri muri `docs/DEPLOYMENT_STRATEGY.md`, n'urupapuro rwa demo
rwo kwerekana abacamanza kiri muri `docs/PRESENTATION_CHECKLIST.md`.

## Deploy kuri Render (Blueprint — URL nyayo mu minota 5)

Folder yo muri mudasobwa ni `ingabo-traffic-ai`, ariko repository ya GitHub
ishobora kwitwa `inzira-ai` — izina rya repo ntirihindura code.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/YOUR_GITHUB_USERNAME/inzira-ai)

> Simbuza `YOUR_GITHUB_USERNAME` muri link iri hejuru mbere yo kuyikanda.
> Ntibishoboka kuyikoresha nta login ya GitHub/Render; intambwe zose ziri muri
> `docs/RENDER_GO_LIVE.md`.

1. `requirements.txt` ifite gusa `fastapi`, `uvicorn`, `pydantic`.
   Ibyo kamera / YOLO byerekezo biri muri `requirements-vision.txt` (ntibishyirwa kuri server).
2. Hanga repo `inzira-ai` kuri GitHub (public, cyangwa private + Render GitHub App),
   hanyuma muri folder iyi:

   ```powershell
   git remote set-url origin https://github.com/YOUR_GITHUB_USERNAME/inzira-ai.git
   git push -u origin main
   ```

3. Render → **New + → Blueprint** → connect repo `inzira-ai` → branch `main`
   → Blueprint Path `render.yaml` → **Deploy Blueprint**.
   (Ukanda buto iri hejuru byuzuza izo ntambwe zose.)
4. `render.yaml` yamaze gushyiramo Build Command
   `pip install -r requirements.txt`, Start Command
   `uvicorn main:app --host 0.0.0.0 --port $PORT`, `/api/health`, Leaflet, demo
   read-only na `INZIRA_ADMIN_PASSWORD` yakozwe na Render. **Soma password muri
   Render Dashboard → Environment → `INZIRA_ADMIN_PASSWORD`, hanyuma uyihindure.**
5. Ikarita nyayo ya Leaflet ikora nta token. Ushaka Mapbox ongera
   `INZIRA_MAP_PROVIDER=mapbox` na `INZIRA_MAP_TOKEN=pk....`.
   `INZIRA_GPS_TOKEN` na `INZIRA_TRAFFIC_TOKEN` ubisige ari ubusa kugeza
   amakuru y'ukuri yemewe; `INZIRA_LIVE_MODE=1` izakuraho umurongo w'umuhondo.

**Persistent accounts:** `render.yaml` ni Free plan, filesystem irahinduka
(ephemeral): konti ziribagirwa kuri buri restart. Kugira ngo konti zibike,
koresha `render.prod.yaml` (paid `starter` + disk `/var/data/inzira`) nk'uko
byanditswe muri `docs/RENDER_GO_LIVE.md`. Ntukemere `INZIRA_LIVE_MODE=1`
kugeza RURA/RNP/MININFRA bemeye kandi feeds z'ukuri zapimwe.

Kugenzura: `py -3 scripts/smoke_test.py https://<url>` hanyuma
`/api/health`, `/demo`, `/login`, `/driver`, `/verify`. URL ntivugwa ko iri live
kugeza smoke test ikozwe kuriyo URL nyayo.

### Ibyo byakosowe muri iyi version

- `GREEN DURATION` (si "GREEN SEASON"): value isoma `green_seconds ?? green_time ?? duration`, nta `undefined`.
- Log ya PCU ivuga **intersection** na **action**: `PCU 10.5 → Kigali CBD allocated 30s Green (NORMAL)`.
- Buto ya **Reset / Normal** isubiriza amatara muri dynamic PCU mode (sibyo "Reply").
- ANPR obstruction catcher: plaque z'u Rwanda nka `RAG 412 B` → `RNP Dispatch`.
- Telemetry: LoRa RSSI + siren Hz/dB byerekanwa live, n'ETA ya Kayonza → CHUK / King Faisal.
- **CO₂ Tracker**, **Multi-Ambulance Triage** (`AMB_02` P3 critical), **Stolen Plate Watchlist** (`RAG 412 B` → RNP), na **Kinyarwanda Voice Alerts** byari byose muri dashboard/API.
- Izina ryemewe: **INZIRA AI** / **INZIRA Smart Mobility** (`main.py`, `server/brand.py`, dashboard, firmware na docs).
- **USSD `*801#`**: `1=Kayonza→CHUK`, `2=Rwamagana→King Faisal`, `3=Musanze→CHUK`, `4=Huye→Kigali`, `9=road hazard → RTDA/RNP`; nta internet/smartphone.
- **Irembo/RNP ledger**: buri ANPR violation ibona `IRM-#####` + timestamped evidence snapshot; driver abaza kuri `/verify` cyangwa SMS.
- **ER 912 sync**: green wave isunika `Trauma Unit arriving in N min — Gate cleared` kuri hospital webhook (no-op nta endpoint).
- **Corridor switcher**: Eastern (`Kayonza — Rwamagana — Kigali`), Northern (`Musanze — Nyabugogo — Kigali`), Southern (`Huye — Muhanga — Kigali`); nodes, ETA na hospital target bihinduka uko corridor ihinduka.
- **Companion views**: `/hospital` (ER countdown, P1 Trauma, triage queue) na `/driver` (GPS cyangwa demo 500 m, red flash + Kinyarwanda speech); byombi bifite PWA manifest/service worker.
- **Status additions**: `patient_priority`, `green_wave_active`, `er_countdown_seconds`, `active_lat`, `active_lon`.
- **Documentation package**: `docs/INZIRA_AI_THESIS_AND_ROI.md` (Chapters 1–5 + 5-year ROI) na `docs/HARDWARE_BREADBOARD_GUIDE.md` (pin-by-pin assembly).

## Ibiri prototype (sibyo byose byarangiye)

- Ikarita ni **Leaflet yaho + CARTO Dark Matter** (coordonnees nyayo, nta token),
  ifite urugomero rw'u Rwanda (Natural Earth) n'umuhanda wa Kayonza–Kigali. Nta SVG
  ya schematic; niba library y'ikarita yabujijwe, hagaragara ubutumwa bwo kuburira. Si GIS yemewe na RURA.
- ANPR ikoresha OCR gusa niba Tesseract yashyizweho; muri demo ikoresha plate y'igereranyo.
- Login/auth iriho ubu (session + CSRF + RBAC), ariko nta email/SMS verification ya account; email y'iyandikisha ntizapimwa kuri SMTP. TLS ni itandukaniro rya reverse proxy kuri deployment.
- LoRa 433 MHz n'uburebure bwa antenna bigomba gupimwa mu kibuga (Kigali ifite inyubako nyinshi).
- `*801#`, Irembo/RNP ledger, na SAMU/912 webhook ni demo adapters; credentials/endpoints y'agateganyo ntabwo yashyizwe muri code. Ledger ikoresha SQLite y'aho (set `INZIRA_DB_FILE` kugira ngo uyimure).
