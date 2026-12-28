"""Contrôles du profil de démonstration Render, sans appel extérieur."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services import main, web_demo
from services.terminal import api, guidance
from services.terminal.runtime import Lab


HOST = "rihla-demo.onrender.com"


class WebDemo(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "RENDER_EXTERNAL_HOSTNAME": HOST,
            "RIHLA_WEB_DEMO": "1",
        }, clear=True))
        self.lab = Lab()
        web_demo.configure(self.lab)
        self.enterContext(patch.object(main, "lab", self.lab))
        self.enterContext(patch.object(api, "lab", self.lab))
        self.enterContext(patch.object(main.app.state, "web_demo", True))
        self.client = self.enterContext(TestClient(main.app))

    def test_host_and_no_external_configuration(self):
        for value in ("", "*", "*.onrender.com", "a.onrender.com.example", "foo:80"):
            with self.subTest(value=value), patch.dict(os.environ, RENDER_EXTERNAL_HOSTNAME=value):
                with self.assertRaises(RuntimeError):
                    web_demo.configure(Lab())
        for variable in ("RIHLA_ADMIN_TOKEN", "RIHLA_FIDS_URL", "RIHLA_LLM_URL", "RIHLA_USB_KIOSK"):
            with self.subTest(variable=variable), patch.dict(os.environ, {variable: "unused"}):
                with self.assertRaises(RuntimeError):
                    web_demo.configure(Lab())

    def test_clean_process_uses_exact_render_hostname(self):
        # Import neuf pour contrôler l'installation réelle du middleware Host.
        script = """
from services.main import app
from fastapi.testclient import TestClient
with TestClient(app, base_url='https://rihla-demo.onrender.com') as c:
    assert c.get('/health').json()['mode'] == 'simulation'
    assert c.get('/health', headers={'host': 'other.onrender.com'}).status_code == 400
    assert c.get('/v2/status').json()['web_demo']
    assert c.get('/admin/').status_code == 404
"""
        subprocess.run([sys.executable, "-B", "-c", script], cwd=main.ROOT, check=True, timeout=45)

    def test_web_scope_and_permissions(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.headers["permissions-policy"], "camera=(), microphone=(), geolocation=()")
        self.assertNotIn("wasm-unsafe-eval", home.headers["content-security-policy"])
        for asset in web_demo.SENSOR_ASSETS:
            self.assertEqual(self.client.get(asset).status_code, 404)
        self.assertIn("noindex", home.headers["x-robots-tag"])
        status = self.client.get("/v2/status").json()
        self.assertTrue(status["voice"] and status["web_demo"])
        self.assertFalse(status["vision"] or status["scan"] or status["gestures"])
        self.assertIsNone(self.lab.store)
        for path in ("/tour/avatar.svg", "/tour/tour.js", "/vendor/three.js", "/voice/greet-fr.mp3",
                     "/fonts/noto-kufi-arabic.woff2", "/zellige.svg", "/terminal.js",
                     "/walker.js", "/guide-walk.webp", "/tour/cmn/02-galerie.webp", "/tour/cmn/12-gare.webp"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        for path in ("/admin/", "/v2/admin/overview", "/v2/merchant", "/docs", "/openapi.json",
                     "/tour/cmn/README.md", "/clips/01.mp4", "/tickets/", "/budget/", "/v1/flights", "/v2/presence"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        for path in ("admin/config", "vision/code", "vision/frame", "assist", "resume", "transfer",
                     "forget", "merchant/coupon/redeem"):
            with self.subTest(path=path):
                self.assertEqual(self.client.post("/v2/" + path, json={}).status_code, 404)
        self.assertEqual(self.client.post("/v2/session", json={"kiosk": "B01"}).status_code, 403)

    def test_simulation_with_bundled_media(self):
        self.client.headers["X-Rihla"] = "1"
        sid = self.client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]

        def post(path, **data):
            response = self.client.post("/v2/" + path, json={"session_id": sid, **data})
            self.assertEqual(response.status_code, 200)
            return response.json()

        answer = post("ask", text="Où est la salle de prière ?", lang="fr")
        self.assertEqual(answer["model"], "rules")
        with tempfile.TemporaryDirectory() as folder, patch.object(guidance, "LOCAL", Path(folder)):
            name = "b01-prayer-direct.mp4"
            (Path(folder) / name).write_bytes(b"local")
            clip = post("route", poi=answer["poi"])["payload"]["video"]
            self.assertEqual(clip["source"], "simulation")
            video = self.client.get(clip["url"], headers={"Range": "bytes=0-15"})
            self.assertEqual(video.status_code, 206)
            self.assertEqual(len(video.content), 16)
        post("route", flight_code="RX101", coffee=True)
        route = post("route-qr", lang="fr")
        self.assertTrue(route["image"].startswith("data:image/png"))
        self.assertTrue(route["url"].startswith(f"https://{HOST}/v2/itinerary/"))
        self.assertTrue(post("coupon", merchant="coffee")["simulation"])
        self.assertTrue(post("end")["ok"])
        path = route["url"].removeprefix(f"https://{HOST}")
        self.assertIn("A03", self.client.get(path).text)
        self.assertEqual(self.client.post(path, json={}).status_code, 404)
        self.assertEqual(self.client.get(path + "x").status_code, 404)
