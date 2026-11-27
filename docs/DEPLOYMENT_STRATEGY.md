# INZIRA AI — phased deployment strategy

Do not open a national platform to everybody on day one. Use two gates.

## Phase 1 — Pilot Test (Kayonza → Rwamagana → Kigali)

**Goal:** prove GPS, LoRa and Kinyarwanda voice alerts on the real corridor
with a small closed group.

### Scope
- 3–5 verified ambulance drivers with the `/driver` PWA on phones (mobile data).
- One LoRa gateway at a junction near Kayonza/Rwamagana and one near Kigali.
- One ER focal user at CHUK and one at King Faisal Hospital on `/hospital`.
- One RNP Traffic Officer on the command dashboard for incident oversight.
- Public demo link disabled for pilot devices (`INZIRA_PUBLIC_DEMO=0`) or kept
  only on the presentation laptop.

### Setup
1. Deploy the app on a server with HTTPS (Render, or the on-site Raspberry Pi
   for LoRa). Set `INZIRA_SIMULATE=0` only when real GPS devices are present;
   during dry runs keep `INZIRA_SIMULATE=1`.
2. Keep `INZIRA_GPS_TOKEN` **unset** until real devices are issued (current
   decision: no GPS hardware yet). When the pilot devices arrive, set it and
   send real positions to `/api/gps` every second. Keep `INZIRA_NO_UDP=0`
   **only** on the local machine that can reach UDP 5005.
3. The real map runs by default (local Leaflet + CARTO Dark Matter, no token),
   showing all of Rwanda with the Kayonza–Rwamagana–Kigali corridor inside it. For
   Mapbox, set `INZIRA_MAP_PROVIDER=mapbox` + `INZIRA_MAP_TOKEN=pk....`
   (domain-restricted public token). No schematic grid is used.
4. Create and verify accounts (see `docs/ADMIN_OPERATIONS.md`). Never share
   one account between drivers.
5. Run the smoke test: `py -3 scripts/smoke_test.py https://<pilot-url>`.

### Pilot exit criteria (measure, do not assume)
- GPS position age < 5 s at the command screen for ≥ 95 % of test drives.
- Green wave triggers only for authorised emergency units; no false triggers
  from ordinary vehicles in 2 weeks.
- Kinyarwanda voice alert plays on ≥ 4/5 test phones over mobile data.
- ER pre-notification arrives before the ambulance at the gate in ≥ 90 % runs.
- No plate/patient data leaves the server except the authorised RNP CSV.
- Incident log reviewed with RNP and hospital focal staff.

## Phase 2 — Public & institutional launch

**Goal:** institutional access first, public portal second, on your own domain.

1. Move to a stable hostname such as `inzira.rw` with DNS + TLS. On Render use
   a custom domain; keep the `onrender.com` URL as a fallback.
2. Persistent storage is mandatory for real accounts:
   - **Render Free is not enough** — SQLite disappears on restart/idle. Use a
     paid web service + persistent disk, or Render Postgres, or host the app
     yourself with a managed database.
   - Back up `inzira_ai_users.db` and `inzira_ai_national.db` daily; encrypt
     backups and store them outside the web root.
3. Grant roles in this order: Admin → RNP Traffic Officer → CHUK/KFH Hospital
   → Ambulance Driver. Each role sees only its own screen (see role matrix).
4. Open the public portal only after the pilot: citizens use `/verify` to check
   a plate/appeal and `/demo` for the read-only live view. Anonymous POSTs
   stay forbidden. Do not expose raw ambulance GPS to the public in phase 1.
5. Obtain written RURA / RNP / MININFRA approval before any signal controller
   or SAMU 912 webhook is connected. Until then all integrations are safe
   no-ops and the **SIMULATION ONLY** banner stays. It becomes a LIVE bar only
   when `INZIRA_LIVE_MODE=1`, `INZIRA_SIMULATE=0`, GPS and traffic tokens are
   both configured, and authorisation exists.

### Launch-day checklist
- [ ] Domain HTTPS + `Secure` cookies verified from a phone on mobile data.
- [ ] Admin account rotated; pilot accounts reviewed; unused accounts removed.
- [ ] `INZIRA_ADMIN_EMAIL` / `INZIRA_ADMIN_PASSWORD` removed or changed after
      bootstrap, so the demo admin cannot sign in.
- [ ] Monitoring: health endpoint, error logs, disk/database backups, SSE
      reconnects.
- [ ] Rollback: previous image/commit tagged; know how to restore the DB.
- [ ] Press/judges get the QR link from `docs/PRESENTATION_CHECKLIST.md` with
      the simulation disclaimer.

## Build / start commands used on Render

```text
Build:  pip install -r requirements.txt
Start:  uvicorn main:app --host 0.0.0.0 --port $PORT
```

GitHub repository: `inzira-ai`. Local folder stays `ingabo-traffic-ai`; the
repo name does not change the code or the brand.
