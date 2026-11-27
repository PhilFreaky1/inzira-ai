"""INZIRA AI accounts, sessions and role-based access control.

Dependency-free (stdlib only). User data lives in a separate SQLite file from
the evidence ledger so that account records and violation evidence are never
commingled.

Environment:
    INZIRA_USERS_DB      user database path (default inzira_ai_users.db)
    INZIRA_ADMIN_EMAIL   bootstrap admin email
    INZIRA_ADMIN_PASSWORD bootstrap admin password
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.environ.get("INZIRA_USERS_DB") or os.path.join(ROOT, "inzira_ai_users.db")

PBKDF2_ROUNDS = 210_000
SESSION_TTL_S = 12 * 60 * 60
RESET_TTL_S = 30 * 60
LOGIN_WINDOW_S = 300
LOGIN_MAX_ATTEMPTS = 5

ADMIN = "Admin"
TRAFFIC_OFFICER = "Traffic Officer"
HOSPITAL = "Hospital"
DRIVER = "Driver"
PUBLIC_USER = "Public User"
ROLES = (ADMIN, TRAFFIC_OFFICER, HOSPITAL, DRIVER, PUBLIC_USER)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_AUTH_LOCK = threading.Lock()
_LOGIN_ATTEMPTS: dict[tuple[str, str], list[float]] = {}

TRIGGER_ACTIONS = (
    "green_wave", "event", "anpr", "stolen_plate", "triage", "siren_backup",
    "switch", "ussd", "rain", "er_sync", "hospital", "verify", "appeal",
    "reset", "normal",
)

# Least privilege: every role sees only the surface it needs.
# TRAFFIC_OFFICER = RNP Traffic Police, DRIVER = Ambulance Driver,
# HOSPITAL = Hospital ER. The stored role strings never change.
PERMISSIONS: dict[str, set[str]] = {
    ADMIN: {"*"},
    TRAFFIC_OFFICER: {
        "dashboard.read", "verify.read", "status.read", "state.read",
        "stream.read", "corridors.read", "verify.lookup", "export.rnp",
        "event.write", "ussd.write", "appeal.write",
        "account.read", "account.write",
    },
    HOSPITAL: {
        "hospital.read", "status.read", "state.read", "stream.read",
        "corridors.read", "verify.lookup", "event.write",
        "account.read", "account.write",
    },
    DRIVER: {
        "driver.read", "status.read", "state.read", "stream.read",
        "corridors.read", "account.read", "account.write",
    },
    PUBLIC_USER: {
        "verify.read", "status.read", "state.read", "stream.read",
        "corridors.read", "verify.lookup", "appeal.write",
        "account.read", "account.write",
    },
}
for _role in (TRAFFIC_OFFICER, HOSPITAL):
    PERMISSIONS[_role].update("trigger." + action for action in TRIGGER_ACTIONS)
PERMISSIONS[HOSPITAL].difference_update({
    "trigger.event", "trigger.anpr", "trigger.stolen_plate", "trigger.switch",
    "trigger.ussd", "trigger.rain", "trigger.reset",
})
PERMISSIONS[PUBLIC_USER].add("trigger.verify")


@contextlib.contextmanager
def _db():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    """Create tables and, if configured, promote the bootstrap administrator."""
    with _db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_login TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                csrf TEXT NOT NULL,
                expires_at REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at REAL NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                user_id INTEGER,
                action TEXT NOT NULL,
                detail TEXT,
                ip TEXT
            )
        """)
    email = os.environ.get("INZIRA_ADMIN_EMAIL")
    password = os.environ.get("INZIRA_ADMIN_PASSWORD")
    if email and password:
        normalized = normalize_email(email)
        created = False
        with _db() as db:
            row = db.execute("SELECT id FROM users WHERE email=?", (normalized,)).fetchone()
            if not row:
                # Bootstrap ONCE. Never overwrite an existing admin password:
                # deployments restart often, and a reset would silently lock out
                # the real operator and invalidate their account history.
                salt = secrets.token_bytes(16).hex()
                digest = hash_password(password, salt)
                db.execute(
                    "INSERT INTO users(full_name,email,phone,password_hash,salt,role,created_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    ("INZIRA Administrator", normalized, None, digest, salt, ADMIN, _now()),
                )
                created = True
        if created:
            audit(None, "bootstrap_admin", normalized, "server")


