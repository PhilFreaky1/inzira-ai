"""USSD *801# adapter for Africa's Talking / offline button phones.

A nurse, police officer or ambulance driver with a basic kabuhariwe dials:
    *801#      -> menu
    *801*1#    -> Kayonza -> CHUK Kigali (Eastern)
    *801*2#    -> Rwamagana -> King Faisal Hospital (Eastern spur)
    *801*3#    -> Musanze -> CHUK Kigali (Northern)
    *801*4#    -> Huye -> Kigali (Southern)
    *801*9#    -> road hazard / pothole report to RTDA + RNP

Africa's Talking posts USSD text without the leading '*' (e.g. "1" or "801*2"),
so both formats are accepted. No smartphone or mobile data is needed.
"""

from __future__ import annotations

CHOICES = {
    "1": {
        "corridor": "EAST", "label": "Kayonza → CHUK Kigali",
        "hospital": "CHUK Kigali", "gate": "Emergency Gate A",
    },
    "2": {
        "corridor": "EAST", "label": "Rwamagana → King Faisal Hospital",
        "hospital": "King Faisal Hospital", "gate": "Gate B",
    },
    "3": {
        "corridor": "NORTH", "label": "Musanze → CHUK Kigali",
        "hospital": "CHUK Kigali", "gate": "Emergency Gate A",
    },
    "4": {
        "corridor": "SOUTH", "label": "Huye → Kigali",
        "hospital": "Kigali Referral / CHUK", "gate": "Trauma Gate C",
    },
}


def menu_text() -> str:
    return (
        "CON INZIRA AI *801#\n"
        "1. Kayonza → CHUK Kigali\n"
        "2. Rwamagana → King Faisal\n"
        "3. Musanze → CHUK Kigali\n"
        "4. Huye → Kigali\n"
        "9. Road hazard / pothole report\n"
        "0. Cancel"
    )


def parse_ussd(text: str | None, service_code: str = "*801#") -> dict:
    """Return a menu prompt or a resolved corridor/hazard selection."""
    raw = (text or "").strip()
    compact = raw.replace("#", "").replace("*", " ")
    parts = [p for p in compact.split() if p]
    # Drop the service code itself ("801") when present.
    if parts and parts[0] == service_code.strip("*#"):
        parts = parts[1:]
    choice = parts[0] if parts else ""

    if choice in ("", "801", service_code):
        return {"menu": True, "response": menu_text()}
    if choice == "0":
        return {"ok": True, "cancelled": True, "response": "END Inzira yahagaritswe. Murakoze."}
    if choice == "9":
        return {
            "ok": True, "hazard": True,
            "response": "END INZIRA AI: Road hazard yandikwe — RTDA na RNP bamenyeshejwe.",
        }
    if choice in CHOICES:
        selected = CHOICES[choice]
        return {
            "ok": True,
            "selection": choice,
            "corridor": selected["corridor"],
            "label": selected["label"],
            "hospital": selected["hospital"],
            "gate": selected["gate"],
            "response": (
                f"END {selected['label']}: Green Wave yatangiye. "
                f"{selected['hospital']} yamenyeshejwe kuri 912/SAMU."
            ),
        }
    return {
        "menu": True,
        "response": "CON 1=Kayonza 2=Rwamagana 3=Musanze 4=Huye 9=Road hazard 0=Cancel",
    }
