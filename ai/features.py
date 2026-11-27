"""Shared INZIRA AI feature helpers.

Dependency-free so the zero-install server, the camera node and the tests can
all import the same definitions:

- stolen-plate watchlist (RNP alert),
- multi-ambulance triage (priority + ETA),
- CO₂ saved estimate from green-wave / dynamic-timing idling reduction.
"""

from __future__ import annotations

from core import distance_m

# Demo watchlist. In production this comes from RNP's secure watchlist service.
STOLEN_PLATES = {
    "RAG 412 B", "RAK 975 K", "RAD 318 C",
    "RAD 774 C", "RAE 109 K", "RAF 882 A",
}


def normalize_plate(plate: object) -> str:
    return " ".join(str(plate or "").upper().split())


def is_stolen_plate(plate: object) -> bool:
    return normalize_plate(plate) in STOLEN_PLATES


def nearest_node_index(lat: float, lon: float, nodes: list[dict]) -> int:
    """Index of the corridor node closest to a unit (used for ETA/triage)."""
    if not nodes:
        return 0
    return min(
        range(len(nodes)),
        key=lambda i: distance_m(lat, lon, float(nodes[i]["lat"]), float(nodes[i]["lon"])),
    )


def eta_minutes(node_index: int, node_count: int) -> int:
    """Simple demo ETA: 3 min per remaining corridor node, minimum 1 min."""
    return max(1, (max(node_count, 1) - 1 - node_index) * 3)


def triage_rows(units: dict, nodes: list[dict]) -> list[dict]:
    """Rank active units: highest medical priority first, then shortest ETA."""
    rows: list[dict] = []
    for uid, unit in units.items():
        if not isinstance(unit, dict):
            continue
        lat = float(unit.get("lat", 0) or 0)
        lon = float(unit.get("lon", 0) or 0)
        idx = nearest_node_index(lat, lon, nodes)
        emergency = bool(unit.get("emergency", True))
        rows.append({
            "id": str(uid),
            "priority": int(unit.get("priority", 2 if emergency else 1) or 0),
            "severity": str(unit.get("severity", "critical" if emergency else "standard")),
            "emergency": emergency,
            "eta_min": eta_minutes(idx, len(nodes)),
            "node_index": idx,
            "node": nodes[idx]["name"] if nodes else "Kigali CBD",
            "speed": int(float(unit.get("speed", 0) or 0)),
            "destination": "CHUK / King Faisal Hospital",
        })
    rows.sort(key=lambda r: (-r["priority"], r["eta_min"], r["id"]))
    return rows


def co2_saved(green_waves: int, pcu: float, density_samples: int = 0) -> dict:
    """Transparent demo estimate (not a certified carbon accounting figure).

    Assumptions: one green wave clears ~30 idling vehicles ~18 s earlier;
    idling fuel ~0.55 L/h; diesel/petrol factor ~2.31 kg CO₂ per litre.
    """
    waves = max(0, int(green_waves or 0))
    fuel = waves * 0.08
    fuel += max(0.0, float(pcu or 0) - 8.0) * 0.012
    fuel += max(0, int(density_samples or 0)) * 0.004
    kg = fuel * 2.31
    return {
        "saved_kg": round(kg, 2),
        "fuel_l_saved": round(fuel, 2),
        "trees_equivalent": round(kg / 21.77, 2),
        "basis": "30 vehicles × 18s idle avoided per green wave (est.)",
    }
