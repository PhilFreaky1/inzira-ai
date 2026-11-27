"""Shared HTTP security helpers for both INZIRA AI server modes.

The stdlib server and the optional FastAPI adapter use these functions so that
cookies, CSRF checks and security headers can never drift apart.

Security model
--------------
* Session token: random 256-bit token in an ``HttpOnly`` cookie.
* CSRF: double-submit token. The browser copies ``inzira_csrf`` into the
  ``X-CSRF-Token`` header. For signed-in users the server ALSO checks the
  per-session CSRF token stored in the user database.
* Public Demo Mode: ``inzira_demo=1`` cookie grants read-only access to a
  separate simulation hub. Every POST is rejected, so no ledger or account
  data can be changed by anonymous visitors.
"""

from __future__ import annotations

import hmac
import os
import secrets
import threading
import time
from http.cookies import SimpleCookie

from auth import role_can, session

COOKIE_SESSION = "inzira_session"
COOKIE_CSRF = "inzira_csrf"
COOKIE_DEMO = "inzira_demo"
CSRF_HEADER = "X-CSRF-Token"

MAP_PROVIDERS = ("leaflet", "mapbox", "google")


def client_config() -> dict:
    """Non-secret browser configuration.

    Leaflet + OpenStreetMap tiles are the default real-world map and need no
    token. Mapbox / Google need a public browser token. Device secrets are
    NEVER returned here.
    """
    provider = str(os.environ.get("INZIRA_MAP_PROVIDER") or "leaflet").strip().lower()
    token = str(os.environ.get("INZIRA_MAP_TOKEN") or "").strip()
    if provider in ("mapbox", "google") and not token:
        provider = "leaflet"  # never show a broken map because a token is missing
    if provider not in MAP_PROVIDERS:
        provider = "leaflet"
    if provider == "leaflet":
        token = ""
    gps_token = bool(os.environ.get("INZIRA_GPS_TOKEN"))
    traffic_token = bool(os.environ.get("INZIRA_TRAFFIC_TOKEN"))
    live_ready = (
        os.environ.get("INZIRA_LIVE_MODE", "0") == "1"
        and os.environ.get("INZIRA_SIMULATE", "0") == "0"
        and gps_token and traffic_token and bool(provider)
    )
    return {
        "map_provider": provider,
        "map_token": token,
        "gps_endpoint": "/api/gps",
        "gps_enabled": gps_token,
        "traffic_endpoint": "/api/traffic",
        "traffic_enabled": traffic_token,
        "live_mode": live_ready,
    }


def _csp() -> str:
    """Harden by default; only open map origins when a token is configured."""
    script = ["'self'", "'unsafe-inline'"]
    style = ["'self'", "'unsafe-inline'"]
    connect = ["'self'"]
    images = ["'self'", "data:"]
    config = client_config()
    if config["map_provider"] == "mapbox":
        script += ["'unsafe-eval'", "https://api.mapbox.com"]
        style += ["https://api.mapbox.com"]
        connect += ["https://api.mapbox.com", "https://events.mapbox.com"]
        images += ["https://api.mapbox.com"]
    elif config["map_provider"] == "google":
        script += ["'unsafe-eval'", "https://maps.googleapis.com", "https://maps.gstatic.com"]
        style += ["https://maps.googleapis.com"]
        connect += ["https://maps.googleapis.com"]
        images += ["https://maps.googleapis.com", "https://maps.gstatic.com"]
    else:  # Leaflet + OpenStreetMap: real geography, no API key required.
        script += ["https://unpkg.com"]
        style += ["https://unpkg.com"]
        connect += ["https://tile.openstreetmap.org", "https://*.tile.openstreetmap.org"]
        images += ["https://tile.openstreetmap.org", "https://*.tile.openstreetmap.org", "https://unpkg.com"]
    return (
        "default-src 'self'; "
        "script-src " + " ".join(script) + "; "
        "style-src " + " ".join(style) + "; "
        "img-src " + " ".join(images) + "; "
        "connect-src " + " ".join(connect) + "; "
        "font-src 'self' data:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; "
        "frame-ancestors 'none'"
    )


def security_headers() -> dict[str, str]:
    """Baseline hardening applied to every response, including errors."""
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": _csp(),
        "Permissions-Policy": "geolocation=(self), microphone=(), camera=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cache-Control": "no-store",
    }


def device_token_ok(env_name: str, supplied) -> bool:
    """Constant-time device token check; an unset token disables the endpoint."""
    expected = os.environ.get(env_name) or ""
    return bool(expected) and hmac.compare_digest(str(supplied or ""), expected)


def gps_token_ok(supplied) -> bool:
    """Compare a GPS device token; no token means ingest disabled."""
    return device_token_ok("INZIRA_GPS_TOKEN", supplied)


def traffic_token_ok(supplied) -> bool:
    """Compare a traffic-data provider token; no token means ingest disabled."""
    return device_token_ok("INZIRA_TRAFFIC_TOKEN", supplied)


