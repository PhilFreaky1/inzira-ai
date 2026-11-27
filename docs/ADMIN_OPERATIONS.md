# INZIRA AI — Admin operations guide

This is the operator handbook for the person who owns the system after it goes
online. It covers the five duties in the brief: user verification, device
management, live monitoring, reports and data privacy.

> **Safety boundary:** INZIRA AI remains a simulation until RURA / RNP /
> MININFRA authorisation and tested hardware exist. Nothing here connects to
> real traffic lights or emergency services automatically.

## Roles (least privilege)

Stored role strings never change — only the labels shown to humans change.

| Stored role | Shown in UI | May open | May write |
|---|---|---|---|
| `Admin` | Admin | everything, `/account` user list | roles, all triggers, exports, devices |
| `Traffic Officer` | Traffic Police (RNP) | `/`, `/verify`, `/account` | events, USSD, appeals, all triggers, RNP CSV |
| `Hospital` | Hospital (ER) | `/hospital`, `/account` | ER sync, triage, triage green-wave request |
| `Driver` | Ambulance Driver | `/driver`, `/account` | own profile/password only |
| `Public User` | Public User | `/verify`, `/account` | appeals, own profile/password |

Anonymous visitors get no protected page. `/demo` gives a read-only simulation
to anyone with the link; every POST returns `403`.

## 1. User verification

1. New accounts register at `/register` with the default role `Public User`.
2. Sign in as Admin and open `/account`. The **Admin — assign roles** panel
   lists every account; change the role only after checking identity
   (phone number, institution email, and a call or in-person confirmation).
3. Assign:
   - `Traffic Officer` to verified RNP officers.
   - `Hospital` to named CHUK / King Faisal ER focal staff.
   - `Driver` to verified ambulance drivers.
   - keep `Public User` for citizens.
4. Changing a role invalidates that user's sessions immediately, so the new
   permissions take effect at the next sign-in.

CLI equivalent on the server (useful for the first Admin):

```powershell
py -3 server/auth.py create-admin "Name" admin@example.com 0788000000 "Password123!"
py -3 server/auth.py list
py -3 server/auth.py set-role 4 "Traffic Officer"
```

 Recommended verification rule: **one named account per person, no shared
 logins**. Never give a generic "CHUK" or "RNP" account to several people —
 the audit log must be attributable.

## 2. Device & sensor management

There are two ingestion paths. Both feed the same live `Hub` and the same
Server-Sent Events stream (`/api/stream`).

### A. Real GPS / cellular devices — authenticated HTTP

Set a server secret, never exposed to browsers:

```powershell
$env:INZIRA_GPS_TOKEN = "change-this-long-random-device-token"
```

Each device posts its position every 1–5 seconds:

```powershell
$body = @{
  token = $env:INZIRA_GPS_TOKEN
  id = "AMB_01"
  lat = -1.9380
  lon = 30.0660
  speed = 68
  heading = 25
  emergency = $true
  priority = 3
  severity = "critical"
} | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "https://<your-domain>/api/gps" -Method Post `
  -Body $body -ContentType "application/json"
