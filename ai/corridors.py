"""National corridor definitions for INZIRA AI.

Each corridor is listed in travel order: rural origin -> referral hospital.
`x`/`y` are 0-100 percentages for the corridor strip on the dashboard;
`j_id` links a node to the stylized Kigali map where applicable. lat/lon are
demo survey values that must be replaced with RTDA/RURA surveyed coordinates
before deployment.
"""

from __future__ import annotations

CORRIDORS = {
    "EAST": {
        "label": "Eastern Corridor (Kayonza — Rwamagana — Kigali)",
        "short": "Eastern: Kayonza — Kigali",
        "hospital": "CHUK / King Faisal Hospital",
        "er_gate": "Gate B",
        "nodes": [
            {"id": "E5", "j_id": "J05", "name": "Kayonza Axis", "lat": -1.9210, "lon": 30.0900, "x": 82, "y": 20},
            {"id": "E4", "j_id": None, "name": "Rwamagana", "lat": -1.9450, "lon": 30.0950, "x": 66, "y": 35},
            {"id": "E3", "j_id": "J02", "name": "Kacyiru (KFH)", "lat": -1.9380, "lon": 30.0660, "x": 50, "y": 50},
            {"id": "E2", "j_id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619, "x": 36, "y": 64},
            {"id": "E1", "j_id": "J03", "name": "Nyarugenge (CHUK)", "lat": -1.9500, "lon": 30.0570, "x": 22, "y": 78},
        ],
    },
    "NORTH": {
        "label": "Northern Corridor (Musanze — Nyabugogo — Kigali)",
        "short": "Northern: Musanze — Kigali",
        "hospital": "CHUK Kigali",
        "er_gate": "Emergency Gate A",
        "nodes": [
            {"id": "N1", "j_id": None, "name": "Musanze Axis", "lat": -1.5040, "lon": 29.6350, "x": 20, "y": 20},
            {"id": "N2", "j_id": "J01", "name": "Nyabugogo Hub", "lat": -1.9490, "lon": 30.0440, "x": 55, "y": 50},
            {"id": "N3", "j_id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619, "x": 72, "y": 66},
            {"id": "N4", "j_id": "J03", "name": "CHUK Kigali", "lat": -1.9500, "lon": 30.0570, "x": 86, "y": 82},
        ],
    },
    "SOUTH": {
        "label": "Southern Corridor (Huye — Muhanga — Kigali)",
        "short": "Southern: Huye — Kigali",
        "hospital": "Rwanda Military Hospital / CHUK",
        "er_gate": "Trauma Gate C",
        "nodes": [
            {"id": "S1", "j_id": None, "name": "Huye Axis", "lat": -2.5940, "lon": 29.7340, "x": 20, "y": 80},
            {"id": "S2", "j_id": None, "name": "Muhanga", "lat": -2.0870, "lon": 29.8420, "x": 34, "y": 66},
            {"id": "S3", "j_id": None, "name": "Kamonyi", "lat": -2.0050, "lon": 29.9220, "x": 49, "y": 52},
            {"id": "S4", "j_id": "J01", "name": "Nyabarongo Bridge", "lat": -1.9700, "lon": 30.0200, "x": 63, "y": 38},
            {"id": "S5", "j_id": "J01", "name": "Kigali CBD", "lat": -1.9441, "lon": 30.0619, "x": 78, "y": 24},
        ],
    },
}


def corridor_nodes(code: str) -> list[dict]:
    return CORRIDORS.get(code, CORRIDORS["EAST"])["nodes"]


def corridor_info(code: str) -> dict:
    return CORRIDORS.get(code, CORRIDORS["EAST"])
