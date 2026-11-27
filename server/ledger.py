"""SQLite audit ledger: INZIRA AI logs, RNP violations and Irembo-style lookup."""

from __future__ import annotations

import csv
import io
import json
import os
import random
import sqlite3
from contextlib import contextmanager
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.environ.get("INZIRA_DB_FILE", os.path.join(ROOT, "inzira_ai_national.db"))


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def _db():
    """Commit and always close, so repeated HTTP lookups do not leak handles."""
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with _db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                time_str TEXT, tag TEXT, msg TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                time_str TEXT, ref_code TEXT UNIQUE, plate TEXT,
                corridor TEXT, location TEXT, offense TEXT,
                fine_rwf INTEGER, evidence TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS appeals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ref_code TEXT, reason TEXT, time_str TEXT
            )
        """)


def add_log(tag: str, msg: str) -> None:
    stamp = datetime.now().strftime("%I:%M:%S %p")
    with _db() as conn:
        conn.execute("INSERT INTO logs (time_str, tag, msg) VALUES (?, ?, ?)", (stamp, tag, msg))


def _new_ref() -> str:
    return f"IRM-{random.randint(10000, 99999)}"


def record_violation(event: dict, corridor: str, nodes: list[dict], unit_id: str = "AMB_RW_01") -> str:
    """Persist one ANPR violation with a unique verification code + evidence."""
    plate = str(event.get("plate") or "?")
    idx = int(event.get("node_idx", 0) or 0)
    location = event.get("junction_name") or (nodes[idx]["name"] if nodes else "Kigali CBD")
    stolen = event.get("kind") == "stolen_plate" or bool(event.get("watchlist_match"))
    offense = ("STOLEN VEHICLE WATCHLIST HIT" if stolen
               else event.get("message") or "Blocking Emergency Green Wave")
    fine = 0 if stolen else 25000
    evidence = {
        "camera": event.get("camera", "CAM_KG_01"),
        "ambulance_id": unit_id,
        "intersection": location,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "corridor": corridor,
        "snapshot_id": f"EVD-{random.randint(100000, 999999)}",
        "lora_rssi": event.get("lora_rssi", "-74 dBm (MESH OK)"),
    }
    with _db() as conn:
        for _ in range(10):
            ref = _new_ref()
            exists = conn.execute("SELECT 1 FROM violations WHERE ref_code=?", (ref,)).fetchone()
            if not exists:
                break
        conn.execute("""
            INSERT INTO violations
                (time_str, ref_code, plate, corridor, location, offense, fine_rwf, evidence)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ref, plate, corridor,
            location, offense, fine, json.dumps(evidence, ensure_ascii=False),
        ))
    add_log("SECURITY" if stolen else "ANPR RNP",
            f"[{plate}] ({ref}) {offense} at {location} -> RNP / Irembo ledger")
    return ref


def lookup(plate: str | None = None, ref: str | None = None) -> list[dict]:
    with _db() as conn:
        if ref:
            rows = conn.execute("SELECT * FROM violations WHERE ref_code=?", (ref,)).fetchall()
        elif plate:
            rows = conn.execute(
                "SELECT * FROM violations WHERE UPPER(plate)=UPPER(?) ORDER BY id DESC LIMIT 10",
                (" ".join(plate.split()),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM violations ORDER BY id DESC LIMIT 50").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["evidence"] = json.loads(item.get("evidence") or "{}")
            appealed = conn.execute(
                "SELECT reason, time_str FROM appeals WHERE ref_code=? ORDER BY id DESC LIMIT 1",
                (item["ref_code"],),
            ).fetchone()
            item["appeal"] = dict(appealed) if appealed else None
            result.append(item)
        return result


def add_appeal(ref: str, reason: str) -> dict:
    with _db() as conn:
        exists = conn.execute("SELECT 1 FROM violations WHERE ref_code=?", (ref,)).fetchone()
        if not exists:
            return {"ok": False, "reason": "Verification code not found"}
        conn.execute(
            "INSERT INTO appeals (ref_code, reason, time_str) VALUES (?, ?, ?)",
            (ref, reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
    add_log("APPEAL", f"Irembo appeal filed for {ref}: {reason[:70]}")
    return {"ok": True, "ref_code": ref, "status": "under review"}


def export_csv() -> str:
    with _db() as conn:
        rows = conn.execute("""
            SELECT time_str, ref_code, plate, corridor, location, offense, fine_rwf
            FROM violations ORDER BY id DESC
        """).fetchall()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Timestamp", "Irembo_Ref", "Plate_Number", "Corridor", "Intersection", "Offense", "Fine_RWF"])
    for row in rows:
        writer.writerow(list(row))
    return out.getvalue()


init_db()
