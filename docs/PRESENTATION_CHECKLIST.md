# INZIRA AI — Presentation checklist (live link)

Use this after the Render/Railway URL is live. Replace `<LIVE-URL>` with the
real `https://...onrender.com` link.

## 1. QR code demo (30 seconds)

1. Generate a QR code pointing to `https://<LIVE-URL>/driver`.
   Any free QR generator works; print it or show it on the projector.
2. Judges/sponsors scan it with their phones → the **Driver PWA** opens.
3. On the laptop open `https://<LIVE-URL>/login`, sign in as Admin, then press
   **Green Wave** on the command dashboard.
4. On their phones the red flash + Kinyarwanda warning appears instantly via
   Server-Sent Events (`/api/stream`). Open a second phone on `/verify` and
   show the Irembo/RNP record changing in real time.

Safety line to say out loud: **"This is a simulation only — no real traffic
lights and no emergency service is connected."**

## 2. The 30-second problem → solution pitch

**Problem:** Ambulances are stuck in Kayonza → Kigali traffic; normal signals
cannot react when the internet is down.

**Solution:** INZIRA AI counts motorbikes and buses as PCU, sends a LoRa radio
green-wave request that needs **no internet**, accepts `*801#` USSD from any
phone, and shares live reports with RNP police and CHUK / King Faisal Hospital.

## 3. Live URLs to have ready

| Screen | URL | What it proves |
|---|---|---|
| Command dashboard | `https://<LIVE-URL>/` | PCU, ANPR, green wave, CO₂ saved, multi-ambulance triage |
| Public demo (no login) | `https://<LIVE-URL>/demo` | Anyone can view; read-only banner; no real hardware |
| Driver PWA | `https://<LIVE-URL>/driver` | 500 m red flash + Kinyarwanda voice warning |
| ER triage | `https://<LIVE-URL>/hospital` | P1 countdown, ETA, siren dB/Hz, LoRa RSSI |
| Verification | `https://<LIVE-URL>/verify` | plate/ref lookup + appeal, safe no-op without RNP credentials |
| Health | `https://<LIVE-URL>/api/health` | platform is live |

## 4. Before you present

- [ ] `/api/health` returns `{"ok": true, ...}`.
- [ ] `/demo` shows the yellow **SIMULATION ONLY** banner and buttons are disabled.
- [ ] Top-right `LoRa: -74 dBm · 🔊 44 dB` is on one straight line.
- [ ] Admin can sign in; a Public User cannot fire a green wave (`403`).
- [ ] The QR code was tested on at least one phone over mobile data.
- [ ] Remember: Free Render sleeps after 15 idle minutes — open the link once
      before the judges arrive so it has woken up.
