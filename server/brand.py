"""Single source of truth for the INZIRA AI brand strings.

main.py (FastAPI) and the dependency-free server both use these, so the
browser and /api/brand can never drift apart.
"""

from __future__ import annotations

import os
import re

BRAND_TITLE = "INZIRA AI • Rwanda National Command"
BRAND_LOGO = "IZ"
BRAND_HEADER = "INZIRA AI — Smart Traffic & Emergency Corridor Control"
BRAND_SHORT = "INZIRA Smart Mobility"


def dashboard_html(web_dir: str) -> str:
    """Serve web/index.html while enforcing the three canonical brand strings."""
    path = os.path.join(web_dir, "index.html")
    with open(path, "r", encoding="utf-8") as fh:
        html = fh.read()
    html = re.sub(r"<title>.*?</title>", f"<title>{BRAND_TITLE}</title>", html, count=1, flags=re.S)
    html = re.sub(
        r'(<div class="brand-mark[^"]*">).*?(</div>)',
        lambda m: f"{m.group(1)}{BRAND_LOGO}{m.group(2)}",
        html,
        count=1,
        flags=re.S,
    )
    html = re.sub(r"<h1>.*?</h1>", f"<h1>{BRAND_HEADER}</h1>", html, count=1, flags=re.S)
    return html


def brand_payload() -> dict:
    return {
        "title": BRAND_TITLE,
        "logo": BRAND_LOGO,
        "header": BRAND_HEADER,
        "short_name": BRAND_SHORT,
    }
