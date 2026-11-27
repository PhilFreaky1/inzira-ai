"""Kinyarwanda voice / SMS alert adapter for INZIRA AI.

Inspired by Rwanda's voice-first AI pattern (MTN Rwanda + Viamo "Miss Baza",
dial 845): a police officer does not need a smartphone or mobile data to
receive an alert. This module is dependency-free; set MTN_SMS_ENDPOINT and
MTN_API_TOKEN to connect a real SMS/USSD gateway.

No credentials are bundled. Sending is skipped safely when unconfigured.
"""

from __future__ import annotations

import json
import os
import urllib.request


def format_alert(event: dict) -> dict:
    """Build a short Kinyarwanda alert from a violation event."""
    plate = event.get("plate") or "?"
    junction = event.get("junction_name") or event.get("junction") or "Kigali CBD"
    kind = event.get("kind", "lane_obstruction")
    if kind == "stolen_plate":
        text = (
            f"Ubutumwa bwihutirwa kwa Polisi y'u Rwanda: Ikinyabiziga {plate} "
            f"cyagaragaye kuri watchlist y'ibyiba hafi ya {junction}."
        )
    elif kind == "red_light":
        text = (
            f"Ubutumwa bwihutirwa kwa Polisi y'u Rwanda: Ikinyabiziga {plate} "
            f"cyarenze itara ritukura hafi ya {junction}."
        )
    else:
        text = (
            f"Ubutumwa bwihutirwa kwa Polisi y'u Rwanda: Ikinyabiziga {plate} "
            f"cyanze gutanga inzira kuri Ambulance hafi ya {junction}."
        )
    return {
        "type": "voice_alert",
        "language": "rw",
        "channel": "MTN USSD 845 / SMS",
        "text": text + " Yoherejwe na INZIRA AI.",
        "plate": plate,
        "junction": junction,
    }


def send_alert(event: dict, endpoint: str | None = None, token: str | None = None) -> dict:
    """POST the alert to a configured gateway. Safe no-op when unconfigured."""
    alert = format_alert(event)
    endpoint = endpoint or os.environ.get("MTN_SMS_ENDPOINT")
    token = token or os.environ.get("MTN_API_TOKEN")
    if not endpoint:
        return {"sent": False, "reason": "MTN_SMS_ENDPOINT not configured", "alert": alert}
    try:
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(alert, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                **({"Authorization": f"Bearer {token}"} if token else {}),
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            return {"sent": True, "status": response.status, "alert": alert}
    except Exception as exc:  # alert delivery must never stop traffic control
        return {"sent": False, "reason": str(exc), "alert": alert}