def parse_cookies(raw: str | None) -> dict[str, str]:
    jar: dict[str, str] = {}
    if not raw:
        return jar
    try:
        cookie = SimpleCookie()
        cookie.load(raw)
        for key, morsel in cookie.items():
            jar[key] = morsel.value
    except Exception:
        return jar
    return jar


def request_uses_tls(headers) -> bool:
    """Behind a reverse proxy, trust X-Forwarded-Proto for Secure cookies."""
    forwarded = ""
    if hasattr(headers, "get"):
        forwarded = str(headers.get("X-Forwarded-Proto") or headers.get("x-forwarded-proto") or "")
    return forwarded.split(",")[0].strip().lower() == "https"


def cookie(name: str, value: str, *, max_age: int | None = None,
           httponly: bool = False, secure: bool = False) -> str:
    parts = [f"{name}={value}", "Path=/", "SameSite=Lax"]
    if max_age is not None:
        parts.append(f"Max-Age={int(max_age)}")
    if httponly:
        parts.append("HttpOnly")
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def new_csrf() -> str:
    return secrets.token_urlsafe(24)


def context(cookie_header: str | None) -> dict:
    """Resolve the caller's identity from cookies (never from request bodies)."""
    jar = parse_cookies(cookie_header)
    user = session(jar.get(COOKIE_SESSION))
    return {
        "jar": jar,
        "user": user,
        "demo": bool(user is None and jar.get(COOKIE_DEMO) == "1"),
        "csrf_cookie": jar.get(COOKIE_CSRF) or "",
    }


AUTH_PAGES = ("/login", "/register", "/forgot", "/reset")

# Only these local paths may be used as a post-login ``?next=`` target.
PAGE_PERMISSIONS = {
    "/": "dashboard.read",
    "/verify": "verify.read",
    "/hospital": "hospital.read",
    "/driver": "driver.read",
    "/account": "account.read",
}
_LANDING_ORDER = ("/", "/hospital", "/driver", "/verify", "/account")


def is_auth_page(path: str) -> bool:
    """True for pages that show a sign-in / registration form."""
    return path in AUTH_PAGES


def landing_path(user: dict | None, requested: str | None = None) -> str:
    """Send a signed-in visitor to their own area instead of a login form.

    ``requested`` is validated against known local pages, so a crafted
    ``?next=https://attacker.example`` can never become an open redirect.
    A user who lacks permission for the requested page falls back to their own
    role's landing page, which also prevents login -> redirect -> login loops.
    """
    if not user:
        return "/login"
    target = (requested or "").strip()
    if target in PAGE_PERMISSIONS and role_can(user, PAGE_PERMISSIONS[target]):
        return target
    for path in _LANDING_ORDER:
        if role_can(user, PAGE_PERMISSIONS[path]):
            return path
    return "/account"


def can_read(cookie_header: str | None, permission: str) -> tuple[dict | None, bool, int | None, str]:
    """Authorize a GET. Returns (user, demo, error_status, error_message)."""
    ctx = context(cookie_header)
    if ctx["user"] and role_can(ctx["user"], permission):
        return ctx["user"], False, None, ""
    if ctx["demo"]:
        return None, True, None, ""
    return None, False, 401, "Sign in to use INZIRA AI, or open the public demo link."


def can_write(cookie_header: str | None, csrf_header: str | None,
              permission: str) -> tuple[dict | None, int | None, str]:
    """Authorize a POST: demo is read-only, session + CSRF + role required."""
    ctx = context(cookie_header)
    if ctx["demo"]:
        return None, 403, "Public Demo Mode is read-only — simulation only."
    user = ctx["user"]
    if not user:
        return None, 401, "Sign in to perform this action."
    supplied = str(csrf_header or "")
    if not supplied or supplied != user.get("csrf"):
        return None, 403, "Invalid or missing CSRF token."
    if not role_can(user, permission):
        return None, 403, "Your account role does not allow this action."
    return user, None, ""


def can_auth_public(cookie_header: str | None, csrf_header: str | None) -> tuple[bool, int | None, str]:
    """CSRF check for register/login/forgot/reset, which need no session."""
    ctx = context(cookie_header)
    supplied = str(csrf_header or "")
    expected = ctx["user"]["csrf"] if ctx["user"] else ctx["csrf_cookie"]
    if not expected or not supplied or supplied != expected:
        return False, 403, "Invalid or missing CSRF token. Reload the page and try again."
    return True, None, ""


_LIMITS: dict[tuple[str, str], list[float]] = {}
_LIMIT_LOCK = threading.Lock()


def rate_limit(key: str, *, max_attempts: int = 10,
               window_s: int = 300) -> tuple[bool, str]:
    """Small per-IP throttle for anonymous account endpoints."""
    now = time.time()
    with _LIMIT_LOCK:
        hits = [t for t in _LIMITS.get(key, []) if now - t < window_s]
        if len(hits) >= max_attempts:
            return False, "Too many attempts. Try again in a few minutes."
        _LIMITS[key] = hits + [now]
        return True, ""
