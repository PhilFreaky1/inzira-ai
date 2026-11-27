"""INZIRA AI - shared decision logic.

This module is intentionally dependency-free so it runs on a laptop, a
Raspberry Pi, or inside a unit test without TensorFlow/OpenCV installed.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Iterable, Mapping, Sequence, Tuple

# COCO class ids used by YOLOv8: 2=car, 3=motorcycle, 5=bus, 7=truck.
# PCU = Passenger Car Unit. A motorbike does not occupy the same road space
# as a bus or a truck, so counting "vehicles" alone is misleading.
VEHICLE_PCU: Mapping[int, float] = {
    2: 1.0,   # imodoka isanzwe
    3: 0.4,   # moto (nyinshi cyane mu Rwanda)
    5: 2.5,   # bisi (KBS / Royal / Volcano / Tap&Go)
    7: 3.0,   # ikamyo nini
}

EMERGENCY_KEYWORDS = ("ambulance", "police", "firetruck", "fire", "siren")
EARTH_RADIUS_M = 6371000.0
DEFAULT_MIN_GREEN_S = 15
DEFAULT_MAX_GREEN_S = 90
EMERGENCY_HOLD_S = 999  # "fungura kugeza ubyinabiziga byambutse"


def pcu_score(detections: Iterable) -> float:
    """Sum PCU weights for detections.

    Accepts dicts ({"cls": 3, "conf": 0.8}) or (cls, conf) tuples.
    Low-confidence detections are still counted here; filtering is done by
    the caller so this function stays easy to test.
    """
    total = 0.0
    for item in detections:
        cls = item.get("cls") if isinstance(item, Mapping) else item[0]
        try:
            total += VEHICLE_PCU.get(int(cls), 0.0)
        except (TypeError, ValueError):
            continue
    return round(total, 3)


def green_time(
    density_score: float,
    emergency_detected: bool = False,
    min_green: int = DEFAULT_MIN_GREEN_S,
    max_green: int = DEFAULT_MAX_GREEN_S,
) -> int:
    """Allocate green time. Emergency overrides the normal timer."""
    if emergency_detected:
        return EMERGENCY_HOLD_S
    # Canonical INZIRA planning formula: clamp(15 + PCU * 1.4, 15, 90).
    # Rounding to the nearest second keeps PCU 10.5 at the documented 30 s.
    allocated = int(round(min_green + max(0.0, float(density_score)) * 1.4))
    return min(max(min_green, allocated), max_green)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres (good enough for a 400 m corridor)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass bearing (0 = North, 90 = East) from point 1 to point 2."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlambda = math.radians(lon2 - lon1)
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def angular_diff(a: float, b: float) -> float:
    """Smallest absolute difference between two compass headings."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def approaching_junction(
    unit_lat: float,
    unit_lon: float,
    heading_deg: float,
    junction_lat: float,
    junction_lon: float,
    corridor_heading_deg: float | None = None,
    radius_m: float = 400.0,
    cone_deg: float = 40.0,
) -> Tuple[bool, float]:
    """Is an emergency unit inside the corridor and heading towards us?

    ``corridor_heading_deg`` is the fixed direction of the approach lane. If
    it is not supplied we use the live bearing from the unit to the junction,
    which still rejects units moving away (e.g. heading 180 vs bearing 10).
    """
    dist = distance_m(unit_lat, unit_lon, junction_lat, junction_lon)
    if dist > radius_m:
        return False, dist
    reference = bearing_deg(unit_lat, unit_lon, junction_lat, junction_lon)
    if corridor_heading_deg is not None:
        reference = float(corridor_heading_deg)
    return angular_diff(float(heading_deg), reference) <= cone_deg, dist


def is_emergency_class(class_name: str) -> bool:
    name = (class_name or "").lower()
    return any(word in name for word in EMERGENCY_KEYWORDS)


@dataclass
class SignalDecision:
    command: str           # GREEN_WAVE | EXTEND | HOLD | NORMAL
    green_seconds: int
    reason: str
    density: float

    def as_dict(self) -> dict:
        return asdict(self)


def decide_signal(
    density_score: float,
    emergency_detected: bool,
    emergency_approaching: bool = False,
    phase_remaining_s: float = 0.0,
) -> SignalDecision:
    """Single source of truth for the light controller decision."""
    density = round(float(density_score), 3)
    if emergency_detected and emergency_approaching:
        return SignalDecision(
            "GREEN_WAVE", EMERGENCY_HOLD_S, "emergency unit in 400 m corridor", density
        )
    if emergency_detected:
        return SignalDecision("HOLD", 0, "emergency detected, waiting for corridor", density)
    if phase_remaining_s < 5 and density > 0:
        return SignalDecision(
            "EXTEND", green_time(density), "traffic still present at end of phase", density
        )
    return SignalDecision("NORMAL", green_time(density), "density-based timing", density)