```

Validation: token constant-time check, latitude −90…90, longitude −180…180,
120 requests/minute/IP. Bad tokens return `401`; bad coordinates return `400`.
Leave `INZIRA_GPS_TOKEN` unset to disable the endpoint completely.

### B. LoRa gateway — local radio, no internet

The ESP32/SX1278 gateway sends the same JSON by UDP to port **5005**:

```powershell
py -3 -c "import socket,json; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.sendto(json.dumps({'id':'AMB_01','lat':-1.938,'lon':30.066,'speed':68,'emergency':True}).encode(),('127.0.0.1',5005))"
```

On Render set `INZIRA_NO_UDP=1` (cloud has no private radio port). Keep UDP
enabled only on the on-site Raspberry Pi / local server next to the gateway.

### Real map (no token needed by default)

`/api/config` tells the browser which map to load. The default is
**locally vendored Leaflet + CARTO Dark Matter**: the real map of Rwanda with a
Natural Earth boundary and the Kayonza → Rwamagana → Kacyiru → Kigali CBD
corridor inside it, with attribution, no API key. The **Rwanda view / Corridor
view** button switches between the whole country and the operational route. To
use Mapbox instead:

```powershell
$env:INZIRA_MAP_PROVIDER = "mapbox"      # or "google"
$env:INZIRA_MAP_TOKEN = "pk.your-public-browser-token"
```

The token must be a **browser/public key restricted by HTTP referrer**. Never
put a server-side secret here. If a paid provider is selected without a token,
the app falls back to Leaflet, not to the offline schematic. CSP opens only the
matching map origins.

### Real traffic-data feed

Camera / sensor counts post to `/api/traffic` with `INZIRA_TRAFFIC_TOKEN`:

```powershell
$body = @{ token=$env:INZIRA_TRAFFIC_TOKEN; junction='J01'; density=27.5 } | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "https://<your-domain>/api/traffic" -Method Post -Body $body -ContentType "application/json"
```

`density` is PCU and is validated to 0–200; 120 requests/minute/IP. Leave the
token unset to disable the endpoint.

### When the yellow "SIMULATION ONLY" bar disappears

It is a safety gate, not a cosmetic label. It is removed from signed-in screens
only when **all** of these are true:

```
INZIRA_LIVE_MODE=1
INZIRA_SIMULATE=0
INZIRA_GPS_TOKEN=<set>
INZIRA_TRAFFIC_TOKEN=<set>
```

The public `/demo` bar always stays. Do not enable live mode before RURA / RNP /
MININFRA authorisation and tested feeds; otherwise the app would claim real data
it does not have.

## 3. Live monitoring

- `/` — main command board: PCU, signal states, ANPR, CO₂/fuel/time saved,
  multi-ambulance triage, corridor switch, Kinyarwanda voice alerts.
- `/hospital` — ER board: P1 countdown, ETA, siren dB/Hz, LoRa RSSI, Gate B.
- `/driver` — phone PWA: 500 m red-flash + `rw-RW` speech warning.
- `/api/stream` — SSE event feed to every authorised open screen.

When a real GPS unit reports `emergency: true`, the highest-priority unit owns
the corridor automatically; the same rules as the simulator apply (400 m /
heading gate, release after loss of signal). If the radio fails, the audio
siren backup remains available. Log any intervention in the shift register.

## 4. Analytics & reports

- `GET /api/export_rnp` — CSV evidence ledger (`Irembo_Ref`, plate, corridor,
  junction, time, snapshot id, appeal state) for RNP review.
- Dashboard cards — `Saved time`, `CO₂ saved`, `Fuel saved`, `Green waves`,
  `Ibyabaye`, `Stolen-plate hits`.
- `/verify` — plate or `IRM-...` lookup plus appeal submission.

Export only through HTTPS, to an authorised RNP inbox, with a covering note
that the records are simulation data until real camera/RNP feeds are wired.

## 5. Data privacy (Rwanda)

- Transport: HTTPS only (Render terminates TLS; behind your own proxy trust
  `X-Forwarded-Proto` so cookies get `Secure`).
- Passwords: PBKDF2-HMAC-SHA256, random salt, 210 000 iterations.
- Sessions: random `HttpOnly + SameSite=Lax` cookie, 12 h TTL; CSRF
  double-submit on every write.
- Accounts are stored in `inzira_ai_users.db`, separate from evidence in
  `inzira_ai_national.db`. Never commit either file to GitHub.
- Collect only what is needed: plate, junction, timestamp, evidence id. Do not
  enter patient names or medical records into INZIRA AI.
- Role-limited views, audit log, and immediate session invalidation on role
  or password change. Retain evidence only as long as the RNP agreement
  allows; delete or anonymise on request.
- Real deployment needs a written data-sharing agreement with RNP, CHUK/KFH
  and MININFRA/privacy authority before live plate or patient data is used.

## Go-live checklist

- [ ] Admin password changed from the demo value; MFA/SSO planned.
- [ ] Every officer, driver and ER user verified and assigned one role.
- [ ] GPS token rotated and stored only in the server environment.
- [ ] `/api/config` shows the intended map provider (or intentional fallback).
- [ ] HTTPS, `Secure` cookies, security headers, and database backups checked.
- [ ] `py -3 scripts/smoke_test.py https://<your-domain>` → `ALL OK`.
- [ ] Simulation disclaimer still shown on `/demo` and in presentations.
