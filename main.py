"""INZIRA AI entry point (two compatible run modes).

1. Dependency-free (default, what is running on 127.0.0.1:8000):
       py -3 main.py --simulate

2. Optional FastAPI adapter (if you prefer uvicorn):
       py -3 -m pip install fastapi uvicorn
       uvicorn main:app --reload --port 8000

Both modes share the SAME Hub ("single source of truth") from
server/ingabo_server.py, including /api/status and /api/trigger.
"""

from __future__ import annotations

import json
import os
import queue
import sys
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "server"))

import auth  # noqa: E402
import auth_http as ah  # noqa: E402
import ledger  # noqa: E402
import ingabo_server as srv  # noqa: E402
from brand import (  # noqa: E402
    BRAND_HEADER,
    BRAND_LOGO,
    BRAND_SHORT,
    BRAND_TITLE,
    brand_payload,
    dashboard_html,
)
from ingabo_server import (  # noqa: E402
    DEMO_HUB,
    HUB,
    STOP,
    WEB_DIR,
    maintenance_loop,
    simulator_loop,
    udp_loop,
)

# Canonical brand strings — also served at GET /api/brand and enforced on the
# HTML response by dashboard_html(), so the two run modes never disagree.
__all__ = [
    "BRAND_TITLE", "BRAND_LOGO", "BRAND_HEADER", "BRAND_SHORT", "app",
]


def run_stdlib() -> None:
    from ingabo_server import main as server_main

    server_main()


