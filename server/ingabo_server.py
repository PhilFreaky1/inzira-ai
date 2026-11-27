"""INZIRA AI - zero-dependency live server.

Serves the police dashboard, accepts events from the AI camera over HTTP,
accepts LoRa gateway packets over UDP, and broadcasts everything to the
dashboard via Server-Sent Events (SSE).

    py -3 server/ingabo_server.py --simulate
    # open http://127.0.0.1:8000
    # public read-only demo: http://127.0.0.1:8000/demo
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from datetime import datetime
import queue
import random
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, "web")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "ai"))

import auth  # noqa: E402
import auth_http as ah  # noqa: E402
import ledger  # noqa: E402
from brand import brand_payload, dashboard_html  # noqa: E402
from corridors import CORRIDORS, corridor_info, corridor_nodes  # noqa: E402
from core import approaching_junction, distance_m, green_time  # noqa: E402
from features import (  # noqa: E402
    STOLEN_PLATES, co2_saved, eta_minutes, is_stolen_plate,
    nearest_node_index, triage_rows,
)
from integrations.hospital_sync import build_notification, notify_er  # noqa: E402
from integrations.mtn_voice import format_alert  # noqa: E402
from integrations.ussd import parse_ussd  # noqa: E402

# Demo coordinates around Kigali. Replace with surveyed junction data.
# corridor_heading_deg=None -> use the live bearing to the junction, so the
# demo accepts any approach direction but still rejects units moving away.
# In production, put the surveyed approach-lane bearing here (see firmware).
JUNCTIONS = [
    {"id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619, "corridor_heading_deg": None},
    {"id": "J02", "name": "Kacyiru", "lat": -1.9380, "lon": 30.0660, "corridor_heading_deg": None},
    {"id": "J03", "name": "Nyarugenge", "lat": -1.9500, "lon": 30.0570, "corridor_heading_deg": None},
    {"id": "J04", "name": "Gikomero", "lat": -1.9310, "lon": 30.0740, "corridor_heading_deg": None},
    {"id": "J05", "name": "Kayonza Axis", "lat": -1.9210, "lon": 30.0900, "corridor_heading_deg": None},
]


class Hub:
    """Thread-safe shared state + fan-out to SSE clients."""

    def __init__(self, persist: bool = True) -> None:
        # persist=False is the public demo hub: it simulates traffic but never
        # writes violations or appeals to the real Irembo/RNP evidence ledger.
        self.persist = persist
        self.lock = threading.RLock()
        self.subscribers: set[queue.Queue] = set()
        self.seq = 0
        self.last_siren = 0.0
        self.telemetry = {
            "lora_rssi": "-74 dBm (MESH OK)",
            "siren_db": 42,
            "siren_hz": 620,
        }
        self.state = {
            "corridor": "EAST",
            "corridor_label": corridor_info("EAST")["label"],
            "nodes": corridor_nodes("EAST"),
            "hospital": corridor_info("EAST")["hospital"],
            "er_gate": corridor_info("EAST")["er_gate"],
            "amb_idx": 0,
            "amb_id": "AMB_RW_01",
            "speed": 65,
            "rain_mode": False,
            "solar_pct": 96,
            "aqi": 38,
            "time_saved_min": 0,
            "er_sync": None,
            "ussd": None,
            "verification": [],
            "last_violation": None,
            "units": {},
            "signals": {
                node["id"]: {
                    "id": node["id"],
                    "j_id": node.get("j_id"),
                    "name": node["name"],
                    "state": "NORMAL",
                    "green_seconds": 15,
                    "green_until": 0.0,
                    "unit_id": None,
                    "distance_m": None,
                }
                for node in corridor_nodes("EAST")
            },
            "events": [],
            "stats": {
                "events_total": 0, "violations": 7, "green_waves": 0,
                "peak_density": 0.0, "density_samples": 0, "watchlist_hits": 0,
            },
            "server_time": time.time(),
        }

    # ---- subscriptions -------------------------------------------------
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self.lock:
            self.subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            self.subscribers.discard(q)

    def _broadcast(self, event: dict) -> None:
        for q in list(self.subscribers):
            try:
                q.put_nowait(event)
            except queue.Full:
                pass

    # ---- state ---------------------------------------------------------
    def snapshot(self) -> dict:
        with self.lock:
            data = copy.deepcopy(self.state)
        data["server_time"] = time.time()
        return data

    def _record(self, event: dict) -> None:
        self.seq += 1
        event["seq"] = self.seq
        event.setdefault("ts", round(time.time(), 3))
        self.state["events"].insert(0, event)
        del self.state["events"][60:]
        self.state["stats"]["events_total"] += 1
        if event.get("type") == "violation":
            self.state["stats"]["violations"] += 1
        if event.get("type") == "green_wave":
            self.state["stats"]["green_waves"] += 1
        if event.get("type") == "density":
            density = float(event.get("density", 0) or 0)
            self.state["stats"]["peak_density"] = max(
                self.state["stats"]["peak_density"], density
            )
            self.state["stats"]["density_samples"] += 1
        if event.get("type") == "violation" and event.get("kind") == "stolen_plate":
            self.state["stats"]["watchlist_hits"] += 1
        self._broadcast(event)

    def apply(self, raw: dict) -> dict:
        """Ingest one event and derive signal decisions from it."""
        if not isinstance(raw, dict):
            raise ValueError("event must be a JSON object")
        event = dict(raw)
        etype = event.get("type") or "unit"

        with self.lock:
            if etype in ("unit", "emergency_unit", "ambulance", "police"):
                uid = str(event.get("id", "UNIT_01"))
                heading = float(event.get("heading", 0) or 0)
                emergency = bool(event.get("emergency", etype != "unit"))
                unit = {
                    "id": uid,
                    "lat": float(event.get("lat", 0)),
                    "lon": float(event.get("lon", 0)),
                    "speed": float(event.get("speed", 0) or 0),
                    "heading": heading,
                    "emergency": emergency,
                    "priority": int(event.get("priority", 2 if emergency else 1) or 0),
                    "severity": str(event.get("severity", "critical" if emergency else "standard")),
                    "ts": round(time.time(), 3),
                }
                self.state["units"][uid] = unit

                # Multi-ambulance triage: the highest-priority unit owns the corridor.
                dominant = max(
                    self.state["units"].values(),
                    key=lambda u: (int(u.get("priority", 0) or 0), float(u.get("ts", 0) or 0)),
                )
                self.state["amb_id"] = dominant["id"]
                for sig in self.state["signals"].values():
                    if (sig.get("state") == "GREEN_WAVE" and sig.get("unit_id")
                            and sig["unit_id"] != dominant["id"]):
                        sig.update({
                            "state": "NORMAL",
                            "green_seconds": green_time(self.state["stats"]["peak_density"]),
                            "unit_id": None, "distance_m": None, "green_until": 0.0,
                        })
                        self._record({
                            "type": "signal_release", "junction": sig["id"],
                            "junction_name": sig["name"],
                            "message": f"Corridor reassigned to higher-priority unit {dominant['id']}",
                        })

                self._record({"type": "unit", **unit})

                if emergency and dominant["id"] == uid:
                    for junction in self.state["nodes"]:
                        ok, dist = approaching_junction(
                            unit["lat"], unit["lon"], heading,
                            junction["lat"], junction["lon"], None, radius_m=400.0,
                        )
                        if ok:
                            sig = self.state["signals"].get(junction["id"])
                            if sig is None:
                                continue
                            sig.update({
                                "state": "GREEN_WAVE",
                                "green_seconds": 999,
                                "green_until": time.time() + 8.0,
                                "unit_id": uid,
                                "distance_m": round(dist, 1),
                            })
                            self._record({
                                "type": "green_wave",
                                "junction": junction["id"],
                                "junction_name": junction["name"],
                                "unit_id": uid,
                                "distance_m": round(dist, 1),
                                "lat": junction["lat"],
                                "lon": junction["lon"],
                                "priority": unit["priority"],
                                "corridor": self.state["corridor"],
                            })
            elif etype == "siren":
                self.telemetry["siren_db"] = float(event.get("siren_db", 102))
                self.telemetry["siren_hz"] = float(event.get("siren_hz", 920))
                self.last_siren = time.time()
                self._record(event)
            elif etype == "telemetry":
                for key in ("lora_rssi", "siren_db", "siren_hz", "mesh"):
                    if key in event:
                        self.telemetry[key] = event[key]
                self._record(event)
            else:
                if etype == "violation" and (
                    event.get("kind") == "stolen_plate" or is_stolen_plate(event.get("plate"))
                ):
                    event["kind"] = "stolen_plate"
                    event["officer_notified"] = "RNP Dispatch"
                    event.setdefault("message", "Stolen plate watchlist hit")
                    event["watchlist_match"] = True
                if etype == "violation":
                    idx = nearest_node_index(
                        float(event.get("lat", 0) or 0), float(event.get("lon", 0) or 0),
                        self.state["nodes"],
                    )
                    event["node_idx"] = idx
                    if self.persist:
                        try:
                            event["ref_code"] = ledger.record_violation(
                                event, self.state["corridor"], self.state["nodes"],
                                self.state.get("amb_id", "AMB_RW_01"),
                            )
                        except Exception as exc:
                            event["ref_code"] = None
                            print(f"[Irembo ledger] violation not persisted: {exc}")
                    else:
                        event["ref_code"] = "IRM-DEMO"
                    self.state["last_violation"] = {
                        "plate": event.get("plate"),
                        "ref_code": event.get("ref_code"),
                        "node_index": idx,
                        "junction_name": event.get("junction_name"),
                        "stolen": bool(event.get("watchlist_match")),
                    }
                self._record(event)
                if event.get("watchlist_match"):
                    self._record(format_alert(event))

        return {"ok": True}

    @staticmethod
    def _green_value(event: dict) -> int:
        """Accept every green-time alias our camera / gateway may send."""
        for key in ("green_seconds", "green_time", "duration"):
            if event.get(key) is not None:
                return int(event[key])
        return 30

    def status_payload(self) -> dict:
        """FastAPI-compatible /api/status contract, derived from live state."""
        with self.lock:
            events = list(self.state["events"])
            signals = dict(self.state["signals"])
            units = dict(self.state["units"])
            stats = dict(self.state["stats"])
            telemetry = dict(self.telemetry)
            last_siren = self.last_siren
            corridor = self.state["corridor"]
            hospital = self.state["hospital"]
            er_gate = self.state["er_gate"]
            nodes = list(self.state["nodes"])
            amb_idx = self.state["amb_idx"]
            amb_id = self.state["amb_id"]
            speed = self.state["speed"]
            rain_mode = bool(self.state["rain_mode"])
            solar_pct = self.state["solar_pct"]
            aqi = self.state["aqi"]
            time_saved_min = self.state["time_saved_min"]
            er_sync = self.state.get("er_sync")
            ussd = self.state.get("ussd")
            verification = list(self.state.get("verification") or [])
            last_violation = self.state.get("last_violation")

        density_events = [e for e in events if e.get("type") == "density"]
        latest = density_events[0] if density_events else {}
        vehicles = dict(latest.get("vehicles") or
                        {"moto": 12, "car": 4, "bus": 1, "truck": 0})
        pcu = float(latest.get("density", stats.get("peak_density", 10.0)) or 10.0)
        green_seconds = self._green_value(latest)

        active = next((s for s in signals.values() if s.get("state") == "GREEN_WAVE"), None)
        if active:
            mode = "EMERGENCY"
        elif time.time() - last_siren < 20:
            mode = "SIREN_BACKUP"
        else:
            mode = "NORMAL"

        if active:
            active_node = active.get("name", nodes[0]["name"] if nodes else "Kigali CBD")
        else:
            active_node = nodes[0]["name"] if nodes else "Kigali CBD"

        info = corridor_info(corridor)
        triage = triage_rows(units, nodes)
        selected = triage[0] if triage else None
        amb = units.get(selected["id"], {}) if selected else {}
        if selected:
            amb_id = selected["id"]
        best_index = selected["node_index"] if selected else amb_idx
        eco = co2_saved(stats.get("green_waves", 0), pcu, stats.get("density_samples", 0))
        eta = selected["eta_min"] if selected else eta_minutes(best_index, len(nodes))
        route = " → ".join(node["name"] for node in nodes)
        critical_unit = bool(selected and (
            selected.get("severity") == "critical" or int(selected.get("priority") or 0) >= 3
        ))
        patient_priority = "P1 Trauma" if critical_unit else "P2 Urgent"
        active_node_record = next(
            (node for node in nodes if node.get("name") == active_node),
            nodes[0] if nodes else {},
        )
        green_wave_active = bool(active)
        er_countdown_seconds = max(0, int(eta) * 60)

        def format_log(event: dict) -> dict:
            stamp = datetime.fromtimestamp(float(event.get("ts") or time.time()))
            tag_map = {
                "unit": "UNIT", "green_wave": "LORA V2X", "violation": "ANPR ALERT",
                "density": "DENSITY", "siren": "AUDIO AI", "telemetry": "LORA MESH",
                "voice_alert": "VOICE AI", "signal_release": "SYSTEM", "command": "SYSTEM",
                "hospital_sync": "ER 912", "ussd": "USSD *801#", "corridor_switch": "CORRIDOR",
                "road_hazard": "RTDA/RNP", "verification": "IREMbo", "appeal": "APPEAL",
                "rain_mode": "WEATHER AI",
            }
            etype = event.get("type", "system")
            tag = tag_map.get(etype, etype.upper())
            if etype == "violation" and event.get("kind") == "stolen_plate":
                tag = "STOLEN PLATE"
            elif etype == "stolen_alert":
                tag = "STOLEN PLATE"
            if etype == "green_wave":
                msg = f"Packet 0x9A -> Green Wave locked ahead of {event.get('junction_name', 'Kigali CBD')}"
            elif etype == "violation":
                if event.get("kind") == "stolen_plate":
                    msg = (f"STOLEN WATCHLIST HIT · Plate [{event.get('plate', '?')}] "
                           f"near {event.get('junction_name', 'Kigali CBD')} → RNP Dispatch")
                else:
                    ref = event.get("ref_code")
                    suffix = f" · Verify {ref} on /verify" if ref else ""
                    msg = (f"{event.get('message', 'Lane obstruction')} Plate [{event.get('plate', '?')}] "
                           f"sent to RNP Dispatch{suffix}")
            elif etype == "stolen_alert":
                msg = event.get("message", "Stolen plate alert sent to RNP Dispatch")
            elif etype == "density":
                name = event.get("junction_name") or next(
                    (j["name"] for j in JUNCTIONS if j["id"] == event.get("junction")),
                    "Kigali CBD",
                )
                msg = (f"PCU {float(event.get('density', 0)):.1f} -> {name} allocated "
                       f"{self._green_value(event)}s Green ({event.get('command', 'NORMAL')})")
            elif etype == "siren":
                msg = event.get("message", "Emergency siren verified -> Failover Green Wave active")
            elif etype == "telemetry":
                msg = f"LoRa RSSI {event.get('lora_rssi', telemetry.get('lora_rssi'))} · mesh healthy"
            elif etype == "voice_alert":
                msg = event.get("text", "Ubutumwa bw'ijwi kuri Polisi")
            else:
                msg = event.get("message", etype.replace("_", " "))
            return {"time": stamp.strftime("%I:%M:%S %p"), "tag": tag, "msg": msg}

        return {
            "pcu": round(pcu, 1),
            "green_duration": 99 if active else green_seconds + (6 if rain_mode else 0),
            "green_waves": stats.get("green_waves", 0),
            "events": stats.get("violations", 0),
            "mode": mode,
            "green_wave_active": green_wave_active,
            "patient_priority": patient_priority,
            "er_countdown_seconds": er_countdown_seconds,
            "active_node": active_node,
            "active_lat": active_node_record.get("lat"),
            "active_lon": active_node_record.get("lon"),
            "corridor": corridor,
            "corridor_label": info["label"],
            "hospital_target": hospital,
            "er_gate": er_gate,
            "nodes": nodes,
            "er_sync": er_sync,
            "ussd": ussd,
            "verification": verification,
            "last_violation": last_violation,
            "amb_idx": best_index,
            "amb_id": amb_id,
            "speed": int(speed),
            "rain_mode": rain_mode,
            "solar_pct": solar_pct,
            "aqi": aqi,
            "time_saved_min": time_saved_min,
            "ambulance": {
                "id": amb_id,
                "speed": int(amb.get("speed", speed)),
                "route": route,
                "destination": hospital,
                "eta_min": eta,
                "node_index": best_index,
                "lat": amb.get("lat"),
                "lon": amb.get("lon"),
                "emergency": bool(amb.get("emergency", True)),
                "priority": selected["priority"] if selected else 2,
                "severity": selected["severity"] if selected else "critical",
            },
            "ambulances": triage,
            "selected_unit": selected["id"] if selected else None,
            "watchlist_hits": stats.get("watchlist_hits", 0),
            "co2": eco,
            "vehicles": vehicles,
            "lora_rssi": telemetry.get("lora_rssi", "-74 dBm (MESH OK)"),
            "siren_db": int(telemetry.get("siren_db", 42)),
            "siren_hz": int(telemetry.get("siren_hz", 620)),
            "logs": [format_log(e) for e in events[:25]],
            "brand": brand_payload(),
        }

    # ---- corridor / external channels ----------------------------------
    def _switch_corridor(self, code: str) -> None:
        code = str(code or "EAST").upper()
        if code not in CORRIDORS:
            code = "EAST"
        info = corridor_info(code)
        with self.lock:
            self.state["corridor"] = code
            self.state["corridor_label"] = info["label"]
            self.state["nodes"] = corridor_nodes(code)
            self.state["hospital"] = info["hospital"]
            self.state["er_gate"] = info["er_gate"]
            self.state["amb_idx"] = 0
            self.state["signals"] = {
                node["id"]: {
                    "id": node["id"], "j_id": node.get("j_id"),
                    "name": node["name"], "state": "NORMAL",
                    "green_seconds": 15, "green_until": 0.0,
                    "unit_id": None, "distance_m": None,
                }
                for node in self.state["nodes"]
            }
            self.state["er_sync"] = None
            self.state["ussd"] = None
        self._record({
            "type": "corridor_switch", "corridor": code,
            "message": f"Switched monitoring to {info['label']} → {info['hospital']}",
        })

    def _sync_er(self) -> dict:
        with self.lock:
            info = {
                "hospital": self.state["hospital"],
                "gate": self.state["er_gate"],
                "unit_id": self.state["amb_id"],
                "eta_min": eta_minutes(self.state["amb_idx"], len(self.state["nodes"])),
            }
        notification = build_notification(info)
        result = notify_er(notification)
        with self.lock:
            self.state["er_sync"] = {
                **notification,
                "sent": bool(result.get("sent")),
                "transport": result.get("reason") or "SAMU / 912 webhook",
                "ts": round(time.time(), 3),
            }
        self._record({
            "type": "hospital_sync", **notification, "sent": bool(result.get("sent")),
        })
        return self.state["er_sync"]

    def _lock_green_wave(self, source: str = "api") -> None:
        with self.lock:
            nodes = self.state["nodes"]
            idx = min(self.state["amb_idx"], max(len(nodes) - 1, 0))
            node = nodes[idx] if nodes else {
                "id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619,
            }
            sig = self.state["signals"].get(node["id"])
            if sig:
                sig.update({
                    "state": "GREEN_WAVE", "green_seconds": 999,
                    "green_until": time.time() + 8.0,
                    "unit_id": self.state["amb_id"], "distance_m": 120,
                })
            self.state["time_saved_min"] += 6
        self._record({
            "type": "green_wave", "junction": node["id"],
            "junction_name": node["name"], "unit_id": self.state["amb_id"],
            "distance_m": 120, "lat": node.get("lat"), "lon": node.get("lon"),
            "source": source, "corridor": self.state["corridor"],
        })
        self._sync_er()

    def ussd(self, text: str | None = None, msisdn: str | None = None) -> dict:
        """Africa's Talking *801# USSD entry point (basic phone, zero internet)."""
        result = parse_ussd(text)
        if result.get("corridor"):
            self._switch_corridor(result["corridor"])
            with self.lock:
                if result.get("hospital"):
                    self.state["hospital"] = result["hospital"]
                if result.get("gate"):
                    self.state["er_gate"] = result["gate"]
            self._lock_green_wave(source="ussd")
            message = (f"USSD *801# from {msisdn or 'kabuhariwe'} → {result['label']} "
                       f"→ LoRa Green Wave + ER 912 notified")
        elif result.get("hazard"):
            message = "USSD *801*9# road hazard → RTDA + RNP Dispatch notified"
        elif result.get("cancelled"):
            message = "USSD *801# session cancelled"
        else:
            message = "USSD *801# menu served (basic phone, zero internet)"
        # Keep the session in state after any corridor switch clears transient layers.
        with self.lock:
            self.state["ussd"] = {**result, "msisdn": msisdn, "ts": round(time.time(), 3)}
        self._record({
            "type": "ussd", "text": text or "", "message": message,
            "response": result.get("response"), "msisdn": msisdn,
        })
        return {**result, "status": self.status_payload()}

    def trigger(self, action: str, payload: dict | None = None) -> dict:
        """FastAPI-compatible /api/trigger action handler."""
        payload = payload if isinstance(payload, dict) else {}
        requested = str(payload.get("corridor") or "").upper()
        if (action not in ("switch", "corridor") and requested in CORRIDORS
                and requested != self.state["corridor"]):
            self._switch_corridor(requested)
        node = self.state["nodes"][min(self.state["amb_idx"], len(self.state["nodes"]) - 1)]

        if action == "green_wave":
            self.apply({
                "type": "emergency_unit", "id": self.state["amb_id"],
                "lat": node["lat"], "lon": node["lon"], "speed": 78,
                "heading": 0, "emergency": True, "source": "api-trigger",
            })
            self._lock_green_wave(source="api")
        elif action in ("siren", "siren_backup"):
            self.apply({
                "type": "siren", "siren_db": 102, "siren_hz": 920,
                "junction": "J02",
                "message": "Emergency Siren (920Hz / 102dB) verified -> Failover Green Wave active",
            })
            self._lock_green_wave(source="siren")
        elif action in ("event", "obstruction", "anpr"):
            plate = (f"{random.choice(PLATE_PREFIXES)} {random.randint(100, 999)} "
                     f"{random.choice(PLATE_LETTERS)}")
            violation = {
                "type": "violation", "kind": "lane_obstruction", "plate": plate,
                "junction": node["id"], "junction_name": node["name"],
                "lat": node["lat"], "lon": node["lon"],
                "message": "Lane Obstruction caught during Green Wave",
                "officer_notified": "RNP Dispatch",
            }
            self.apply(violation)
            self.apply(format_alert(violation))
        elif action == "stolen_plate":
            watch_node = self.state["nodes"][min(2, len(self.state["nodes"]) - 1)]
            violation = {
                "type": "violation", "kind": "stolen_plate",
                "plate": random.choice(sorted(STOLEN_PLATES)),
                "junction": watch_node["id"], "junction_name": watch_node["name"],
                "lat": watch_node["lat"], "lon": watch_node["lon"],
                "message": "Stolen plate watchlist hit during Green Wave",
                "officer_notified": "RNP Dispatch",
            }
            self.apply(violation)
            self._record({
                "type": "stolen_alert", "action": action,
                "message": "RNP Dispatch notified — stolen vehicle watchlist hit",
            })
        elif action == "triage":
            self.apply({
                "type": "ambulance", "id": "AMB_02", "lat": -1.9392, "lon": 30.0648,
                "speed": 72, "heading": 35, "emergency": True,
                "priority": 3, "severity": "critical", "source": "api-trigger",
            })
            self._record({
                "type": "command", "action": action,
                "message": "Triage updated: AMB_02 (critical, priority 3) selected ahead of AMB_01",
            })
        elif action == "ussd":
            return self.ussd(payload.get("text"), payload.get("msisdn"))
        elif action in ("switch", "corridor"):
            self._switch_corridor(payload.get("corridor") or "EAST")
        elif action in ("rain", "rain_mode"):
            with self.lock:
                self.state["rain_mode"] = not self.state["rain_mode"]
                active = self.state["rain_mode"]
            self._record({
                "type": "rain_mode",
                "message": (f"Rain/Steep-Hill Safety Mode: "
                            f"{'ON (+6s braking buffer)' if active else 'OFF'}"),
            })
        elif action in ("hospital", "hospital_sync", "er_sync"):
            self._sync_er()
        elif action == "verify":
            records = (ledger.lookup(plate=payload.get("plate"), ref=payload.get("ref"))
                       if self.persist else demo_verification_records())
            with self.lock:
                self.state["verification"] = records
            self._record({
                "type": "verification",
                "message": f"Irembo verification returned {len(records)} record(s)",
            })
        elif action == "appeal":
            result = (ledger.add_appeal(
                str(payload.get("ref") or ""), str(payload.get("reason") or "")
            ) if self.persist else {"ok": False, "reason": "Demo mode: appeals are disabled."})
            self._record({"type": "appeal", "message": str(result)})
        elif action in ("reset", "normal"):
            with self.lock:
                for sig in self.state["signals"].values():
                    sig.update({
                        "state": "NORMAL",
                        "green_seconds": green_time(self.state["stats"]["peak_density"]),
                        "unit_id": None, "distance_m": None, "green_until": 0.0,
                    })
                self.state["units"].clear()
                self.state["rain_mode"] = False
                self.state["er_sync"] = None
                self.state["ussd"] = None
                self.state["last_violation"] = None
            self.last_siren = 0.0
            self.telemetry.update({"siren_db": 41, "siren_hz": 620})
            self._record({
                "type": "command", "action": "reset",
                "message": "Corridor restored to AI Dynamic PCU Traffic Mode",
            })
        else:
            self._record({
                "type": "command", "action": action,
                "message": "Unknown action ignored",
            })
        return self.status_payload()

    def tick(self) -> None:
        """Release expired green waves and drop stale units."""
        now = time.time()
        with self.lock:
            for sig in self.state["signals"].values():
                if sig["state"] == "GREEN_WAVE" and sig["green_until"] < now:
                    sig.update({
                        "state": "NORMAL",
                        "green_seconds": green_time(self.state["stats"]["peak_density"]),
                        "unit_id": None,
                        "distance_m": None,
                    })
                    self._record({
                        "type": "signal_release",
                        "junction": sig["id"],
                        "junction_name": sig["name"],
                    })
            stale = [uid for uid, u in self.state["units"].items() if now - u["ts"] > 30]
            for uid in stale:
                del self.state["units"][uid]
            advance = False
            if (any(s.get("state") == "GREEN_WAVE" for s in self.state["signals"].values())
                    and now - getattr(self, "_last_advance", 0.0) > 4.0):
                self._last_advance = now
                if self.state["amb_idx"] < len(self.state["nodes"]) - 1:
                    self.state["amb_idx"] += 1
                    self.state["time_saved_min"] += 3
                    advance = True
        if advance:
            self._sync_er()


