"""Les modes de présentation ne donnent aucun droit supplémentaire."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services import main


class TerminalProfiles(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.state = main.app.state
        self.client = self.enterContext(TestClient(main.app))

    def test_profiles(self):
        self.assertEqual(main.terminal_profile(), "lab")
        with patch.object(self.state, "protected", True):
            self.assertEqual(main.terminal_profile(), "presentation")
        with patch.dict(os.environ, NOURIA_KIOSK_ID="B03"):
            self.assertEqual(main.terminal_profile(), "passenger")
        for value in ({"NOURIA_KIOSK_ID": "B04"}, {"NOURIA_MODE": "production"}):
            with patch.dict(os.environ, value), self.assertRaises(RuntimeError):
                main.terminal_profile()

    def test_address(self):
        for query in ["kiosk=", "kiosk=B04", "kiosk=B01&kiosk=B02"]:
            with self.subTest(query=query):
                r = self.client.get("/?" + query)
                self.assertEqual(r.status_code, 400)
                self.assertIn("personnel", r.text)
                self.assertNotIn("terminal.js", r.text)
        with patch.dict(os.environ, NOURIA_KIOSK_ID="B03"):
            r = self.client.get("/")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.url.params["kiosk"], "B03")
            self.assertEqual(self.client.get("/index.html?kiosk=B02").status_code, 400)

    def test_locked_view(self):
        with patch.object(self.state, "profile", "passenger"), patch.object(self.state, "passenger_mode", True):
            for path in ["/demo", "/demo/", "/demo/#start", "/%64emo/index.html",
                         "/test/%2e%2e/demo/presentation.js", "/tickets/", "/docs", "/budget/"]:
                self.assertEqual(self.client.get(path).status_code, 404, path)
            self.assertEqual(self.client.get("/v2/status?view=lab").json()["profile"], "passenger")
            self.assertEqual(self.client.get("/?view=lab").status_code, 200)

    def test_presentation_assets_and_sensors(self):
        with patch.object(self.state, "profile", "presentation"), patch.object(self.state, "web_demo", True):
            for path in ["/demo/", "/demo/presentation.css", "/demo/presentation.js", "/demo/pass.svg",
                         "/passenger.css", "/passenger.js", "/journey.js"]:
                r = self.client.get(path)
                self.assertEqual(r.status_code, 200, path)
                self.assertIn("camera=(), microphone=()", r.headers["permissions-policy"])
            self.assertEqual(self.client.get("/demo/unknown.js").status_code, 404)
            self.assertEqual(self.client.post("/demo/").status_code, 404)
