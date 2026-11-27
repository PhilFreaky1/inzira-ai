# INZIRA AI — Public Demo, Accounts and Deployment Security

**Status:** prototype / public demonstration. This document explains how to put the
existing dashboard on the internet **without** connecting it to real traffic lights
or to emergency services. No new dashboard was created — the same `/`, `/hospital`,
`/driver` and `/verify` views are protected by an authentication layer.

---

## 1. Two access paths (hybrid model)

| Path | Who | What they see | What they can change |
|---|---|---|---|
| `/demo` (or `/?demo=1`) | Anyone with the link | Live **simulated** traffic, ambulance, ER countdown, driver alert, sample verification record | **Nothing.** Every POST returns `403`. No ledger writes, no hardware, no external webhooks. |
| `/login` → dashboard | Registered account + role | Same views, driven by the real Hub | Only what the role allows, with CSRF token on every POST |

Anonymous visitors land on `/login` if they open `/`, `/hospital`, `/driver` or `/verify`
directly. The demo cookie is set only by `/demo` or `?demo=1` and is removed when a
user signs in.

**Explicit demo banner:** `PUBLIC DEMO — SIMULATION ONLY · Read-only · no real traffic
lights · no emergency services linked`. Dashboard control buttons are disabled in
demo mode by `web/common.js`. The banner is a safety gate: signed-in screens switch
to `LIVE · real GPS + traffic data` only when `INZIRA_LIVE_MODE=1`,
`INZIRA_SIMULATE=0`, `INZIRA_GPS_TOKEN` and `INZIRA_TRAFFIC_TOKEN` are all set.
The public demo can never claim live operation.

### Why this split matters

- A public link is useful for RURA/MININFRA, police and hospital stakeholders who
  only need to *see* the concept.
- A multi-user platform needs accounts because the user asked for Admin, Traffic
  Officer, Hospital, Driver and Public User workflows — not just a read-only screen.
- The demo uses a **separate `Hub(persist=False)`**. Its simulated ANPR events get
  `IRM-DEMO` references and never touch the real Irembo/RNP evidence ledger.

---

## 2. Account model

### Roles

| Role | Read | Write |
|---|---|---|
| **Admin** | Everything | Everything, including `POST /api/auth/role` to promote other accounts |
| **Traffic Officer** | Dashboard, ER, driver, verify, corridors, stream | `event`, `ussd`, `appeal`, green wave, triage, corridor switch, rain, ER sync, RNP CSV |
| **Hospital** | Dashboard, ER, driver, verify, telemetry | ER sync, green wave, triage, local event ingest |
| **Driver** | Driver view, verify, status, corridors | Appeal + verification lookup only |
| **Public User** (default at registration) | Dashboard, ER, driver, verify | Verification lookup only |
| **Demo visitor** | Simulated views only | No POST at all |

Changing a role deletes that user's sessions, so old cookies cannot keep stale
permissions.

### Fields and validation

- Full name 2–80 characters.
- Email validated by regex, normalised to lowercase, unique.
- Rwanda phone normalised to `+2507xxxxxxxx`; `0788000000` and `+250788000000`
  both become the same stored value; unique.
- Password 12–128 characters; simple values rejected.
- Confirm password must match.

### Cryptography and sessions

- `hashlib.pbkdf2_hmac("sha256", ..., 210_000 rounds)` with a fresh 16-byte salt
  per account. Plaintext passwords are never stored or logged.
- Session token: `secrets.token_urlsafe(32)` in cookie `inzira_session`,
  `HttpOnly`, `SameSite=Lax`, 12 hours, `Secure` when HTTPS is detected.
- CSRF: double-submit token in `inzira_csrf` copied to the `X-CSRF-Token` header.
  For signed-in requests the server also compares with the per-session CSRF token
  in the users database.
- Login rate limit: 5 failed attempts per IP/email in 5 minutes. Anonymous
  register/forgot/reset endpoints have a 6–8 per IP throttle.
- Security headers on every response: `nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, CSP, `Permissions-Policy`,
  `Cross-Origin-Opener-Policy`, `Cache-Control: no-store`.
- Wildcard CORS (`*`) was removed; everything is same-origin.

### Audit and password reset

`server/auth.py` writes an `audit` table: register, login, failed login, logout,
profile/password changes, role assignment, reset requests and completion.
Password reset tokens expire in 30 minutes and are single use. **Delivery is not
wired** — in the prototype `/forgot` shows the demo token on screen. Before
public launch, connect `create_reset()` to an SMTP/API sender and do not expose
`demo_token` in the response.

---

## 3. Local run

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"

py -3 -m unittest discover -s tests -v
py -3 server/auth.py create-admin "Admin" admin@inzira.local 0788000000 "ChangeThisPassword123!"
py -3 server/auth.py list
py -3 main.py --simulate
```

Open:

- `http://127.0.0.1:8000/login` — sign in, then `/`, `/hospital`, `/driver`, `/verify`, `/account`.
- `http://127.0.0.1:8000/demo` — public read-only simulation.
- `http://127.0.0.1:8000/register` — new accounts become Public User.
- `http://127.0.0.1:8000/api/health` — public health check.

Promote a user after registration:

```powershell
py -3 server/auth.py list
py -3 server/auth.py set-role 2 "Traffic Officer"
```

---

## 4. Putting it on the internet

The stdlib server binds to `127.0.0.1` by default. Put it behind a TLS reverse
proxy; do **not** expose port 8000 directly.