# Corridor order: Kayonza Axis -> CHUK / King Faisal Hospital.
CORRIDOR_NODES = [
    {"id": "J05", "name": "Kayonza Axis", "lat": -1.9210, "lon": 30.0900},
    {"id": "J04", "name": "Gikomero", "lat": -1.9310, "lon": 30.0740},
    {"id": "J02", "name": "Kacyiru", "lat": -1.9380, "lon": 30.0660},
    {"id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619},
    {"id": "J03", "name": "Nyarugenge / CHUK", "lat": -1.9500, "lon": 30.0570},
]

PLATE_PREFIXES = ("RAD", "RAE", "RAF", "RAG", "RAK")
PLATE_LETTERS = ("A", "B", "C", "K")


def demo_verification_records() -> list[dict]:
    """Clearly labelled sample data for the anonymous public demo portal."""
    return [{
        "ref_code": "IRM-DEMO", "plate": "RAG 412 B",
        "corridor": "EAST", "location": "Kayonza Axis",
        "time_str": "PUBLIC DEMO — sample only",
        "offense": "Demo record — no real violation was filed",
        "fine_rwf": 0,
        "evidence": {
            "camera": "SIM-CAM", "ambulance_id": "AMB_02",
            "intersection": "Kayonza Axis", "snapshot_id": "SIM-EVD-0001",
        },
        "appeal": None,
    }]


# The public demo never touches the real evidence ledger.
HUB = Hub()
DEMO_HUB = Hub(persist=False)
PUBLIC_DEMO_ENABLED = os.environ.get("INZIRA_PUBLIC_DEMO", "1") == "1"
STOP = threading.Event()


class Handler(BaseHTTPRequestHandler):
    server_version = "INZIRA AI/0.1"

    def _respond(self, status: int, content_type: str, data: bytes,
                 cookies=(), extra=None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in ah.security_headers().items():
            self.send_header(key, value)
        for value in cookies:
            self.send_header("Set-Cookie", value)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def _json(self, payload: dict, status: int = 200, cookies=()) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._respond(status, "application/json; charset=utf-8", body, cookies)

    def _text(self, body: str, content_type: str = "text/plain; charset=utf-8",
              status: int = 200, cookies=()) -> None:
        self._respond(status, content_type, body.encode("utf-8"), cookies)

    def _error(self, status: int, message: str) -> None:
        self._json({"ok": False, "error": message}, status)

    def _csrf_cookies(self, ctx: dict) -> list[str]:
        if ctx["csrf_cookie"]:
            return []
        return [ah.cookie(ah.COOKIE_CSRF, ah.new_csrf(),
                          secure=ah.request_uses_tls(self.headers))]

    @staticmethod
    def _hub(demo: bool) -> Hub:
        return DEMO_HUB if demo else HUB

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        for key, value in ah.security_headers().items():
            self.send_header(key, value)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        from urllib.parse import parse_qs

        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        cookie_header = self.headers.get("Cookie")
        ctx = ah.context(cookie_header)
        secure = ah.request_uses_tls(self.headers)
        cookies = self._csrf_cookies(ctx)
        demo = ctx["demo"]

        if path == "/demo":
            if not PUBLIC_DEMO_ENABLED:
                return self._error(404, "Public demo is disabled on this server.")
            cookies.append(ah.cookie(ah.COOKIE_DEMO, "1", max_age=86400, secure=secure))
            return self._respond(302, "text/plain; charset=utf-8", b"", cookies,
                                 {"Location": "/"})
        if path == "/logout":
            auth.logout(ctx["jar"].get(ah.COOKIE_SESSION))
            cookies.append(ah.cookie(ah.COOKIE_SESSION, "", max_age=0,
                                     httponly=True, secure=secure))
            return self._respond(302, "text/plain; charset=utf-8", b"", cookies,
                                 {"Location": "/login"})

        if (PUBLIC_DEMO_ENABLED and not ctx["user"] and query.get("demo") == ["1"]
                and path in ("/", "/index.html", "/hospital", "/driver", "/verify")):
            demo = True
            cookies.append(ah.cookie(ah.COOKIE_DEMO, "1", max_age=86400, secure=secure))

        if path == "/api/health":
            return self._json({
                "ok": True, "name": "INZIRA AI", "login_required": True,
                "public_demo": PUBLIC_DEMO_ENABLED,
            }, cookies=cookies)
        if path == "/api/brand":
            return self._json(brand_payload(), cookies=cookies)
        if path == "/api/corridors":
            return self._json(CORRIDORS, cookies=cookies)
        if path == "/api/config":
            return self._json(ah.client_config(), cookies=cookies)
        if path == "/api/auth/me":
            user = ctx["user"]
            public = None
            if user:
                public = {key: user[key] for key in (
                    "id", "full_name", "email", "phone", "role", "created_at", "last_login"
                )}
            return self._json({
                "authenticated": bool(user), "user": public, "demo": demo,
                "csrf": user["csrf"] if user else ctx["csrf_cookie"],
                "roles": list(auth.ROLES),
            }, cookies=cookies)

        if path in ("/api/state", "/api/status", "/api/stream"):
            permission = {
                "/api/state": "state.read", "/api/status": "status.read",
                "/api/stream": "stream.read",
            }[path]
            _, use_demo, error, message = ah.can_read(cookie_header, permission)
            if error:
                return self._error(error, message)
            hub = self._hub(use_demo or demo)
            if path == "/api/state":
                return self._json(hub.snapshot(), cookies=cookies)
            if path == "/api/status":
                payload = hub.status_payload()
                payload["demo_mode"] = bool(use_demo or demo)
                return self._json(payload, cookies=cookies)
            return self._stream(hub, cookies)

        if path == "/api/verify":
            _, use_demo, error, message = ah.can_read(cookie_header, "verify.lookup")
            if error:
                return self._error(error, message)
            records = (demo_verification_records() if (use_demo or demo) else ledger.lookup(
                plate=(query.get("plate") or [None])[0],
                ref=(query.get("ref") or [None])[0],
            ))
            return self._json({"records": records, "demo": bool(use_demo or demo)},
                              cookies=cookies)
        if path == "/api/export_rnp":
            _, use_demo, error, message = ah.can_read(cookie_header, "export.rnp")
            if error:
                return self._error(error, message)
            if use_demo or demo:
                return self._error(403, "Public demo is read-only — CSV export disabled.")
            return self._text(ledger.export_csv(), "text/csv; charset=utf-8",
                              cookies=cookies)
        if path == "/api/auth/users":
            _, _, error, message = ah.can_read(cookie_header, "account.admin")
            if error:
                return self._error(error, message)
            return self._json({"users": auth.list_users()}, cookies=cookies)

        static_files = {
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/common.js": ("common.js", "text/javascript; charset=utf-8"),
            "/auth.js": ("auth.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/vendor/leaflet.js": ("vendor/leaflet.js", "text/javascript; charset=utf-8"),
            "/vendor/leaflet.css": ("vendor/leaflet.css", "text/css; charset=utf-8"),
            "/vendor/rwanda.geo.json": ("vendor/rwanda.geo.json", "application/json; charset=utf-8"),
            "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8"),
            "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
            "/icon.svg": ("icon.svg", "image/svg+xml"),
        }
        if path in static_files:
            filename, mime = static_files[path]
            filepath = os.path.realpath(os.path.join(WEB_DIR, filename))
            if os.path.commonpath([os.path.realpath(WEB_DIR), filepath]) != os.path.realpath(WEB_DIR):
                return self._error(404, "not found")
            if not os.path.isfile(filepath):
                return self._error(404, "missing file")
            with open(filepath, "rb") as fh:
                return self._respond(200, mime, fh.read(), cookies)

        page_files = {
            "/": ("index.html", "dashboard.read"),
            "/index.html": ("index.html", "dashboard.read"),
            "/verify": ("verify.html", "verify.read"),
            "/verify.html": ("verify.html", "verify.read"),
            "/hospital": ("hospital.html", "hospital.read"),
            "/hospital.html": ("hospital.html", "hospital.read"),
            "/driver": ("driver.html", "driver.read"),
            "/driver.html": ("driver.html", "driver.read"),
            "/login": ("login.html", None),
            "/register": ("register.html", None),
            "/forgot": ("forgot.html", None),
            "/reset": ("reset.html", None),
            "/account": ("account.html", "account.read"),
        }
        entry = page_files.get(path)
        if not entry:
            return self._error(404, "not found")
        filename, permission = entry
        if permission is None and ah.is_auth_page(path):
            user = ah.context(cookie_header)["user"]
            if user:
                # Already signed in: send them to their own area, not a login form.
                target = ah.landing_path(user, (query.get("next") or [None])[0])
                return self._respond(
                    302, "text/plain; charset=utf-8", b"", cookies,
                    {"Location": target},
                )
        if permission:
            _, _, error, message = ah.can_read(cookie_header, permission)
            if error:
                return self._respond(
                    302, "text/plain; charset=utf-8", b"", cookies,
                    {"Location": "/login?next=" + path},
                )
        filepath = os.path.realpath(os.path.join(WEB_DIR, filename))
        if os.path.commonpath([os.path.realpath(WEB_DIR), filepath]) != os.path.realpath(WEB_DIR):
            return self._error(404, "not found")
        if not os.path.isfile(filepath):
            return self._error(404, "missing file")
        if filename == "index.html":
            body = dashboard_html(WEB_DIR).encode("utf-8")
        else:
            with open(filepath, "rb") as fh:
                body = fh.read()
        return self._respond(200, "text/html; charset=utf-8", body, cookies)

    def _stream(self, hub: Hub, cookies=()) -> None:
        q = hub.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Connection", "keep-alive")
        for key, value in ah.security_headers().items():
            if key != "Cache-Control":
                self.send_header(key, value)
        self.send_header("Cache-Control", "no-cache")
        for value in cookies:
            self.send_header("Set-Cookie", value)
        self.end_headers()
        try:
            snap = json.dumps({"type": "snapshot", "state": hub.snapshot()}, ensure_ascii=False)
            self.wfile.write(f"data: {snap}\n\n".encode("utf-8"))
            self.wfile.flush()
            while not STOP.is_set():
                try:
                    event = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    continue
                payload = json.dumps(event, ensure_ascii=False)
                self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            hub.unsubscribe(q)
            self.close_connection = True

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        cookie_header = self.headers.get("Cookie")
        ctx = ah.context(cookie_header)
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length > 65536:
            return self._error(413, "Request body too large.")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return self._error(400, "invalid JSON")
        if not isinstance(payload, dict):
            return self._error(400, "JSON object required")
        csrf_header = self.headers.get(ah.CSRF_HEADER)
        secure = ah.request_uses_tls(self.headers)
        ip = self.client_address[0] if self.client_address else ""

        # ---- Public account endpoints (double-submit CSRF still required) ----
        if path == "/api/auth/register":
            ok, error, message = ah.can_auth_public(cookie_header, csrf_header)
            if error:
                return self._error(error, message)
            limited, message = ah.rate_limit("register:" + ip, max_attempts=8)
            if not limited:
                return self._error(429, message)
            result = auth.register(payload.get("full_name"), payload.get("email"),
                                   payload.get("phone"), payload.get("password"),
                                   payload.get("confirm"))
            return self._json(result, 200 if result["ok"] else 400)
        if path == "/api/auth/login":
            ok, error, message = ah.can_auth_public(cookie_header, csrf_header)
            if error:
                return self._error(error, message)
            result = auth.login(payload.get("email"), payload.get("password"), ip)
            if not result["ok"]:
                return self._json(result, 429 if result.get("locked") else 401)
            cookies = [
                ah.cookie(ah.COOKIE_SESSION, result["token"],
                          max_age=auth.SESSION_TTL_S, httponly=True, secure=secure),
                ah.cookie(ah.COOKIE_CSRF, result["csrf"], secure=secure),
                ah.cookie(ah.COOKIE_DEMO, "", max_age=0, secure=secure),
            ]
            return self._json({
                "ok": True, "user": result["user"], "csrf": result["csrf"],
            }, cookies=cookies)
        if path == "/api/auth/forgot":
            ok, error, message = ah.can_auth_public(cookie_header, csrf_header)
            if error:
                return self._error(error, message)
            limited, message = ah.rate_limit("forgot:" + ip, max_attempts=6)
            if not limited:
                return self._error(429, message)
            return self._json(auth.create_reset(payload.get("email")))
        if path == "/api/auth/reset":
            ok, error, message = ah.can_auth_public(cookie_header, csrf_header)
            if error:
                return self._error(error, message)
            limited, message = ah.rate_limit("reset:" + ip, max_attempts=6)
            if not limited:
                return self._error(429, message)
            result = auth.reset_password(payload.get("token"), payload.get("password"),
                                         payload.get("confirm"))
            return self._json(result, 200 if result["ok"] else 400)

        # ---- Signed-in account management ----
        if path == "/api/auth/logout":
            user, error, message = ah.can_write(cookie_header, csrf_header, "account.write")
            if error:
                return self._error(error, message)
            auth.logout(ctx["jar"].get(ah.COOKIE_SESSION))
            return self._json({"ok": True, "message": "Signed out."}, cookies=[
                ah.cookie(ah.COOKIE_SESSION, "", max_age=0, httponly=True, secure=secure),
            ])
        if path == "/api/auth/profile":
            user, error, message = ah.can_write(cookie_header, csrf_header, "account.write")
            if error:
                return self._error(error, message)
            result = auth.update_profile(user["id"], payload.get("full_name"),
                                         payload.get("phone"))
            return self._json(result, 200 if result["ok"] else 400)
        if path == "/api/auth/password":
            user, error, message = ah.can_write(cookie_header, csrf_header, "account.write")
            if error:
                return self._error(error, message)
            result = auth.change_password(user["id"], payload.get("old_password"),
                                          payload.get("new_password"),
                                          payload.get("confirm"))
            return self._json(result, 200 if result["ok"] else 400)
        if path == "/api/auth/role":
            user, error, message = ah.can_write(cookie_header, csrf_header, "account.admin")
            if error:
                return self._error(error, message)
            result = auth.set_role(user, payload.get("user_id"), payload.get("role"))
            return self._json(result, 200 if result["ok"] else 400)

        # ---- Device telemetry: GPS units authenticate with a shared token,
        # not a browser session, so they work from firmware / mobile data. ----
        if path == "/api/gps":
            if not ah.gps_token_ok(payload.get("token")):
                return self._error(401, "Invalid or missing GPS token.")
            limited, message = ah.rate_limit("gps:" + ip, max_attempts=120, window_s=60)
            if not limited:
                return self._error(429, message)
            try:
                lat = float(payload.get("lat"))
                lon = float(payload.get("lon"))
            except (TypeError, ValueError):
                return self._error(400, "lat and lon must be numbers")
            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                return self._error(400, "lat/lon outside valid range")
            emergency = str(payload.get("emergency", "")).lower() in (
                "1", "true", "yes", "on"
            )
            event = {
                "type": "emergency_unit" if emergency else "unit",
                "id": str(payload.get("id") or "AMB_01")[:40],
                "lat": lat, "lon": lon,
                "speed": float(payload.get("speed") or 0),
                "heading": float(payload.get("heading") or 0),
                "emergency": emergency,
                "source": "gps",
            }
            for key in ("priority", "severity"):
                if key in payload:
                    event[key] = payload[key]
            try:
                result = HUB.apply(event)
                return self._json({"ok": True, "unit": event["id"], "result": result})
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))

        # ---- Real traffic-data feed (PCU counts from cameras / sensors). ----
        if path == "/api/traffic":
            if not ah.traffic_token_ok(payload.get("token")):
                return self._error(401, "Invalid or missing traffic-data token.")
            limited, message = ah.rate_limit("traffic:" + ip, max_attempts=120, window_s=60)
            if not limited:
                return self._error(429, message)
            try:
                density = float(payload.get("density"))
            except (TypeError, ValueError):
                return self._error(400, "density must be a number")
            if not (0.0 <= density <= 200.0):
                return self._error(400, "density outside valid range 0..200")
            event = {
                "type": "density",
                "junction": str(payload.get("junction") or "J01")[:20],
                "density": density,
                "source": "traffic-feed",
            }
            try:
                return self._json({"ok": True, "result": HUB.apply(event)})
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))

        # ---- Live system endpoints: demo is read-only, roles enforced ----
        if ctx["demo"]:
            return self._error(403, "Public Demo Mode is read-only — simulation only.")
        if path == "/api/trigger":
            action = str(payload.get("action") or "")
            normalized = {
                "corridor": "switch", "rain_mode": "rain",
                "hospital_sync": "er_sync", "vehicle": "event",
            }.get(action, action)
            permission = {
                "event": "event.write", "ussd": "ussd.write",
                "appeal": "appeal.write", "verify": "verify.lookup",
            }.get(normalized, "trigger." + normalized)
        else:
            permission = {
                "/api/event": "event.write", "/api/ussd": "ussd.write",
                "/api/appeal": "appeal.write",
            }.get(path)
        if permission is None:
            return self._error(404, "not found")
        user, error, message = ah.can_write(cookie_header, csrf_header, permission)
        if error:
            return self._error(error, message)
        if path == "/api/event":
            try:
                return self._json(HUB.apply(payload))
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
        if path == "/api/ussd":
            return self._json(HUB.ussd(payload.get("text"), payload.get("msisdn")))
        if path == "/api/appeal":
            return self._json(ledger.add_appeal(
                str(payload.get("ref") or ""), str(payload.get("reason") or "")
            ))
        if path == "/api/trigger":
            return self._json(HUB.trigger(str(payload.get("action") or ""), payload))
        return self._error(404, "not found")

    def log_message(self, fmt: str, *args) -> None:
        if "/api/stream" not in self.path:
            print(f"[HTTP] {fmt % args}")


