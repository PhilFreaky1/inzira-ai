"""Optional ANPR helper.

Works in three modes:
  * mock=True  -> deterministic demo plate (no OCR needed)
  * Tesseract installed -> OCR on an upscaled plate crop
  * otherwise  -> returns None, and the pipeline keeps running
"""

from __future__ import annotations

import re

CLEAN = re.compile(r"[^A-Z0-9]")


def read_plate(crop, mock: bool = False) -> str | None:
    if mock:
        return "RW-DEMO-01"
    if crop is None:
        return None
    try:
        import cv2
        import pytesseract
    except ImportError:
        return None

    try:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        gray = cv2.bilateralFilter(gray, 11, 17, 17)
        _, threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text = pytesseract.image_to_string(
            threshold,
            config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
        )
    except Exception:  # OCR must never stop the traffic pipeline
        return None

    plate = CLEAN.sub("", text.upper())
    return plate if 3 <= len(plate) <= 12 else None
