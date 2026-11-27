"""Deployment contract: the repo must stay pushable and Render-deployable."""

from __future__ import annotations

import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name: str) -> str:
    with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
        return handle.read()


class DeployConfigTests(unittest.TestCase):
    def test_requirements_stays_minimal(self):
        lines = [line.strip() for line in read("requirements.txt").splitlines() if line.strip()]
        self.assertEqual(lines, ["fastapi", "uvicorn", "pydantic"])

    def test_free_blueprint_matches_render_commands(self):
        body = read("render.yaml")
        for needle in (
            "type: web", "runtime: python", "plan: free",
            "buildCommand: pip install -r requirements.txt",
            "startCommand: uvicorn main:app --host 0.0.0.0 --port $PORT",
            "healthCheckPath: /api/health", "INZIRA_PUBLIC_DEMO", "INZIRA_SIMULATE",
            "INZIRA_MAP_PROVIDER", "leaflet", "generateValue: true",
        ):
            self.assertIn(needle, body)

    def test_prod_blueprint_keeps_accounts_on_a_disk(self):
        body = read("render.prod.yaml")
        for needle in (
            "plan: starter", "mountPath: /var/data/inzira",
            "INZIRA_USERS_DB", "INZIRA_DB_FILE", "INZIRA_GPS_TOKEN",
            "INZIRA_TRAFFIC_TOKEN", "sync: false",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("INZIRA_LIVE_MODE: 1", body)

    def test_go_live_runbook_exists(self):
        body = read(os.path.join("docs", "RENDER_GO_LIVE.md"))
        self.assertIn("render.prod.yaml", body)
        self.assertIn("smoke_test.py", body)
        self.assertIn("RURA", body)


if __name__ == "__main__":
    unittest.main()