def maintenance_loop(hub: Hub | None = None) -> None:
    target = hub or HUB
    while not STOP.is_set():
        target.tick()
        STOP.wait(1.0)


def udp_loop(port: int) -> None:
    """Receive LoRa-gateway packets: {"id":..., "lat":..., "lon":..., ...}."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.settimeout(1.0)
    print(f"[LoRa gateway] listening on UDP {port}")
    try:
        while not STOP.is_set():
            try:
                data, _ = sock.recvfrom(4096)
            except socket.timeout:
                continue
            try:
                packet = json.loads(data.decode("utf-8"))
                packet.setdefault("type", "emergency_unit" if packet.get("emergency") else "unit")
                HUB.apply(packet)
            except (ValueError, UnicodeDecodeError, TypeError) as exc:
                print(f"[LoRa gateway] bad packet ignored: {exc}")
    finally:
        sock.close()


KIGALI_WAYPOINTS = [
    (-1.9530, 30.0470), (-1.9500, 30.0520), (-1.9441, 30.0619),
    (-1.9400, 30.0650), (-1.9380, 30.0660), (-1.9310, 30.0740),
]


def corridor_waypoints(hub: Hub | None = None) -> list[tuple[float, float]]:
    """Current corridor in travel order, so the simulator follows switching."""
    nodes = (hub or HUB).snapshot().get("nodes") or []
    points = []
    for node in nodes:
        try:
            points.append((float(node["lat"]), float(node["lon"])))
        except (KeyError, TypeError, ValueError):
            continue
    return points or KIGALI_WAYPOINTS


def _interpolate(a, b, fraction):
    return (a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction)


def simulator_loop(hub: Hub | None = None) -> None:
    """Fake ambulance so the whole system can be demoed without hardware."""
    from core import bearing_deg, distance_m

    target = hub or HUB
    index = 0
    progress = 0.0
    counter = 0
    while not STOP.is_set():
        points = corridor_waypoints(target)
        if index >= len(points) - 1:
            index = 0
        a, b = points[index], points[(index + 1) % len(points)]
        segment_m = max(distance_m(*a, *b), 1.0)
        progress += 18.0 / segment_m  # ~65 km/h
        if progress >= 1.0:
            progress = 0.0
            index = (index + 1) % len(points)
        nodes = target.snapshot().get("nodes") or []
        node = nodes[min(index, len(nodes) - 1)] if nodes else {
            "id": "J01", "name": "Kigali CBD", "lat": a[0], "lon": a[1],
        }
        lat, lon = _interpolate(a, b, progress)
        heading = bearing_deg(lat, lon, b[0], b[1])
        target.apply({
            "type": "emergency_unit", "id": "AMB_01", "lat": round(lat, 6),
            "lon": round(lon, 6), "speed": 65, "heading": round(heading, 1),
            "emergency": True, "source": "simulator",
        })
        # Second, higher-priority ambulance — demonstrates multi-unit triage.
        p2 = (progress + 0.38) % 1.0
        lat2, lon2 = _interpolate(a, b, p2)
        if counter % 7 == 0:
            target.apply({
                "type": "ambulance", "id": "AMB_02", "lat": round(lat2, 6),
                "lon": round(lon2, 6), "speed": 72, "heading": round(heading, 1),
                "emergency": True, "priority": 3, "severity": "critical",
                "source": "simulator-triage",
            })
        counter += 1
        if counter % 3 == 0:
            target.apply({
                "type": "telemetry",
                "lora_rssi": f"{random.randint(-84, -66)} dBm (MESH OK)",
                "siren_db": random.randint(38, 48),
                "siren_hz": random.randint(580, 760),
            })
        if counter % 5 == 0:
            density = 4 + counter % 9
            vehicles = {
                "moto": 6 + counter % 13,
                "car": 2 + counter % 7,
                "bus": counter % 4,
                "truck": counter % 3,
            }
            seconds = green_time(density)
            target.apply({
                "type": "density", "junction": node["id"],
                "junction_name": node["name"], "density": density,
                "vehicles": vehicles, "command": "NORMAL", "action": "density-based timing",
                "green_seconds": seconds, "green_time": seconds, "duration": seconds,
            })
        # Keep the showcase counter small: the public demo hub never invents
        # violations, and the simulated hub adds them slowly so a manual ANPR
        # Alert produces a clearly visible +1.
        if target.persist:
            if counter % 61 == 0:
                plate = (f"{random.choice(PLATE_PREFIXES)} {random.randint(100, 999)} "
                         f"{random.choice(PLATE_LETTERS)}")
                target.apply({
                    "type": "violation", "kind": "lane_obstruction", "plate": plate,
                    "junction": node["id"], "junction_name": node["name"],
                    "lat": node["lat"], "lon": node["lon"],
                    "message": "Yanze gutanga inzira ya Ambulance / Lane obstruction",
                    "officer_notified": "RNP Dispatch",
                })
            if counter % 97 == 0:
                target.apply({
                    "type": "violation", "kind": "stolen_plate",
                    "plate": random.choice(sorted(STOLEN_PLATES)),
                    "junction": node["id"], "junction_name": node["name"],
                    "lat": node["lat"], "lon": node["lon"],
                    "message": "Stolen plate watchlist hit during Green Wave",
                    "officer_notified": "RNP Dispatch",
                })
        STOP.wait(1.0)


def main() -> None:
    parser = argparse.ArgumentParser(description="INZIRA AI live server")
    parser.add_argument("--host", default=os.environ.get("INZIRA_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("INZIRA_PORT", "8000")))
    parser.add_argument("--udp-port", type=int, default=5005)
    parser.add_argument("--no-udp", action="store_true")
    parser.add_argument("--simulate", action="store_true", help="run a fake ambulance")
    parser.add_argument("--no-public-demo", action="store_true",
                        help="disable the anonymous read-only /demo link")
    args = parser.parse_args()

    global PUBLIC_DEMO_ENABLED
    PUBLIC_DEMO_ENABLED = not args.no_public_demo and PUBLIC_DEMO_ENABLED

    threading.Thread(target=maintenance_loop, daemon=True).start()
    if not args.no_udp:
        threading.Thread(target=udp_loop, args=(args.udp_port,), daemon=True).start()
    if args.simulate:
        threading.Thread(target=simulator_loop, daemon=True).start()
    if PUBLIC_DEMO_ENABLED:
        # Public visitors get their own simulated hub and never write to the
        # real Irembo/RNP ledger or accept live hardware packets.
        threading.Thread(target=maintenance_loop, args=(DEMO_HUB,), daemon=True).start()
        threading.Thread(target=simulator_loop, args=(DEMO_HUB,), daemon=True).start()

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[INZIRA AI] dashboard: http://{args.host}:{args.port}  (sign in required)")
    if PUBLIC_DEMO_ENABLED:
        print(f"[INZIRA AI] public read-only demo: http://{args.host}:{args.port}/demo")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[INZIRA AI] stopping...")
    finally:
        STOP.set()
        httpd.server_close()


if __name__ == "__main__":
    main()