def normalize_email(value: str) -> str:
    return str(value or "").strip().lower()


def normalize_phone(value: str) -> str | None:
    raw = re.sub(r"[\s\-().]", "", str(value or ""))
    if not raw:
        return None
    if raw.startswith("+250") and len(raw) == 13:
        return "+" + raw[1:]
    if raw.startswith("250") and len(raw) == 12:
        return "+" + raw
    if raw.startswith("0") and len(raw) == 10:
        return "+250" + raw[1:]
    return ""  # invalid, callers treat empty as error


def validate_password(password: str, confirm: str) -> str | None:
    password = str(password or "")
    if len(password) < 12 or len(password) > 128:
        return "Password must be 12-128 characters."
    if password != str(confirm or ""):
        return "Passwords do not match."
    if password.lower().strip() in ("password", "123456789012", "inziraai2026"):
        return "Choose a stronger password."
    return None


def hash_password(password: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", str(password).encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ROUNDS
    ).hex()


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    try:
        candidate = hash_password(password, salt_hex)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, str(stored_hash or ""))


def _public(row: sqlite3.Row | dict) -> dict:
    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "role": row["role"],
        "created_at": row["created_at"],
        "last_login": row["last_login"],
    }


def audit(user_id, action: str, detail: str = "", ip: str = "") -> None:
    with _db() as db:
        db.execute(
            "INSERT INTO audit(ts,user_id,action,detail,ip) VALUES(?,?,?,?,?)",
            (_now(), user_id, str(action), str(detail)[:300], str(ip)[:100]),
        )


def register(full_name, email, phone, password, confirm) -> dict:
    full_name = str(full_name or "").strip()
    email = normalize_email(email)
    phone_norm = normalize_phone(phone)
    if len(full_name) < 2 or len(full_name) > 80:
        return {"ok": False, "error": "Full name must be 2-80 characters."}
    if not EMAIL_RE.match(email):
        return {"ok": False, "error": "Enter a valid email address."}
    if phone_norm is None or phone_norm == "":
        return {"ok": False, "error": "Enter a valid Rwanda phone number, e.g. 0788000000."}
    problem = validate_password(password, confirm)
    if problem:
        return {"ok": False, "error": problem}
    salt = secrets.token_bytes(16).hex()
    try:
        with _db() as db:
            if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                return {"ok": False, "error": "That email is already registered."}
            if db.execute("SELECT 1 FROM users WHERE phone=?", (phone_norm,)).fetchone():
                return {"ok": False, "error": "That phone number is already registered."}
            cursor = db.execute(
                "INSERT INTO users(full_name,email,phone,password_hash,salt,role,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (full_name, email, phone_norm, hash_password(password, salt), salt,
                 PUBLIC_USER, _now()),
            )
            user_id = cursor.lastrowid
            row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    except sqlite3.Error as exc:
        return {"ok": False, "error": "Registration failed: %s" % exc}
    audit(user_id, "register", email, "")
    return {"ok": True, "user": _public(row), "message":
            "Account created. Admin can assign Traffic Officer, Hospital or Driver access."}