# --------------------------------------------------------------------------
# Optional FastAPI adapter. If FastAPI is not installed, `app` is simply None
# and `py -3 main.py` still runs the full stdlib server.
# --------------------------------------------------------------------------
try:
    from fastapi import FastAPI, Request
    from fastapi.responses import (
        FileResponse, HTMLResponse, JSONResponse, PlainTextResponse,
        RedirectResponse, StreamingResponse,
    )

    app = FastAPI(title="INZIRA AI - Rwanda")

    @app.middleware("http")
    async def security_middleware(request: Request, call_next):
        response = await call_next(request)
        for key, value in ah.security_headers().items():
            if key == "Cache-Control" and request.url.path == "/api/stream":
                response.headers[key] = "no-cache"
            else:
                response.headers[key] = value
        if ah.COOKIE_CSRF not in request.cookies:
            response.set_cookie(
                ah.COOKIE_CSRF, ah.new_csrf(), samesite="lax",
                secure=ah.request_uses_tls(request.headers),
            )
        return response

    if not getattr(HUB, "_bg_started", False):
        threading.Thread(target=maintenance_loop, daemon=True).start()
        if os.environ.get("INZIRA_NO_UDP") != "1":
            threading.Thread(target=udp_loop, args=(5005,), daemon=True).start()
        if os.environ.get("INZIRA_SIMULATE") == "1":
            threading.Thread(target=simulator_loop, daemon=True).start()
        if srv.PUBLIC_DEMO_ENABLED:
            threading.Thread(target=maintenance_loop, args=(DEMO_HUB,), daemon=True).start()
            threading.Thread(target=simulator_loop, args=(DEMO_HUB,), daemon=True).start()
        HUB._bg_started = True

    def _ctx(request: Request) -> dict:
        return ah.context(request.headers.get("cookie"))

    def _hub(request: Request) -> Hub:
        return DEMO_HUB if _ctx(request)["demo"] else HUB

    def _guard(request: Request, permission: str):
        user, demo, error, message = ah.can_read(
            request.headers.get("cookie"), permission
        )
        if error:
            return None, demo, JSONResponse({"ok": False, "error": message}, status_code=error)
        return user, demo, None

    def _write_guard(request: Request, permission: str):
        user, error, message = ah.can_write(
            request.headers.get("cookie"), request.headers.get(ah.CSRF_HEADER), permission
        )
        if error:
            return None, JSONResponse({"ok": False, "error": message}, status_code=error)
        return user, None

    def _csrf_guard(request: Request):
        ok, error, message = ah.can_auth_public(
            request.headers.get("cookie"), request.headers.get(ah.CSRF_HEADER)
        )
        return None if ok else JSONResponse({"ok": False, "error": message}, status_code=error)

    def _page_guard(request: Request, permission: str):
        _, _, error = _guard(request, permission)
        if error:
            return RedirectResponse("/login?next=" + request.url.path, status_code=302)
        return None

    def _html_file(name: str) -> str:
        with open(os.path.join(WEB_DIR, name), "r", encoding="utf-8") as fh:
            return fh.read()

    @app.get("/demo")
    def public_demo(request: Request):
        if not srv.PUBLIC_DEMO_ENABLED:
            return JSONResponse({"error": "Public demo disabled"}, status_code=404)
        response = RedirectResponse("/", status_code=302)
        response.set_cookie(ah.COOKIE_DEMO, "1", max_age=86400, samesite="lax",
                            secure=ah.request_uses_tls(request.headers))
        return response

    @app.get("/logout")
    def logout_page(request: Request):
        auth.logout(_ctx(request)["jar"].get(ah.COOKIE_SESSION))
        response = RedirectResponse("/login", status_code=302)
        response.delete_cookie(ah.COOKIE_SESSION, path="/")
        return response

    @app.get("/api/health")
    def health():
        return {"ok": True, "name": "INZIRA AI", "login_required": True,
                "public_demo": srv.PUBLIC_DEMO_ENABLED}

    @app.get("/api/brand")
    def get_brand():
        return brand_payload()

    @app.get("/api/corridors")
    def get_corridors():
        from corridors import CORRIDORS
        return CORRIDORS

    @app.get("/api/config")
    def get_config():
        return ah.client_config()

    @app.get("/api/auth/me")
    def auth_me(request: Request):
        ctx = _ctx(request)
        user = ctx["user"]
        public = ({key: user[key] for key in (
            "id", "full_name", "email", "phone", "role", "created_at", "last_login"
        )} if user else None)
        return {"authenticated": bool(user), "user": public, "demo": ctx["demo"],
                "csrf": user["csrf"] if user else ctx["csrf_cookie"],
                "roles": list(auth.ROLES)}

    @app.get("/api/auth/users")
    def auth_users(request: Request):
        _, _, error = _guard(request, "account.admin")
        if error:
            return error
        return {"users": auth.list_users()}

    @app.get("/api/verify")
    def get_verify(request: Request):
        _, demo, error = _guard(request, "verify.lookup")
        if error:
            return error
        records = (srv.demo_verification_records() if demo else ledger.lookup(
            plate=request.query_params.get("plate"), ref=request.query_params.get("ref")
        ))
        return {"records": records, "demo": demo}

    @app.get("/api/export_rnp", response_class=PlainTextResponse)
    def export_rnp(request: Request):
        _, demo, error = _guard(request, "export.rnp")
        if error:
            return error
        if demo:
            return JSONResponse({"error": "Public demo is read-only"}, status_code=403)
        return PlainTextResponse(ledger.export_csv(), media_type="text/csv")

    @app.get("/api/state")
    def get_state(request: Request):
        _, _, error = _guard(request, "state.read")
        if error:
            return error
        return _hub(request).snapshot()

    @app.get("/api/status")
    def get_status(request: Request):
        _, demo, error = _guard(request, "status.read")
        if error:
            return error
        payload = _hub(request).status_payload()
        payload["demo_mode"] = demo
        return payload

    @app.get("/api/stream")
    def stream(request: Request):
        _, _, error = _guard(request, "stream.read")
        if error:
            return error
        hub = _hub(request)

        def frames():
            q = hub.subscribe()
            try:
                snapshot = {"type": "snapshot", "state": hub.snapshot()}
                yield "data: " + json.dumps(snapshot, ensure_ascii=False) + "\n\n"
                while not STOP.is_set():
                    try:
                        event = q.get(timeout=15)
                    except queue.Empty:
                        yield ": keep-alive\n\n"
                        continue
                    yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
            finally:
                hub.unsubscribe(q)

        return StreamingResponse(frames(), media_type="text/event-stream")

    @app.get("/")
    def dashboard(request: Request):
        error = _page_guard(request, "dashboard.read")
        return error or HTMLResponse(dashboard_html(WEB_DIR))

    for _route, _file, _permission in (
        ("/verify", "verify.html", "verify.read"),
        ("/hospital", "hospital.html", "hospital.read"),
        ("/driver", "driver.html", "driver.read"),
        ("/account", "account.html", "account.read"),
        ("/login", "login.html", None),
        ("/register", "register.html", None),
        ("/forgot", "forgot.html", None),
        ("/reset", "reset.html", None),
    ):
        def _make_page(filename: str, permission: str | None):
            def page(request: Request):
                ctx = _ctx(request)
                if permission is None and ctx["user"]:
                    # Already signed in: never show a login/register form again.
                    return RedirectResponse(
                        ah.landing_path(ctx["user"], request.query_params.get("next")),
                        status_code=302,
                    )
                if permission:
                    error = _page_guard(request, permission)
                    if error:
                        return error
                return HTMLResponse(_html_file(filename))
            return page

        app.add_api_route(_route, _make_page(_file, _permission), methods=["GET"])

    for _route, _file, _mime in (
        ("/app.js", "app.js", "text/javascript"),
        ("/common.js", "common.js", "text/javascript"),
        ("/auth.js", "auth.js", "text/javascript"),
        ("/styles.css", "styles.css", "text/css"),
        ("/vendor/leaflet.js", "vendor/leaflet.js", "text/javascript"),
        ("/vendor/leaflet.css", "vendor/leaflet.css", "text/css"),
        ("/vendor/rwanda.geo.json", "vendor/rwanda.geo.json", "application/json"),
        ("/manifest.webmanifest", "manifest.webmanifest", "application/manifest+json"),
        ("/sw.js", "sw.js", "text/javascript"),
        ("/icon.svg", "icon.svg", "image/svg+xml"),
    ):
        def _make_asset(filename: str, mime: str):
            def asset():
                return FileResponse(os.path.join(WEB_DIR, filename), media_type=mime)
            return asset

        app.add_api_route(_route, _make_asset(_file, _mime), methods=["GET"])

    @app.post("/api/auth/register")
    async def post_register(request: Request):
        error = _csrf_guard(request)
        if error:
            return error
        payload = await request.json()
        result = auth.register(payload.get("full_name"), payload.get("email"),
                               payload.get("phone"), payload.get("password"),
                               payload.get("confirm"))
        return JSONResponse(result, status_code=200 if result["ok"] else 400)

    @app.post("/api/auth/login")
    async def post_login(request: Request):
        error = _csrf_guard(request)
        if error:
            return error
        payload = await request.json()
        result = auth.login(payload.get("email"), payload.get("password"),
                            request.client.host if request.client else "")
        if not result["ok"]:
            return JSONResponse(result, status_code=429 if result.get("locked") else 401)
        response = JSONResponse({"ok": True, "user": result["user"], "csrf": result["csrf"]})
        response.set_cookie(ah.COOKIE_SESSION, result["token"], max_age=auth.SESSION_TTL_S,
                            httponly=True, samesite="lax",
                            secure=ah.request_uses_tls(request.headers))
        response.set_cookie(ah.COOKIE_CSRF, result["csrf"], samesite="lax",
                            secure=ah.request_uses_tls(request.headers))
        response.delete_cookie(ah.COOKIE_DEMO, path="/")
        return response

    @app.post("/api/auth/forgot")
    async def post_forgot(request: Request):
        error = _csrf_guard(request)
        if error:
            return error
        payload = await request.json()
        return auth.create_reset(payload.get("email"))

    @app.post("/api/auth/reset")
    async def post_reset(request: Request):
        error = _csrf_guard(request)
        if error:
            return error
        payload = await request.json()
        result = auth.reset_password(payload.get("token"), payload.get("password"),
                                     payload.get("confirm"))
        return JSONResponse(result, status_code=200 if result["ok"] else 400)

    @app.post("/api/auth/logout")
    async def post_logout(request: Request):
        user, error = _write_guard(request, "account.write")
        if error:
            return error
        auth.logout(_ctx(request)["jar"].get(ah.COOKIE_SESSION))
        response = JSONResponse({"ok": True})
        response.delete_cookie(ah.COOKIE_SESSION, path="/")
        return response

    @app.post("/api/auth/profile")
    async def post_profile(request: Request):
        user, error = _write_guard(request, "account.write")
        if error:
            return error
        payload = await request.json()
        result = auth.update_profile(user["id"], payload.get("full_name"),
                                     payload.get("phone"))
        return JSONResponse(result, status_code=200 if result["ok"] else 400)

    @app.post("/api/auth/password")
    async def post_password(request: Request):
        user, error = _write_guard(request, "account.write")
        if error:
            return error
        payload = await request.json()
        result = auth.change_password(user["id"], payload.get("old_password"),
                                      payload.get("new_password"), payload.get("confirm"))
        return JSONResponse(result, status_code=200 if result["ok"] else 400)

    @app.post("/api/auth/role")
    async def post_role(request: Request):
        user, error = _write_guard(request, "account.admin")
        if error:
            return error
        payload = await request.json()
        result = auth.set_role(user, payload.get("user_id"), payload.get("role"))
        return JSONResponse(result, status_code=200 if result["ok"] else 400)

    @app.post("/api/gps")
    async def post_gps(request: Request):
        payload = await request.json()
        if not ah.gps_token_ok(payload.get("token")):
            return JSONResponse({"ok": False, "error": "Invalid or missing GPS token."}, status_code=401)
        ip = request.client.host if request.client else ""
        limited, message = ah.rate_limit("gps:" + ip, max_attempts=120, window_s=60)
        if not limited:
            return JSONResponse({"ok": False, "error": message}, status_code=429)
        try:
            lat = float(payload.get("lat"))
            lon = float(payload.get("lon"))
        except (TypeError, ValueError):
            return JSONResponse({"ok": False, "error": "lat and lon must be numbers"}, status_code=400)
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return JSONResponse({"ok": False, "error": "lat/lon outside valid range"}, status_code=400)
        emergency = str(payload.get("emergency", "")).lower() in ("1", "true", "yes", "on")
        event = {
            "type": "emergency_unit" if emergency else "unit",
            "id": str(payload.get("id") or "AMB_01")[:40],
            "lat": lat, "lon": lon,
            "speed": float(payload.get("speed") or 0),
            "heading": float(payload.get("heading") or 0),
            "emergency": emergency, "source": "gps",
        }
        for key in ("priority", "severity"):
            if key in payload:
                event[key] = payload[key]
        try:
            result = HUB.apply(event)
        except (ValueError, TypeError) as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        return {"ok": True, "unit": event["id"], "result": result}

    @app.post("/api/traffic")
    async def post_traffic(request: Request):
        payload = await request.json()
        if not ah.traffic_token_ok(payload.get("token")):
            return JSONResponse({"ok": False, "error": "Invalid or missing traffic-data token."}, status_code=401)
        ip = request.client.host if request.client else ""
        limited, message = ah.rate_limit("traffic:" + ip, max_attempts=120, window_s=60)
        if not limited:
            return JSONResponse({"ok": False, "error": message}, status_code=429)
        try:
            density = float(payload.get("density"))
        except (TypeError, ValueError):
            return JSONResponse({"ok": False, "error": "density must be a number"}, status_code=400)
        if not (0.0 <= density <= 200.0):
            return JSONResponse({"ok": False, "error": "density outside valid range 0..200"}, status_code=400)
        event = {
            "type": "density", "junction": str(payload.get("junction") or "J01")[:20],
            "density": density, "source": "traffic-feed",
        }
        try:
            result = HUB.apply(event)
        except (ValueError, TypeError) as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        return {"ok": True, "result": result}

    @app.post("/api/ussd")
    async def post_ussd(request: Request):
        _, error = _write_guard(request, "ussd.write")
        if error:
            return error
        payload = await request.json()
        return HUB.ussd(payload.get("text"), payload.get("msisdn"))

    @app.post("/api/appeal")
    async def post_appeal(request: Request):
        _, error = _write_guard(request, "appeal.write")
        if error:
            return error
        payload = await request.json()
        return ledger.add_appeal(
            str(payload.get("ref") or ""), str(payload.get("reason") or "")
        )

    @app.post("/api/event")
    async def post_event(request: Request):
        _, error = _write_guard(request, "event.write")
        if error:
            return error
        try:
            payload = await request.json()
            return HUB.apply(payload)
        except (ValueError, TypeError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)

    @app.post("/api/trigger")
    async def post_trigger(request: Request):
        payload = await request.json()
        action = str(payload.get("action") or "")
        normalized = {"corridor": "switch", "rain_mode": "rain",
                      "hospital_sync": "er_sync", "vehicle": "event"}.get(action, action)
        permission = {"event": "event.write", "ussd": "ussd.write",
                      "appeal": "appeal.write", "verify": "verify.lookup"}.get(
                          normalized, "trigger." + normalized)
        _, error = _write_guard(request, permission)
        if error:
            return error
        return HUB.trigger(action, payload)

except ImportError:
    app = None  # normal: FastAPI is optional


if __name__ == "__main__":
    run_stdlib()