```powershell
# Windows: listen on all interfaces, keep UDP gateway local
$env:INZIRA_HOST = "0.0.0.0"
$env:INZIRA_PORT = "8000"
$env:INZIRA_ADMIN_EMAIL = "admin@your-domain"
$env:INZIRA_ADMIN_PASSWORD = "<strong unique password>"
$env:INZIRA_PUBLIC_DEMO = "1"
py -3 main.py --simulate --no-udp
```

### Caddy example (recommended: automatic HTTPS)

```caddyfile
inzira.example.rw {
    reverse_proxy 127.0.0.1:8000 {
        header_up X-Forwarded-Proto https
    }
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
}
```

### Nginx example

```nginx
server {
    listen 443 ssl http2;
    server_name inzira.example.rw;
    ssl_certificate     /etc/letsencrypt/live/inzira.example.rw/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/inzira.example.rw/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Real-IP $remote_addr;
    }
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
```

`ah.request_uses_tls()` reads `X-Forwarded-Proto: https` so cookies get the
`Secure` flag. Without that header on a TLS proxy, browsers will reject the login
cookie on HTTPS.

### Firewall rules

- Allow inbound **443** at the proxy only.
- Do **not** open port 8000 or UDP 5005 to the internet. `--no-udp` disables the
  LoRa gateway listener for a public demo server.
- If a real LoRa gateway is added later, whitelist its source IP and keep the
  packet format validated by `Hub.apply()`.

---

## 5. Protecting the databases

| File | Contents | Protection |
|---|---|---|
| `inzira_ai_users.db` | Accounts, salts/hashes, sessions, resets, audit | Never in `WEB_DIR`; HTTP routes return 404; restrict OS file permissions to the service account; encrypted backups |
| `inzira_ai_national.db` | ANPR evidence, `IRM-####` refs, appeals | Same; export only via `GET /api/export_rnp` with `export.rnp` permission |

Set both paths outside the web folder with `INZIRA_USERS_DB` and `INZIRA_DB_FILE`.
The server's static-file routes are restricted to `WEB_DIR` with a realpath
containment check, so `/../main.py`, `/inzira_ai_users.db` and `/main.py` all
return 404 (covered by tests).

Rotate the admin password after first login, keep `.db` files out of any sync
folder, and back them up encrypted.

---

## 6. Go-live checklist

- [ ] `py -3 -m unittest discover -s tests -v` passes (currently **36 tests**).
- [ ] Admin created with a unique 12+ character password; default password removed.
- [ ] `/demo` shows the yellow banner and every control button is disabled.
- [ ] POST `/api/trigger` as a demo visitor returns `403`.
- [ ] Anonymous `GET /api/status` returns `401`.
- [ ] Login sets `HttpOnly`, `SameSite=Lax`, `Secure` cookies.
- [ ] A POST without `X-CSRF-Token` returns `403`.
- [ ] Public User cannot fire green wave; Admin can; role changes invalidate sessions.
- [ ] `/api/export_rnp` and `/api/auth/users` reject non-admin accounts.
- [ ] HTTPS forced, HSTS set, port 8000/UDP 5005 not exposed.
- [ ] Demo link and pitch text state: **simulation only, no real traffic lights,
      no emergency service integration**.
- [ ] `INZIRA_PUBLIC_DEMO=0` if the public link should be disabled on a production
      operations server (`--no-public-demo` does the same).

---

## 7. Known limits before calling it production

- No email/SMS verification for new accounts; no MFA. Add both before real operations.
- Password reset delivery is a demo adapter; no SMTP/API credentials are bundled.
- CO₂ figures remain transparent estimates, not certified carbon accounting.
- `*801#`, MTN voice/SMS, Irembo/RNP and SAMU/912 are safe no-ops without
  credentials; no live operator integration exists.
- ANPR needs a trained ambulance class and Tesseract; no real Rwandan plate dataset
  is included.
- The CSP currently allows `'unsafe-inline'` for scripts because the original
  companion screens use inline blocks. Moving those blocks into external files
  with nonces would allow a stricter `script-src 'self'` policy. When a map
  token is configured, only that provider's origins (plus `'unsafe-eval'`,
  required by the map SDK) are added; otherwise CSP stays locked to `'self'`.
- `POST /api/gps` and `POST /api/traffic` are device endpoints, not browser
  endpoints: they require `INZIRA_GPS_TOKEN` / `INZIRA_TRAFFIC_TOKEN`, validate
  coordinates/PCU and are rate-limited. Keep those tokens server-side only;
  the browser config at `/api/config` never contains them.
- The default map is locally vendored Leaflet + CARTO Dark Matter tiles (real
  geography of Rwanda, no key; OSM data, CARTO and Natural Earth are attributed).
  Mapbox / Google origins are added to CSP only when selected; Leaflet adds
  `basemaps.cartocdn.com` only.
- `requirements.txt` intentionally contains only `fastapi`, `uvicorn` and
  `pydantic` for Render. Camera/YOLO packages stay in `requirements-vision.txt`.
- On **Render Free**, the filesystem is ephemeral: local SQLite databases are
  lost on redeploy/restart/idle spin-down. That is acceptable for a read-only
  demo, but real accounts need a paid persistent disk or Render Postgres.
- Certificate/authorisation from RURA, Polisi and MININFRA is required before any
  connection to real signals or emergency services.