def login(email, password, ip="") -> dict:
    email = normalize_email(email)
    key = (str(ip or "")[:100], email)
    now = time.time()
    with _AUTH_LOCK:
        attempts = [t for t in _LOGIN_ATTEMPTS.get(key, []) if now - t < LOGIN_WINDOW_S]
        if len(attempts) >= LOGIN_MAX_ATTEMPTS:
            return {"ok": False, "error": "Too many attempts. Try again in 5 minutes.",
                    "locked": True}
        _LOGIN_ATTEMPTS[key] = attempts + [now]

    with _db() as db:
        row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not row or not verify_password(password, row["password_hash"], row["salt"]):
        audit(row["id"] if row else None, "login_failed", email, ip)
        return {"ok": False, "error": "Invalid email or password."}

    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    with _db() as db:
        db.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
        db.execute(
            "INSERT INTO sessions(token,user_id,csrf,expires_at,created_at) VALUES(?,?,?,?,?)",
            (token, row["id"], csrf, now + SESSION_TTL_S, _now()),
        )
        db.execute("UPDATE users SET last_login=? WHERE id=?", (_now(), row["id"]))
    with _AUTH_LOCK:
        _LOGIN_ATTEMPTS.pop(key, None)
    audit(row["id"], "login", email, ip)
    return {"ok": True, "token": token, "csrf": csrf, "user": _public(row)}


def session(token: str | None) -> dict | None:
    if not token:
        return None
    now = time.time()
    with _db() as db:
        row = db.execute(
            "SELECT s.token,s.csrf,s.expires_at,u.* FROM sessions s "
            "JOIN users u ON u.id=s.user_id WHERE s.token=?",
            (token,),
        ).fetchone()
        if not row:
            return None
        if float(row["expires_at"]) < now:
            db.execute("DELETE FROM sessions WHERE token=?", (token,))
            return None
    data = _public(row)
    data.update({"token": row["token"], "csrf": row["csrf"]})
    return data


def logout(token: str | None) -> None:
    if not token:
        return
    with _db() as db:
        db.execute("DELETE FROM sessions WHERE token=?", (token,))
    audit(None, "logout", "", "")


def create_reset(email) -> dict:
    email = normalize_email(email)
    with _db() as db:
        row = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if not row:
            return {"ok": True, "message": "If that email exists, a reset link was created."}
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO password_resets(token,user_id,expires_at,created_at) VALUES(?,?,?,?)",
            (token, row["id"], time.time() + RESET_TTL_S, _now()),
        )
    audit(row["id"], "password_reset_request", email, "")
    return {
        "ok": True,
        "message": "Reset token created. Delivery needs SMTP/API credentials.",
        "demo_token": token,
    }


def reset_password(token, password, confirm) -> dict:
    problem = validate_password(password, confirm)
    if problem:
        return {"ok": False, "error": problem}
    now = time.time()
    with _db() as db:
        row = db.execute(
            "SELECT * FROM password_resets WHERE token=? AND used=0", (str(token or ""),)
        ).fetchone()
        if not row or float(row["expires_at"]) < now:
            return {"ok": False, "error": "Reset link is invalid or expired."}
        salt = secrets.token_bytes(16).hex()
        db.execute(
            "UPDATE users SET password_hash=?,salt=? WHERE id=?",
            (hash_password(password, salt), salt, row["user_id"]),
        )
        db.execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
        db.execute("DELETE FROM sessions WHERE user_id=?", (row["user_id"],))
    audit(row["user_id"], "password_reset", "completed", "")
    return {"ok": True, "message": "Password updated. Please sign in again."}


def update_profile(user_id, full_name, phone) -> dict:
    full_name = str(full_name or "").strip()
    phone_norm = normalize_phone(phone)
    if len(full_name) < 2 or len(full_name) > 80:
        return {"ok": False, "error": "Full name must be 2-80 characters."}
    if phone_norm is None or phone_norm == "":
        return {"ok": False, "error": "Enter a valid Rwanda phone number."}
    with _db() as db:
        duplicate = db.execute(
            "SELECT 1 FROM users WHERE phone=? AND id<>?", (phone_norm, user_id)
        ).fetchone()
        if duplicate:
            return {"ok": False, "error": "That phone number is already registered."}
        db.execute(
            "UPDATE users SET full_name=?,phone=? WHERE id=?",
            (full_name, phone_norm, user_id),
        )
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    audit(user_id, "profile_update", full_name, "")
    return {"ok": True, "user": _public(row)}


