"""INZIRA AI - AI vision node (YOLOv8 + OpenCV).

Examples
--------
Simulate without any extra package:
    py -3 ai/vision.py --simulate --server http://127.0.0.1:8000

Real webcam / video:
    py -3 -m pip install -r requirements.txt
    py -3 ai/vision.py --source 0 --server http://127.0.0.1:8000 \
        --junction-lat -1.9441 --junction-lon 30.0619 --mock-plate

Why this differs from the first draft:
  * `emergency_detected` is now really computed. COCO has no "ambulance"
    class, so we read it from (1) LoRa units in the server state, (2) a
    custom YOLO model class name, or (3) an external siren signal.
  * Density is PCU-weighted, not a raw vehicle count.
  * A red-light crossing produces an ANPR violation event immediately.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import urllib.request
from typing import Any

from core import (
    VEHICLE_PCU,
    approaching_junction,
    decide_signal,
    green_time,
    is_emergency_class,
)
from features import is_stolen_plate
from plate_reader import read_plate


def violation_kind(kind: str, plate: str) -> str:
    """Escalate an ANPR hit to the RNP stolen-vehicle watchlist when matched."""
    return "stolen_plate" if is_stolen_plate(plate) else kind


# --------------------------------------------------------------------------
# Event transport
# --------------------------------------------------------------------------
def post_event(server: str | None, event: dict) -> None:
    print(json.dumps(event, ensure_ascii=False))
    if not server:
        return
    try:
        req = urllib.request.Request(
            server.rstrip("/") + "/api/event",
            data=json.dumps(event, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2) as resp:
            resp.read()
    except Exception as exc:  # network must not kill the detector
        print(f"[warn] could not reach server: {exc}", file=sys.stderr)


def emergency_from_server(server: str | None, lat: float, lon: float) -> tuple[bool, str | None]:
    """Read live LoRa unit state from the INZIRA AI server."""
    if not server:
        return False, None
    try:
        with urllib.request.urlopen(server.rstrip("/") + "/api/state", timeout=2) as resp:
            state = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False, None
    for unit in state.get("units", {}).values():
        if not unit.get("emergency"):
            continue
        ok, _ = approaching_junction(
            float(unit["lat"]), float(unit["lon"]), float(unit.get("heading", 0)),
            lat, lon, radius_m=400.0,
        )
        if ok:
            return True, unit.get("id")
    return False, None


def siren_signal_detected() -> bool:
    """Hook for the audio backup (ESP32 GPIO / USB mic classifier).

    Default False: the hardware firmware implements the real backup path.
    Replace this function with your classifier when the mic module is ready.
    """
    return False


# --------------------------------------------------------------------------
# Simulation mode (no camera, no packages)
# --------------------------------------------------------------------------
def run_simulate(args: argparse.Namespace) -> None:
    print("[INZIRA AI] vision simulator started (Ctrl+C to stop)")
    tick = 0
    try:
        while True:
            tick += 1
            density = round(random.uniform(2.0, 14.0), 2)
            lora_emergency, unit_id = emergency_from_server(
                args.server, args.junction_lat, args.junction_lon
            )
            emergency = lora_emergency or siren_signal_detected()
            decision = decide_signal(density, emergency, emergency, phase_remaining_s=20)
            vehicles = {
                "moto": 6 + tick % 13,
                "car": 2 + tick % 7,
                "bus": tick % 4,
                "truck": tick % 3,
            }
            seconds = green_time(density) if decision.green_seconds == 999 else decision.green_seconds
            post_event(args.server, {
                "type": "density",
                "camera": args.camera_id,
                "junction": args.junction_id,
                "junction_name": args.junction_name,
                "density": density,
                "vehicles": vehicles,
                "command": decision.command,
                "action": decision.reason,
                "green_seconds": seconds,
                "green_time": seconds,
                "duration": seconds,
                "unit_id": unit_id,
            })
            if emergency and tick % 9 == 0:
                sim_plate = f"RAG {400 + tick} B"
                post_event(args.server, {
                    "type": "violation",
                    "kind": violation_kind("lane_obstruction", sim_plate),
                    "plate": sim_plate,
                    "junction": args.junction_id,
                    "junction_name": args.junction_name,
                    "lat": args.junction_lat,
                    "lon": args.junction_lon,
                    "message": "Yanze gutanga inzira ya Ambulance / Lane obstruction",
                    "officer_notified": "RNP Dispatch",
                })
            if tick % 7 == 0:
                demo_plate = f"RW-DEMO-{tick:03d}"
                post_event(args.server, {
                    "type": "violation",
                    "kind": violation_kind(random.choice(["red_light", "ambulance_lane"]), demo_plate),
                    "plate": demo_plate,
                    "junction": args.junction_id,
                    "lat": args.junction_lat,
                    "lon": args.junction_lon,
                    "message": "Yarenze itara ritukura / inzira ya Ambulance",
                    "officer_notified": "Polisi ya Kigali CBD",
                })
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[INZIRA AI] vision simulator stopped")


# --------------------------------------------------------------------------
# Real camera mode
# --------------------------------------------------------------------------
def run_camera(args: argparse.Namespace) -> None:
    try:
        import cv2
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Camera mode needs: py -3 -m pip install -r requirements.txt\n"
            f"Missing: {exc}"
        )

    model = YOLO(args.model)
    names = getattr(model, "names", {}) or {}
    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video source: {args.source}")

    last_y: dict[tuple[int, int], float] = {}
    obstruction_since: dict[tuple[int, int], float] = {}
    obstruction_alerts: set[tuple[int, int]] = set()
    last_post = 0.0
    print("[INZIRA AI] camera mode started. Press 'q' to quit.")

    try:
        while cap.isOpened():
            ok, frame = cap.read()
            if not ok:
                break
            height = frame.shape[0]
            stop_line_y = int(height * args.stop_line_ratio)

            results = model(frame, stream=True, verbose=False, conf=args.conf)
            detections: list[dict[str, Any]] = []
            emergency_by_model = False
            for result in results:
                for box in result.boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    name = names.get(cls, str(cls))
                    if is_emergency_class(name) and conf > args.conf:
                        emergency_by_model = True
                    if cls not in VEHICLE_PCU or conf <= args.conf:
                        continue
                    detections.append({
                        "cls": cls, "conf": conf, "name": name,
                        "bbox": (x1, y1, x2, y2),
                        "cx": (x1 + x2) / 2, "cy": (y1 + y2) / 2,
                    })

            density = sum(VEHICLE_PCU[d["cls"]] for d in detections)
            lora_emergency, unit_id = emergency_from_server(
                args.server, args.junction_lat, args.junction_lon
            )
            emergency = emergency_by_model or lora_emergency or siren_signal_detected()
            decision = decide_signal(density, emergency, emergency, phase_remaining_s=20)

            # Red-light crossing -> ANPR -> instant police alert.
            for det in detections:
                key = (det["cls"], int(det["cx"] // 80))
                previous = last_y.get(key)
                if previous is not None and previous < stop_line_y <= det["cy"]:
                    x1, y1, x2, y2 = det["bbox"]
                    crop = frame[max(0, y1 - 10):min(y1 + int((y2 - y1) * 0.45), frame.shape[0]),
                                 max(0, x1):min(x2, frame.shape[1])]
                    plate = read_plate(crop, mock=args.mock_plate)
                    post_event(args.server, {
                        "type": "violation",
                        "kind": violation_kind("red_light", plate),
                        "plate": plate,
                        "junction": args.junction_id,
                        "lat": args.junction_lat,
                        "lon": args.junction_lon,
                        "message": "Yarenze itara ritukura",
                        "officer_notified": "Polisi ya hafi",
                    })
                last_y[key] = det["cy"]

                # ANPR obstruction catcher: a vehicle still occupying the lane
                # while an emergency corridor is green is an RNP alert.
                if emergency and det["cy"] > stop_line_y:
                    held_since = obstruction_since.setdefault(key, time.time())
                    if time.time() - held_since > 2.0 and key not in obstruction_alerts:
                        x1, y1, x2, y2 = det["bbox"]
                        crop = frame[max(0, y1 - 10):min(y1 + int((y2 - y1) * 0.45), frame.shape[0]),
                                     max(0, x1):min(x2, frame.shape[1])]
                        obstruction_alerts.add(key)
                        plate = read_plate(crop, mock=args.mock_plate)
                        post_event(args.server, {
                            "type": "violation",
                            "kind": violation_kind("lane_obstruction", plate),
                            "plate": plate,
                            "junction": args.junction_id,
                            "junction_name": args.junction_name,
                            "lat": args.junction_lat,
                            "lon": args.junction_lon,
                            "message": "Yanze gutanga inzira ya Ambulance / Lane obstruction",
                            "officer_notified": "RNP Dispatch",
                        })
                else:
                    obstruction_since.pop(key, None)
                    obstruction_alerts.discard(key)

            if time.time() - last_post >= 2.0:
                vehicles = {
                    "moto": sum(1 for d in detections if d["cls"] == 3),
                    "car": sum(1 for d in detections if d["cls"] == 2),
                    "bus": sum(1 for d in detections if d["cls"] == 5),
                    "truck": sum(1 for d in detections if d["cls"] == 7),
                }
                seconds = green_time(density) if decision.green_seconds == 999 else decision.green_seconds
                post_event(args.server, {
                    "type": "density",
                    "camera": args.camera_id,
                    "junction": args.junction_id,
                    "junction_name": args.junction_name,
                    "density": round(density, 2),
                    "vehicles": vehicles,
                    "command": decision.command,
                    "action": decision.reason,
                    "green_seconds": seconds,
                    "green_time": seconds,
                    "duration": seconds,
                    "unit_id": unit_id,
                })
                last_post = time.time()

            cv2.line(frame, (0, stop_line_y), (frame.shape[1], stop_line_y), (0, 0, 255), 2)
            for det in detections:
                x1, y1, x2, y2 = det["bbox"]
                color = (0, 255, 0) if det["cls"] == 2 else (255, 180, 0)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"{det['name']} {VEHICLE_PCU[det['cls']]}PCU",
                            (x1, max(15, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, color, 1)
            hud = (f"INZIRA AI | PCU {density:.1f} | {decision.command} "
                   f"{decision.green_seconds}s | Emergency {emergency}")
            cv2.putText(frame, hud, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.75,
                        (0, 255, 255), 2)
            if not args.headless:
                cv2.imshow("INZIRA AI Smart Mobility - Rwanda", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            else:
                time.sleep(0.03)
    finally:
        cap.release()
        if not args.headless:
            cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description="INZIRA AI AI vision node")
    parser.add_argument("--source", default="0", help="webcam index, video path or RTSP URL")
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--conf", type=float, default=0.5)
    parser.add_argument("--camera-id", default="CAM_KG_01")
    parser.add_argument("--junction-id", default="J01")
    parser.add_argument("--junction-name", default="Kigali CBD")
    parser.add_argument("--junction-lat", type=float, default=-1.9441)
    parser.add_argument("--junction-lon", type=float, default=30.0619)
    parser.add_argument("--stop-line-ratio", type=float, default=0.62)
    parser.add_argument("--mock-plate", action="store_true")
    args = parser.parse_args()
    if args.simulate:
        run_simulate(args)
    else:
        try:
            args.source = int(args.source)
        except ValueError:
            pass
        run_camera(args)


if __name__ == "__main__":
    main()
