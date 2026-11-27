# INZIRA AI — GitHub → Render → verified URL

Iyi nyandiko niyo ikurikirwa kugira ngo app ibe kuri URL nyayo. Nta muntu
ushobora kuyikorera nta login ya GitHub/Render (cyangwa token z'umuntu):
 GitHub irerekana `Sign in`, Render irerekana `dashboard.render.com/login-next`.
 Ntibyemewe kuvuga ko app iri live kugeza intambwe ya 6 ishize neza.

## 1. Local: repo yiteguye

Muri `ingabo-traffic-ai`:

```powershell
git status --short                     # igomba kuba ubusa
py -3 -m unittest discover -s tests
py -3 scripts/smoke_test.py http://127.0.0.1:8000
```

`requirements.txt` igomba kuba gusa:

```
fastapi
uvicorn
pydantic
```

Database files (`.db`) ntizishyirwa kuri GitHub — `.gitignore` yabyo irahari.

## 2. GitHub

1. Hanga repository **inzira-ai** (public byoroshye; private ni OK Render App
   nimaze kuyihabwa access).
2. Ntukayihangane na README automatic; upload/code yose iri muri folder
   `ingabo-traffic-ai`, atari folder ya nyina.
3. Muri folder:

   ```powershell
   git remote set-url origin https://github.com/<YOUR_GITHUB_USER>/inzira-ai.git
   git push -u origin main
   ```

   Iyo uri muri browser ya OpenCode ushobora kandi gukoresha Deploy to Render
   button muri README: `https://render.com/deploy?repo=https://github.com/<YOUR_GITHUB_USER>/inzira-ai`.

## 3. Render — demo/pilot y'ubuntu (`render.yaml`)

Render → **New + → Blueprint** → Connect repo `inzira-ai` → branch `main` →
Blueprint Path `render.yaml` → **Deploy Blueprint**.

Blueprint yamaze gushyiramo:

| Setting | Value |
|---|---|
| Runtime / plan | Python / Free, region `frankfurt` |
| Build | `pip install -r requirements.txt` |
| Start | `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Health check | `/api/health` |
| Demo | `INZIRA_PUBLIC_DEMO=1`, `INZIRA_SIMULATE=1` |
| Network | `INZIRA_NO_UDP=1` (Render nta multicast UDP) |
| Map | `INZIRA_MAP_PROVIDER=leaflet` (local Leaflet + CARTO, nta token) |
| Admin | `admin@inzira.local` + password yakozwe na Render |

**Admin password:** Render Dashboard → service → **Environment** →
`INZIRA_ADMIN_PASSWORD`. Uyikoreshe rimwe kuri `/login`, hanyuma uyihindure
muri Dashboard. `server/auth.py` ubu **ntiyongera kuyisubiriza** kuri buri
restart — konti za admin n'iz'abandi ntizisibangana.

⚠️ Free Render ifite filesystem ephemeral: `inzira_ai_users.db` na
`inzira_ai_national.db` biribagirwa kuri deploy/restart cyangwa idle.
Ni byiza kuri presentation, si byiza konti z'ukuri.

## 4. Render — operator deployment hamwe na konti zihamye (`render.prod.yaml`)

Kugira ngo konti zibike:

1. New + → Blueprint → repo `inzira-ai` → branch `main` → Blueprint Path
   `render.prod.yaml` → Deploy Blueprint.
   (Cyangwa button:
   `https://render.com/deploy?repo=https://github.com/<YOUR_GITHUB_USER>/inzira-ai&path=render.prod.yaml`)
2. Hitamo **paid `starter` plan**: disque `inzira-data` yashyizwe kuri
   `/var/data/inzira` (1 GB). Both DBs ziri muri iyo disque:
   `INZIRA_USERS_DB=/var/data/inzira/inzira_ai_users.db`,
   `INZIRA_DB_FILE=/var/data/inzira/inzira_ai_national.db`.
3. `INZIRA_GPS_TOKEN` na `INZIRA_TRAFFIC_TOKEN` byatangajwe na Blueprint
   (`sync: false`) — bishyirwe gusa igihe ibikoresho/feeds byemewe.
   Nta token = endpoint ufite 401; nta ngaruka mbi.
4. **Ntushyire `INZIRA_LIVE_MODE=1`** kugeza intambwe ya 5. Ntushyire
   `INZIRA_SIMULATE=0` kuri demo; kuri prod ushobora kuyisiga ubusa.

Safety gate: umurongo w'umuhondo ukurwaho gusa kuri signed-in screens iyo
`INZIRA_LIVE_MODE=1`, `INZIRA_SIMULATE=0`, `INZIRA_GPS_TOKEN` na
`INZIRA_TRAFFIC_TOKEN` byose bihari. `/demo` igumana umurongo w'umuhondo
burigitse.

## 5. Ibyemezo mbere yo kuvuga "live"

- [ ] RURA / RNP / MININFRA bemeje radio 433 MHz, amakuru n'uburenganzira.
- [ ] GPS ya ambulance yohereza `POST /api/gps` na token yihariye.
- [ ] Camera/PCU feed yohereza `POST /api/traffic` na token yihariye.
- [ ] MTN SMS/USSD, Irembo/RNP na SAMU/912 byaruye credentials nyazo
      (kugeza ubu ni safe no-op adapters).
- [ ] Backup ya disque ya SQLite yashyizweho (Render disk snapshots + export).

## 6. Smoke test kuri URL nyayo

```powershell
py -3 scripts/smoke_test.py https://<service>.onrender.com
```

Byitezwe:

```
GET /api/health        -> {"ok": true, ...}
GET /api/config        -> map_provider=leaflet, live_mode=false (cyangwa true nyuma y'inyemezo)
GET /demo              -> banner "SIMULATION ONLY", buttons zose disabled
GET /login             -> "Sign in"
GET /register          -> "Create account"
GET /driver            -> "Abamotari"
GET /hospital          -> "P1 TRAUMA"
GET /verify            -> "Irembo / RNP"
RESULT: ALL OK
```

Muri browser kandi:

- `.leaflet-container` igaragara, `#map` ifite uburebure bwa `440px`, urugomero
  rw'u Rwanda n'umuhanda biragaragara, buto `🇷🇼 Rwanda view` / `🚑 Corridor view`
  ihindura uburyo bwo kureba, console errors `0`.
- `Selected: AMB_02`, nta `AMB_02` yigenga, nta `Emeraency`, nta `RAD 265 K`.
- Topbar telemetry `11px`, `white-space: nowrap`, nta gongana.
- `register → login → /api/auth/me` ikora; role y'iyandikisha ni `Public User`.
- Admin yonyine ibona "Gerageza sisitemu"; demo ntayo ibona.

Kubona `RESULT: ALL OK` kuri URL nyayo ni yo ngingo ya nyuma. Ntibihari
kugeza ico gikorwa kibaye — ntuzavuge ko app iri live kuri Vercel/Netlify
(cyane ubwo backend ari Python + SSE + SQLite).
