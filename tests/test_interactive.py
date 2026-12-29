"""Le profil interactif ouvre deux capteurs en restant isolé du laboratoire."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services import main, web_demo
from services.terminal import api, speech
from services.terminal.runtime import Lab


class InteractiveDemo(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.lab = Lab()
        web_demo.configure(self.lab, interactive=True)
        for module in (main, api):
            self.enterContext(patch.object(module, "lab", self.lab))
        for field in ("interactive", "web_demo"):
            self.enterContext(patch.object(main.app.state, field, True))
        self.client = self.enterContext(TestClient(main.app))
        self.client.headers["X-Rihla"] = "1"
        self.sid = self.client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]
        self.client.headers["X-Session-ID"] = self.sid

    @patch.object(speech, "available", return_value=True)
    def test_language_preview_and_choice(self, _):
        def preview(language_mode):
            return self.client.post(
                "/v2/transcribe?lang=es&preview=1&language_mode=" + language_mode,
                content=b"\0" * 16000, headers={"Content-Type": "application/octet-stream"},
            )
        with patch.object(speech, "recognize", return_value="Where is the pharmacy?") as recognize:
            self.assertEqual(preview("auto").json()["preview"]["detected_language"], "en")
            self.assertEqual(recognize.call_args.args[1], "auto")
            fixed = preview("fixed").json()["preview"]
            self.assertEqual((fixed["lang"], fixed["intent"]), ("es", "pharmacy"))
            self.assertEqual(recognize.call_args.args[1], "es")
            self.assertEqual(self.lab.get(self.sid).lang, "fr")
            self.assertEqual(preview("unknown").status_code, 422)
            self.assertEqual(recognize.call_count, 2)
        result = self.client.post("/v2/ask", json={
            "session_id": self.sid, "lang": "es", "language_mode": "fixed", "text": "Where is the pharmacy?"
        }).json()
        self.assertEqual(result["message"], fixed["message"])
        self.assertEqual(self.lab.get(self.sid).lang, "es")

    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "recognize", return_value=speech.UncertainTranscript("Les toilettes"))
    def test_voice_confidence_reaches_browser(self, *_):
        response = self.client.post("/v2/transcribe?lang=fr&preview=1", content=b"\0" * 16000,
                                    headers={"Content-Type": "application/octet-stream"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["uncertain"])
        self.assertEqual(response.json()["preview"]["intent"], "toilet")

    def test_local_sensor_assets(self):
        c = self.client
        for path in ("/", "/index.html", "/sign-worker.js"):
            policy = c.get(path).headers["content-security-policy"]
            self.assertIn("script-src 'self' 'wasm-unsafe-eval';", policy)
            self.assertNotIn("'unsafe-eval'", policy)
        for path in web_demo.SENSOR_ASSETS:
            resource = c.head(path)
            self.assertEqual(resource.status_code, 200, path)
            self.assertNotIn("wasm-unsafe-eval", resource.headers["content-security-policy"])
            self.assertIn("private", resource.headers["cache-control"])
            if path.endswith(".wasm"):
                self.assertIn("application/wasm", resource.headers["content-type"])
        self.assertEqual(c.get("/vendor/audio/other.js").status_code, 404)

    def test_scope(self):
        c = self.client
        info = c.get("/v2/status")
        self.assertIn("camera=(self), microphone=(self)", info.headers["permissions-policy"])
        status = info.json()
        self.assertTrue(all(status[key] for key in ("interactive", "web_demo", "vision", "scan")))
        self.assertFalse(any(status[key] for key in ("attention", "age_demo", "transcription", "gestures")))
        self.assertFalse(self.lab.settings.llm)
        for path in ["/v2/ticket/RX102.png", "/voice-processor.js", "/camera.js", "/directions.css"]:
            self.assertEqual(c.get(path).status_code, 200)
        for path in ["/admin/", "/v2/admin/overview", "/v2/presence", "/v2/ticket/RX555.png"]:
            self.assertEqual(c.get(path).status_code, 404)
        for path in ["assist", "transfer", "admin/config", "vision/code"]:
            self.assertEqual(c.post("/v2/" + path, json={}).status_code, 404)
        for field in ["attention=true", "age_opt_in=true", "outfit=true", "role=corridor"]:
            self.assertIn(c.post("/v2/vision/frame?" + field, content=b"x").status_code, (403, 422))
        self.assertEqual(c.post("/v2/vision/frame", headers={"Content-Type": "image/jpeg"},
                                content=b"x" * 524289).status_code, 413)
        self.assertEqual(c.post("/v2/transcribe", content=b"x").status_code, 503)
        with patch.dict(os.environ, RENDER_EXTERNAL_HOSTNAME="example.onrender.com"):
            with self.assertRaises(RuntimeError):
                web_demo.configure(self.lab, interactive=True)
        for path in ["/v2/transcribe", "/v2/vision/reset", "/v2/vision/frame"]:
            self.assertFalse(web_demo.allowed("POST", path))

    @patch.object(speech, "available", return_value=True)
    def test_voice(self, _):
        def send(data=b"\0" * 16000, **headers):
            return self.client.post("/v2/transcribe?lang=fr", content=data, headers={
                "Content-Type": "application/octet-stream", **headers,
            })

        self.assertEqual(send(**{"X-Session-ID": ""}).status_code, 401)
        self.assertEqual(send(**{"Content-Type": "audio/webm"}).status_code, 415)
        self.assertEqual(send(**{"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(send(b"x" * 448001).status_code, 413)
        for raw in [b"x", b"x" * 10001]:
            self.assertEqual(send(raw).status_code, 422)
        self.assertEqual(send().json(), {"text": ""})
        with patch.object(speech, "recognize", return_value="Mon vol RX102") as recognize:
            self.assertEqual(send().json(), {"text": "Mon vol RX102"})
            self.assertEqual(recognize.call_args.args[1], "fr")
            self.assertIsNone(self.lab.get(self.sid).flight_code)
            self.client.post("/v2/end", json={"session_id": self.sid})
            self.assertEqual(send().status_code, 410)
            recognize.assert_called_once()
