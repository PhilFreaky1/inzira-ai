"""Hospital ER / SAMU 912 arrival sync webhook.

When INZIRA AI locks a green wave, the receiving emergency department gets a
live countdown so doctors, stretchers and a cleared gate are waiting before
the siren stops. Set HOSPITAL_ER_WEBHOOK to a real endpoint; if absent this is
a safe no-op and the notification is still shown on the command dashboard.
"""

from __future__ import annotations

import json
import os
import urllib.request


def build_notification(info: dict) -> dict:
    hospital = info.get("hospital", "CHUK / King Faisal Hospital")
    eta = max(1, int(info.get("eta_min", 4) or 4))
    unit = info.get("unit_id", "AMB_RW_01")
    gate = info.get("gate", "Gate B")
    return {
        "type": "hospital_sync",
        "channel": "SAMU / 912 webhook",
        "hospital": hospital,
        "unit_id": unit,
        "eta_min": eta,
        "gate": gate,
        "message": f"Trauma Unit arriving in {eta} min — {gate} cleared",
        "destination": hospital,
    }


def notify_er(payload: dict, endpoint: str | None = None) -> dict:
    endpoint = endpoint or os.environ.get("HOSPITAL_ER_WEBHOOK")
    if not endpoint:
        return {"sent": False, "reason": "HOSPITAL_ER_WEBHOOK not configured", "notification": payload}
    try:
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3) as response:
            return {"sent": True, "status": response.status, "notification": payload}
    except Exception as exc:  # patient care must never depend on webhook uptime
        return {"sent": False, "reason": str(exc), "notification": payload}
