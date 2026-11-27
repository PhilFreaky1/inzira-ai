"""Deployment smoke test — stdlib only.

Usage:
    py -3 scripts/smoke_test.py http://127.0.0.1:8000
    py -3 scripts/smoke_test.py https://your-app.onrender.com

Checks the live health endpoint, read-only public demo, account pages and static
assets. It never writes to the ledger and never touches hardware.
"""
from __future__ import annotations

import http.cookiejar
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
failures: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FAIL"
    print(f"[{mark}] {label}{(' — ' + detail) if detail else ''}")
    if not condition:
        failures.append(label)


def fetch(path: str) -> tuple[int, str]:
    try:
        with opener.open(BASE + path, timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:
        check("reachable", False, str(exc))
        return 0, ""


def post(path: str, body: bytes, csrf: str = "x") -> int:
    request = urllib.request.Request(
        BASE + path, data=body,
        headers={"Content-Type": "application/json", "X-CSRF-Token": csrf},
    )
    code, _ = fetch_request(request)
    return code


def fetch_request(request: urllib.request.Request) -> tuple[int, str]:
    try:
        with opener.open(request, timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:
        check("reachable", False, str(exc))
        return 0, ""


code, body = fetch("/api/health")
try:
    health = json.loads(body) if body else {}
except json.JSONDecodeError:
    health = {}
check("GET /api/health", code == 200 and bool(health.get("ok")), str(health))

code, body = fetch("/api/config")
try:
    config = json.loads(body) if body else {}
except json.JSONDecodeError:
    config = {}
check("GET /api/config", code == 200 and "map_provider" in config
      and config.get("gps_endpoint") == "/api/gps"
      and config.get("traffic_endpoint") == "/api/traffic"
      and config.get("map_provider") in ("leaflet", "mapbox", "google"), str(config))

fetch("/demo")
code, home = fetch("/")
check("dashboard copy + admin-gated controls",
      code == 200 and "wigeze PCU" not in home
      and "ugerageze PCU" in home and "admin-only" in home
      and "Emergency" in home and "Emeraency" not in home)

code, body = fetch("/api/status")
try:
    demo_status = json.loads(body) if body else {}
except json.JSONDecodeError:
    demo_status = {}
check("GET /api/status in demo", code == 200 and bool(demo_status.get("demo_mode")))
check("demo POST /api/trigger rejected", post(
    "/api/trigger", b'{"action":"green_wave"}'
) == 403)

for path, needle in (
    ("/login", "Sign in"),
    ("/register", "Create account"),
    ("/driver", "Abamotari"),
    ("/hospital", "P1 TRAUMA"),
    ("/verify", "Irembo / RNP"),
    ("/common.js", "inziraAuth"),
    ("/auth.js", "registerForm"),
    ("/app.js", "rwanda.geo.json"),
    ("/styles.css", "topbar-right"),
    ("/vendor/leaflet.js", "Leaflet 1.9.4"),
    ("/vendor/leaflet.css", "leaflet-container"),
    ("/vendor/rwanda.geo.json", '"name":"Rwanda"'),
    ("/manifest.webmanifest", "start_url"),
):
    code, body = fetch(path)
    ok = code == 200 and needle in body
    if path.endswith(".html"):
        ok = ok and "emeraency" not in body.lower() and "Emergency" in body
    check("GET " + path, ok)

print("\nRESULT:", "ALL OK" if not failures else "FAILED: " + ", ".join(failures))
sys.exit(1 if failures else 0)