def change_password(user_id, old_password, new_password, confirm) -> dict:
    with _db() as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not verify_password(old_password, row["password_hash"], row["salt"]):
        return {"ok": False, "error": "Current password is incorrect."}
    problem = validate_password(new_password, confirm)
    if problem:
        return {"ok": False, "error": problem}
    salt = secrets.token_bytes(16).hex()
    with _db() as db:
        db.execute(
            "UPDATE users SET password_hash=?,salt=? WHERE id=?",
            (hash_password(new_password, salt), salt, user_id),
        )
        db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    audit(user_id, "password_change", "completed", "")
    return {"ok": True, "message": "Password changed. Please sign in again."}


def list_users() -> list[dict]:
    with _db() as db:
        rows = db.execute("SELECT * FROM users ORDER BY id").fetchall()
    return [_public(row) for row in rows]


def set_role(actor, user_id, role) -> dict:
    if not actor or actor.get("role") != ADMIN:
        return {"ok": False, "error": "Only Admin can assign roles."}
    if role not in ROLES:
        return {"ok": False, "error": "Unknown role."}
    try:
        with _db() as db:
            db.execute("UPDATE users SET role=? WHERE id=?", (role, int(user_id)))
            row = db.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
    except (ValueError, TypeError, sqlite3.Error) as exc:
        return {"ok": False, "error": "Role update failed: %s" % exc}
    if not row:
        return {"ok": False, "error": "User not found."}
    # Changing a role invalidates existing sessions so permissions refresh.
    with _db() as db:
        db.execute("DELETE FROM sessions WHERE user_id=?", (int(user_id),))
    audit(actor.get("id"), "role_assign", "%s -> %s" % (row["email"], role), "")
    return {"ok": True, "user": _public(row)}


def role_can(user, permission: str) -> bool:
    if not user:
        return False
    role = user.get("role")
    allowed = PERMISSIONS.get(role, set())
    return "*" in allowed or permission in allowed


def ensure_admin(full_name, email, phone, password) -> dict:
    """Create or promote one administrator (used by the CLI bootstrap)."""
    registered = register(full_name, email, phone, password, password)
    if not registered["ok"] and "already registered" not in registered.get("error", ""):
        return registered
    with _db() as db:
        row = db.execute("SELECT id FROM users WHERE email=?", (normalize_email(email),)).fetchone()
    if not row:
        return {"ok": False, "error": "Administrator account could not be found."}
    return set_role({"id": None, "role": ADMIN}, row["id"], ADMIN)


def _cli() -> None:
    """Operator tools for the first Admin and later role assignment.

        py -3 server/auth.py create-admin "Name" admin@example.com 0788000000 "Password123!"
        py -3 server/auth.py list
        py -3 server/auth.py set-role 2 "Traffic Officer"
    """
    import argparse

    parser = argparse.ArgumentParser(description="INZIRA AI account management")
    sub = parser.add_subparsers(dest="command", required=True)
    admin_p = sub.add_parser("create-admin", help="create or promote an Admin")
    admin_p.add_argument("full_name")
    admin_p.add_argument("email")
    admin_p.add_argument("phone")
    admin_p.add_argument("password")
    sub.add_parser("list", help="list accounts and roles")
    role_p = sub.add_parser("set-role", help="assign a role to a user id")
    role_p.add_argument("user_id", type=int)
    role_p.add_argument("role", choices=ROLES)
    args = parser.parse_args()

    if args.command == "create-admin":
        result = ensure_admin(args.full_name, args.email, args.phone, args.password)
    elif args.command == "list":
        for user in list_users():
            print(f"{user['id']:>3}  {user['role']:<16} {user['email']:<38} {user['full_name']}")
        return
    else:
        result = set_role({"id": None, "role": ADMIN}, args.user_id, args.role)
    print(json.dumps(result, ensure_ascii=False, indent=2))


init_db()

if __name__ == "__main__":
    _cli()
