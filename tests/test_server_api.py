import http.cookiejar
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

# Keep ledger and account tests isolated from any real demo databases.
TEST_DB = os.path.join(tempfile.gettempdir(), "inzira_api_%d.db" % os.getpid())
TEST_USERS_DB = os.path.join(tempfile.gettempdir(), "inzira_users_api_%d.db" % os.getpid())
os.environ["INZIRA_DB_FILE"] = TEST_DB
os.environ["INZIRA_USERS_DB"] = TEST_USERS_DB
os.environ["INZIRA_ADMIN_EMAIL"] = "admin@inzira.test"
os.environ["INZIRA_ADMIN_PASSWORD"] = "TestAdminPass123!"

import auth  # noqa: E402
import ingabo_server as srv  # noqa: E402
import ledger  # noqa: E402


def tearDownModule():
    for db_file in (TEST_DB, TEST_USERS_DB):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(db_file + suffix)
            except OSError:
                pass


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.hub = srv.Hub()

    def test_status_contract_keys(self):
        payload = self.hub.status_payload()
        for key in (
            "pcu", "green_duration", "green_waves", "events", "mode",
            "active_node", "ambulance", "ambulances", "selected_unit",
            "watchlist_hits", "co2", "vehicles", "lora_rssi",
            "siren_db", "siren_hz", "logs", "brand",
            "corridor", "corridor_label", "nodes", "hospital_target", "er_gate",
            "er_sync", "ussd", "verification", "last_violation", "amb_idx",
            "amb_id", "speed", "rain_mode", "solar_pct", "aqi", "time_saved_min",
            "green_wave_active", "patient_priority", "er_countdown_seconds",
            "active_lat", "active_lon",
        ):
            self.assertIn(key, payload)
        self.assertIn("eta_min", payload["ambulance"])
        self.assertEqual(payload["mode"], "NORMAL")
        self.assertEqual(payload["corridor"], "EAST")
        self.assertIn("Kayonza Axis", payload["nodes"][0]["name"])
        self.assertEqual(
            payload["brand"]["header"],
            "INZIRA AI — Smart Traffic & Emergency Corridor Control",
        )

    def test_trigger_green_wave_locks_duration(self):
        payload = self.hub.trigger("green_wave")
        self.assertEqual(payload["mode"], "EMERGENCY")
        self.assertEqual(payload["green_duration"], 99)
        self.assertGreaterEqual(payload["green_waves"], 1)
        self.assertGreater(payload["time_saved_min"], 0)

    def test_trigger_reset_restores_normal(self):
        self.hub.trigger("green_wave")
        payload = self.hub.trigger("reset")
        self.assertEqual(payload["mode"], "NORMAL")
        self.assertNotEqual(payload["green_duration"], 99)

    def test_trigger_event_uses_rwanda_plate_and_rnp(self):
        payload = self.hub.trigger("event")
        anpr_logs = [entry for entry in payload["logs"] if entry["tag"] == "ANPR ALERT"]
        self.assertTrue(anpr_logs)
        log = anpr_logs[0]
        self.assertRegex(log["msg"], r"\bRA[DEFGK] \d{3} [ABCK]\b")
        self.assertIn("RNP Dispatch", log["msg"])
        self.assertIn("/verify", log["msg"])
        voice_logs = [entry for entry in payload["logs"] if entry["tag"] == "VOICE AI"]
        self.assertTrue(voice_logs)
        self.assertIn("Ubutumwa bwihutirwa", voice_logs[0]["msg"])

    def test_density_log_has_intersection_and_action(self):
        self.hub.apply({
            "type": "density", "junction": "J01", "junction_name": "Kigali CBD",
            "density": 10.5, "command": "NORMAL", "action": "density-based timing",
            "vehicles": {"moto": 12, "car": 4, "bus": 1, "truck": 0},
            "green_seconds": 30, "green_time": 30, "duration": 30,
        })
        payload = self.hub.status_payload()
        log = payload["logs"][0]
        self.assertEqual(log["tag"], "DENSITY")
        self.assertIn("Kigali CBD", log["msg"])
        self.assertIn("30s", log["msg"])
        self.assertIn("NORMAL", log["msg"])
        self.assertEqual(payload["vehicles"]["moto"], 12)
        self.assertEqual(payload["pcu"], 10.5)

    def test_voice_alert_format_is_kinyarwanda(self):
        from integrations.mtn_voice import format_alert, send_alert

        alert = format_alert({
            "plate": "RAG 412 B", "junction_name": "Kacyiru",
            "kind": "lane_obstruction",
        })
        self.assertEqual(alert["language"], "rw")
        self.assertIn("RAG 412 B", alert["text"])
        self.assertIn("Kacyiru", alert["text"])
        with mock.patch.dict(os.environ, {"MTN_SMS_ENDPOINT": ""}):
            self.assertFalse(send_alert({})["sent"])

    def test_telemetry_updates_rssi_and_siren(self):
        self.hub.apply({"type": "telemetry", "lora_rssi": "-81 dBm (MESH OK)",
                        "siren_db": 46, "siren_hz": 700})
        payload = self.hub.status_payload()
        self.assertEqual(payload["lora_rssi"], "-81 dBm (MESH OK)")
        self.assertEqual(payload["siren_db"], 46)
        self.assertEqual(payload["siren_hz"], 700)

    def test_trigger_stolen_plate_hits_watchlist_and_rnp(self):
        payload = self.hub.trigger("stolen_plate")
        stolen_logs = [entry for entry in payload["logs"] if entry["tag"] == "STOLEN PLATE"]
        self.assertTrue(stolen_logs)
        self.assertIn("RNP Dispatch", stolen_logs[0]["msg"])
        self.assertGreaterEqual(payload["watchlist_hits"], 1)
        voice_logs = [entry for entry in payload["logs"] if entry["tag"] == "VOICE AI"]
        self.assertTrue(any("watchlist" in e["msg"] for e in voice_logs))

    def test_multi_ambulance_triage_selects_highest_priority(self):
        self.hub.apply({"type": "emergency_unit", "id": "AMB_01",
                        "lat": -1.9441, "lon": 30.0619, "speed": 60,
                        "heading": 0, "emergency": True, "priority": 2})
        payload = self.hub.trigger("triage")
        self.assertEqual(payload["selected_unit"], "AMB_02")
        self.assertEqual(payload["ambulance"]["id"], "AMB_02")
        self.assertEqual(payload["ambulances"][0]["priority"], 3)
        self.assertEqual(payload["ambulance"]["severity"], "critical")
        self.assertEqual(payload["patient_priority"], "P1 Trauma")

    def test_co2_tracker_accumulates_green_wave_savings(self):
        payload = self.hub.trigger("green_wave")
        self.assertGreater(payload["co2"]["saved_kg"], 0)
        self.assertGreater(payload["co2"]["fuel_l_saved"], 0)
        self.assertIn("basis", payload["co2"])

    def test_ussd_choice_two_is_rwamagana_king_faisal(self):
        result = self.hub.ussd("*801*2#", msisdn="0788123456")
        self.assertEqual(result["selection"], "2")
        self.assertEqual(result["corridor"], "EAST")
        self.assertIn("Rwamagana", result["label"])
        self.assertIn("King Faisal", result["label"])
        payload = result["status"]
        self.assertEqual(payload["hospital_target"], "King Faisal Hospital")
        self.assertEqual(payload["er_gate"], "Gate B")
        self.assertEqual(payload["ussd"]["selection"], "2")
        self.assertTrue(any(e["tag"] == "USSD *801#" for e in payload["logs"]))

    def test_ussd_menu_and_hazard_report(self):
        menu = self.hub.ussd("*801#")
        self.assertTrue(menu["menu"])
        self.assertIn("2. Rwamagana", menu["response"])
        hazard = self.hub.ussd("*801*9#")
        self.assertTrue(hazard["hazard"])
        self.assertIn("RTDA", hazard["response"])

    def test_corridor_switch_updates_nodes_and_hospital(self):
        payload = self.hub.trigger("switch", {"corridor": "NORTH"})
        self.assertEqual(payload["corridor"], "NORTH")
        self.assertIn("Musanze — Nyabugogo — Kigali", payload["corridor_label"])
        self.assertIn("Musanze Axis", [n["name"] for n in payload["nodes"]])
        self.assertTrue(any("Nyabugogo" in n["name"] for n in payload["nodes"]))
        self.assertFalse(any("Rulindo" in n["name"] for n in payload["nodes"]))
        self.assertEqual(payload["hospital_target"], "CHUK Kigali")

    def test_er_sync_notifies_gate_with_countdown(self):
        with mock.patch.dict(os.environ, {"HOSPITAL_ER_WEBHOOK": ""}):
            payload = self.hub.trigger("er_sync")
        sync = payload["er_sync"]
        self.assertFalse(sync["sent"])
        self.assertRegex(sync["message"], r"Trauma Unit arriving in \d+ min — .+ cleared")
        self.assertTrue(any(e["tag"] == "ER 912" for e in payload["logs"]))

    def test_rain_mode_adds_braking_buffer(self):
        self.hub.apply({
            "type": "density", "junction": "J01", "junction_name": "Kigali CBD",
            "density": 8.0, "vehicles": {"moto": 9, "car": 3, "bus": 1, "truck": 0},
            "green_seconds": 30,
        })
        before = self.hub.status_payload()["green_duration"]
        payload = self.hub.trigger("rain")
        self.assertTrue(payload["rain_mode"])
        self.assertEqual(payload["green_duration"], before + 6)

    def test_ledger_verification_and_appeal(self):
        self.hub.trigger("event")
        ref = self.hub.state["last_violation"]["ref_code"]
        self.assertTrue(ref and ref.startswith("IRM-"))
        records = ledger.lookup(ref=ref)
        self.assertEqual(len(records), 1)
        self.assertIn("snapshot_id", records[0]["evidence"])
        self.assertEqual(ledger.add_appeal(ref, "Ntasinye n'ibimenyetso")["status"], "under review")
        self.assertEqual(
            ledger.lookup(ref=ref)[0]["appeal"]["reason"],
            "Ntasinye n'ibimenyetso",
        )

    def test_reset_clears_national_layers(self):
        self.hub.ussd("*801*2#")
        self.hub.trigger("rain")
        self.hub.trigger("er_sync")
        self.hub.trigger("event")
        payload = self.hub.trigger("reset")
        self.assertFalse(payload["rain_mode"])
        self.assertIsNone(payload["er_sync"])
        self.assertIsNone(payload["ussd"])
        self.assertIsNone(payload["last_violation"])
        self.assertEqual(payload["mode"], "NORMAL")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpRouteTests(unittest.TestCase):
    def setUp(self):
        self.hub = srv.Hub()
        self.hub_patch = mock.patch.object(srv, "HUB", self.hub)
        self.hub_patch.start()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.httpd.server_port
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies)
        )
        self.opener.open(self.base + "/login").read()  # obtain CSRF cookie
        body = json.dumps({
            "email": "admin@inzira.test", "password": "TestAdminPass123!",
        }).encode("utf-8")
        request = urllib.request.Request(
            self.base + "/api/auth/login", data=body,
            headers={"Content-Type": "application/json", "X-CSRF-Token": self._csrf()},
        )
        result = json.loads(self.opener.open(request).read().decode("utf-8"))
        self.assertTrue(result["ok"])

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.hub_patch.stop()

    def _csrf(self):
        return next(cookie.value for cookie in self.cookies if cookie.name == "inzira_csrf")

    def _post(self, path, payload, opener=None):
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.base + path, data=body,
            headers={"Content-Type": "application/json", "X-CSRF-Token": self._csrf()},
        )
        return (opener or self.opener).open(request)

    def test_signed_in_users_never_see_auth_forms(self):
        # A signed-in visitor must land in their own area, never on a login form.
        for path in ("/login", "/register", "/forgot", "/reset"):
            with self.opener.open(self.base + path) as response:
                # urllib follows the 302; the final page must be the user's own area.
                self.assertEqual(response.geturl(), self.base + "/")
                self.assertNotIn('id="loginForm"', response.read().decode("utf-8"))
        with self.opener.open(self.base + "/login?next=/account") as response:
            self.assertEqual(response.geturl(), self.base + "/account")
        # A crafted external ?next= must never become an open redirect.
        with self.opener.open(self.base + "/login?next=https://evil.example") as response:
            self.assertEqual(response.geturl(), self.base + "/")
        # Guests and signed-out users still get the real form.
        guest = urllib.request.build_opener()
        with guest.open(self.base + "/login") as response:
            html = response.read().decode("utf-8")
        self.assertIn("Sign in", html)
        self.assertIn("Create account", html)
        with self.opener.open(self.base + "/logout") as response:
            self.assertEqual(response.status, 200)
        with self.opener.open(self.base + "/login") as response:
            self.assertIn("Sign in", response.read().decode("utf-8"))

    def test_new_routes_are_served(self):
        with self.opener.open(self.base + "/api/corridors") as response:
            corridors = json.loads(response.read().decode("utf-8"))
        self.assertIn("EAST", corridors)
        self.assertIn("NORTH", corridors)
        self.assertIn("SOUTH", corridors)

        with self.opener.open(self.base + "/api/config") as response:
            config = json.loads(response.read().decode("utf-8"))
        self.assertIn("map_provider", config)
        self.assertEqual(config["gps_endpoint"], "/api/gps")
        self.assertEqual(config["traffic_endpoint"], "/api/traffic")
        self.assertIn(config["map_provider"], ("leaflet", "mapbox", "google"))
        self.assertFalse(config["live_mode"])

        with self.opener.open(self.base + "/vendor/rwanda.geo.json") as response:
            boundary = json.loads(response.read().decode("utf-8"))
        self.assertEqual(boundary["features"][0]["properties"]["name"], "Rwanda")

        with self._post("/api/ussd", {"text": "*801*2#", "msisdn": "0788000000"}) as response:
            ussd = json.loads(response.read().decode("utf-8"))
        self.assertIn("King Faisal", ussd["response"])

        self.hub.trigger("event")
        ref = self.hub.state["last_violation"]["ref_code"]
        with self.opener.open(self.base + "/api/verify?ref=" + ref) as response:
            verified = json.loads(response.read().decode("utf-8"))
        self.assertEqual(verified["records"][0]["ref_code"], ref)

        with self._post("/api/appeal", {"ref": ref, "reason": "Test appeal"}) as response:
            appeal = json.loads(response.read().decode("utf-8"))
        self.assertTrue(appeal["ok"])

        with self.opener.open(self.base + "/api/export_rnp") as response:
            csv_text = response.read().decode("utf-8")
        self.assertIn("Irembo_Ref", csv_text)
        self.assertIn(ref, csv_text)

        for path, expected in (
            ("/verify", "Irembo / RNP violation verification"),
            ("/hospital", "Emergency Department · Triage Board"),
            ("/driver", "Abamotari / drivers"),
            ("/account", "ACCOUNT MANAGEMENT"),
        ):
            with self.opener.open(self.base + path) as response:
                html = response.read().decode("utf-8")
            self.assertIn(expected, html)
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        with self.opener.open(self.base + "/hospital") as response:
            hospital = response.read().decode("utf-8")
        self.assertIn("P1 TRAUMA", hospital)
        self.assertIn("er_countdown_seconds", hospital)
        with self.opener.open(self.base + "/driver") as response:
            driver = response.read().decode("utf-8")
        self.assertIn("WARN_DISTANCE = 500", driver)
        self.assertIn("tega inzira", driver)

        with self.opener.open(self.base + "/manifest.webmanifest") as response:
            manifest = json.loads(response.read().decode("utf-8"))
        self.assertEqual(manifest["start_url"], "/driver")

        with self.opener.open(self.base + "/sw.js") as response:
            worker = response.read().decode("utf-8")
        self.assertIn("inzira-ai-companion", worker)

        with self.opener.open(self.base + "/icon.svg") as response:
            icon = response.read().decode("utf-8")
        self.assertIn("<svg", icon)

        self.hub.trigger("green_wave")
        with self.opener.open(self.base + "/api/status") as response:
            status = json.loads(response.read().decode("utf-8"))
        self.assertEqual(status["patient_priority"], "P1 Trauma")
        self.assertIn("green_wave_active", status)
        self.assertIn("er_countdown_seconds", status)

    def test_anonymous_api_is_rejected_and_demo_is_read_only(self):
        anonymous = urllib.request.build_opener(_NoRedirect())
        with self.assertRaises(urllib.error.HTTPError) as caught:
            anonymous.open(self.base + "/api/status")
        self.assertEqual(caught.exception.code, 401)

        with self.assertRaises(urllib.error.HTTPError) as caught:
            anonymous.open(self.base + "/api/state")
        self.assertEqual(caught.exception.code, 401)

        demo = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        demo.open(self.base + "/demo")
        with demo.open(self.base + "/api/status") as response:
            status = json.loads(response.read().decode("utf-8"))
        self.assertTrue(status["demo_mode"])
        request = urllib.request.Request(
            self.base + "/api/trigger", data=b'{"action":"green_wave"}',
            headers={"Content-Type": "application/json", "X-CSRF-Token": "x"},
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            demo.open(request)
        self.assertEqual(caught.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            demo.open(self.base + "/api/export_rnp")
        self.assertEqual(caught.exception.code, 403)

    def test_csrf_is_required_for_writes(self):
        body = json.dumps({"action": "green_wave"}).encode("utf-8")
        request = urllib.request.Request(
            self.base + "/api/trigger", data=body,
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.opener.open(request)
        self.assertEqual(caught.exception.code, 403)

    def test_gps_ingest_requires_device_token(self):
        location = {"id": "AMB_GPS", "lat": -1.94, "lon": 30.07,
                    "speed": 72, "heading": 45, "emergency": True}
        with mock.patch.dict(os.environ, {"INZIRA_GPS_TOKEN": "test-gps-token"}):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self._post("/api/gps", dict(location, token="wrong"))
            self.assertEqual(caught.exception.code, 401)

            with self._post("/api/gps", dict(location, token="test-gps-token")) as response:
                result = json.loads(response.read().decode("utf-8"))
            self.assertTrue(result["ok"])
            self.assertEqual(result["unit"], "AMB_GPS")
            with self.opener.open(self.base + "/api/status") as response:
                status = json.loads(response.read().decode("utf-8"))
            self.assertEqual(status["amb_id"], "AMB_GPS")
            self.assertAlmostEqual(status["ambulance"]["lat"], -1.94)
            self.assertAlmostEqual(status["ambulance"]["lon"], 30.07)

    def test_traffic_feed_requires_device_token(self):
        reading = {"junction": "J01", "density": 27.5}
        with mock.patch.dict(os.environ, {"INZIRA_TRAFFIC_TOKEN": "test-traffic-token"}):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self._post("/api/traffic", dict(reading, token="wrong"))
            self.assertEqual(caught.exception.code, 401)
            with self._post("/api/traffic", dict(reading, token="test-traffic-token")) as response:
                result = json.loads(response.read().decode("utf-8"))
            self.assertTrue(result["ok"])
            with self.opener.open(self.base + "/api/status") as response:
                status = json.loads(response.read().decode("utf-8"))
            self.assertGreaterEqual(float(status["pcu"]), 27.5)

    def test_database_files_are_not_served(self):
        for path in ("/inzira_ai_national.db", "/../inzira_ai_users.db", "/main.py"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.opener.open(self.base + path)
            self.assertEqual(caught.exception.code, 404)


class AccountSecurityTests(unittest.TestCase):
    def _email(self, prefix):
        return "%s%d@inzira.test" % (prefix, id(self))

    def test_password_hash_uses_salted_pbkdf2(self):
        salt = "a" * 32
        digest = auth.hash_password("CorrectHorse9!", salt)
        self.assertNotEqual(digest, auth.hash_password("CorrectHorse9!", "b" * 32))
        self.assertTrue(auth.verify_password("CorrectHorse9!", digest, salt))
        self.assertFalse(auth.verify_password("wrong", digest, salt))

    def test_registration_validation_and_default_role(self):
        email = self._email("new")
        self.assertIn("valid email", auth.register(
            "Test User", "bad", "0788000001", "LongPass12345!", "LongPass12345!"
        )["error"])
        self.assertIn("12-128", auth.register(
            "Test User", email, "0788000002", "short", "short"
        )["error"])
        self.assertIn("do not match", auth.register(
            "Test User", email, "0788000002", "LongPass12345!", "OtherPass12345!"
        )["error"])
        result = auth.register("Test User", email, "0788000002",
                               "LongPass12345!", "LongPass12345!")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["user"]["role"], auth.PUBLIC_USER)
        self.assertEqual(result["user"]["phone"], "+250788000002")
        self.assertNotIn("password", result["user"])

    def test_role_permissions_and_session_lifecycle(self):
        email = self._email("role")
        user_id = auth.register("Role User", email, "0788000003",
                                "RolePass12345!", "RolePass12345!")["user"]["id"]
        login = auth.login(email, "RolePass12345!")
        self.assertTrue(login["ok"])
        token = login["token"]
        user = auth.session(token)
        self.assertIsNotNone(user)
        self.assertFalse(auth.role_can(user, "dashboard.read"))
        self.assertTrue(auth.role_can(user, "verify.read"))
        self.assertFalse(auth.role_can(user, "trigger.green_wave"))
        self.assertFalse(auth.role_can(user, "account.admin"))
        admin = auth.session(auth.login("admin@inzira.test", "TestAdminPass123!")["token"])
        self.assertTrue(auth.role_can(admin, "trigger.green_wave"))
        self.assertTrue(auth.role_can(admin, "account.admin"))

        self.assertFalse(auth.set_role(user, user_id, auth.ADMIN)["ok"])
        promoted = auth.set_role(admin, user_id, auth.TRAFFIC_OFFICER)
        self.assertTrue(promoted["ok"])
        self.assertIsNone(auth.session(token))  # role change invalidates sessions
        second = auth.login(email, "RolePass12345!")
        self.assertTrue(auth.role_can(auth.session(second["token"]), "trigger.green_wave"))
        auth.logout(second["token"])
        self.assertIsNone(auth.session(second["token"]))

    def test_role_matrix_least_privilege(self):
        def can(role, permission):
            return auth.role_can({"role": role}, permission)

        self.assertTrue(can(auth.TRAFFIC_OFFICER, "dashboard.read"))
        self.assertFalse(can(auth.TRAFFIC_OFFICER, "hospital.read"))
        self.assertTrue(can(auth.HOSPITAL, "hospital.read"))
        self.assertFalse(can(auth.HOSPITAL, "dashboard.read"))
        self.assertTrue(can(auth.DRIVER, "driver.read"))
        self.assertFalse(can(auth.DRIVER, "verify.read"))
        self.assertTrue(can(auth.PUBLIC_USER, "verify.read"))
        self.assertFalse(can(auth.PUBLIC_USER, "driver.read"))
        self.assertTrue(can(auth.PUBLIC_USER, "account.write"))

    def test_login_rate_limit(self):
        email = self._email("locked")
        for _ in range(auth.LOGIN_MAX_ATTEMPTS):
            auth.login(email, "WrongPass12345!")
        self.assertTrue(auth.login(email, "WrongPass12345!").get("locked"))

    def test_reset_token_is_single_use(self):
        email = self._email("reset")
        auth.register("Reset User", email, "0788000004",
                      "ResetPass12345!", "ResetPass12345!")
        token = auth.create_reset(email)["demo_token"]
        self.assertTrue(auth.reset_password(token, "NewPass12345!", "NewPass12345!")["ok"])
        self.assertFalse(auth.reset_password(token, "OtherPass12345!",
                                             "OtherPass12345!")["ok"])
        self.assertTrue(auth.login(email, "NewPass12345!")["ok"])

    def test_demo_hub_never_writes_the_real_ledger(self):
        before = len(ledger.lookup())
        demo_hub = srv.Hub(persist=False)
        demo_hub.trigger("event")
        self.assertEqual(demo_hub.state["last_violation"]["ref_code"], "IRM-DEMO")
        self.assertEqual(len(ledger.lookup()), before)
        self.assertEqual(srv.demo_verification_records()[0]["ref_code"], "IRM-DEMO")

    def test_bootstrap_admin_exists_with_admin_role(self):
        admin = auth.session(auth.login("admin@inzira.test", "TestAdminPass123!")["token"])
        self.assertEqual(admin["role"], auth.ADMIN)
        self.assertTrue(any(user["email"] == "admin@inzira.test"
                            for user in auth.list_users()))

    def test_bootstrap_never_resets_an_existing_admin_password(self):
        path = os.path.join(tempfile.gettempdir(), "inzira_bootstrap_%d.db" % os.getpid())
        try:
            with mock.patch.object(auth, "DB_FILE", path):
                with mock.patch.dict(os.environ, {
                    "INZIRA_ADMIN_EMAIL": "safe@inzira.test",
                    "INZIRA_ADMIN_PASSWORD": "FirstPass123!",
                }):
                    auth.init_db()
                self.assertTrue(auth.login("safe@inzira.test", "FirstPass123!")["ok"])
                with mock.patch.dict(os.environ, {
                    "INZIRA_ADMIN_EMAIL": "safe@inzira.test",
                    "INZIRA_ADMIN_PASSWORD": "SecondPass123!",
                }):
                    auth.init_db()
                self.assertTrue(auth.login("safe@inzira.test", "FirstPass123!")["ok"])
                self.assertFalse(auth.login("safe@inzira.test", "SecondPass123!")["ok"])
        finally:
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.remove(path + suffix)
                except OSError:
                    pass


if __name__ == "__main__":
    unittest.main()
