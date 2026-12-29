"""Validation du profil Render protégé sans télécharger les modèles en CI."""

import os
import secrets
import subprocess
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services import main, web_demo
from services.terminal.runtime import Lab


class PrivateRender(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "RENDER": "true",
            "RENDER_GIT_COMMIT": "a" * 40,
            "RENDER_EXTERNAL_HOSTNAME": "rihla-prive.onrender.com",
            "RIHLA_RENDER_PRIVATE": "1",
            "RIHLA_INTERACTIVE": "1",
            "RIHLA_ACCESS_PASSWORD": secrets.token_hex(32),
        }, clear=True))

    def test_only_the_network_is_shared(self):
        from services.vision import engine

        with patch.object(engine, "_render_detector", None), patch.object(engine, "Yolo") as load:
            first, second = engine.Engine(model="yolo"), engine.Engine(model="yolo")
            self.assertIs(first.detector, second.detector)
            self.assertIsNot(first.line, second.line)
            load.assert_called_once()

    def test_incomplete_deployment_stops(self):
        with self.assertRaises(RuntimeError):
            web_demo.render_auth(False)
        for value in ("", "court", " " * 32):
            with patch.dict(os.environ, RIHLA_ACCESS_PASSWORD=value), self.assertRaises(RuntimeError):
                web_demo.render_auth(True)
        with patch.dict(os.environ, RIHLA_RENDER_PRIVATE="0"), self.assertRaises(RuntimeError):
            web_demo.render_auth(True)
        for host in ("", "*.onrender.com", "example.net"):
            with patch.dict(os.environ, RENDER_EXTERNAL_HOSTNAME=host), self.assertRaises(RuntimeError):
                web_demo.configure(Lab(), interactive=True, protected=True)
        with patch.dict(os.environ, RENDER_EXTERNAL_HOSTNAME=""), self.assertRaises(RuntimeError):
            web_demo.configure(Lab(), interactive=True)
        with patch.dict(os.environ), patch("services.terminal.speech.available", return_value=False), \
                self.assertRaises(RuntimeError):
            web_demo.configure(Lab(), interactive=True, protected=True)

    def test_private_realtime_without_whisper(self):
        from pathlib import Path
        import preparer_render
        with patch.dict(os.environ), patch.object(preparer_render, "YOLO", Path("preparer_render.py")), \
                patch("services.terminal.speech.available", return_value=False), \
                patch("services.agents.dialogue.enabled", return_value=True):
            web_demo.configure(Lab(), interactive=True, protected=True)
            with patch.dict(os.environ, RIHLA_REALTIME="0"), self.assertRaises(RuntimeError):
                web_demo.configure(Lab(), interactive=True, protected=True)

    def test_html_login(self):
        host = "https://localhost"
        expected = web_demo.render_auth(True)
        # Uniquement le filtre d’accès du vrai serveur, sans charger les poids.
        self.enterContext(patch.object(main, "_render_auth", expected))
        self.enterContext(patch.object(main.app.state, "protected", True))
        self.enterContext(patch.object(main.app.state, "web_demo", True))
        self.enterContext(patch.object(main.app.state, "interactive", True))
        c = self.enterContext(TestClient(main.app, base_url=host, follow_redirects=False,
                                         headers={"accept": "text/html"}))
        password = os.environ["RIHLA_ACCESS_PASSWORD"]
        form = {"username": "rihla", "password": password}
        origin = {"origin": host}
        path = "/?kiosk=B02&voiceDebug=1"
        itinerary = "/v2/itinerary/" + "a" * 24
        for navigation in ({"sec-fetch-dest": "document"}, {"sec-fetch-mode": "navigate"},
                           {"user-agent": "Mozilla/5.0 (iPhone) AppleWebKit/605.1.15"}):
            headers = {"accept": "*/*", **navigation}
            self.assertIn('type="password"', c.get(path, headers=headers).text)
            for asset in ("/terminal.js", "/terminal.css", "/v2/status"):
                self.assertEqual(c.get(asset, headers=headers).status_code, 401)
        for entry in (path, "/index.html", "/demo/", itinerary):
            wake = c.head(entry, headers={"accept": "*/*", "sec-fetch-mode": "no-cors"})
            self.assertEqual(wake.status_code, 200)
            self.assertNotIn("www-authenticate", wake.headers)
            self.assertFalse(wake.content)
            self.assertFalse(c.cookies)
            response = c.get(entry)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("www-authenticate", response.headers)
            self.assertIn('type="password"', response.text)
            self.assertNotIn(password, response.text)
            self.assertNotIn("/terminal.js", response.text)
            self.assertIn("microphone=()", response.headers["permissions-policy"])
            self.assertEqual(response.headers["cache-control"], "no-store")
        for url in ("/v2/status", "/terminal.js", "/admin/", "/v2/itinerary/invalid"):
            self.assertEqual(c.get(url).status_code, 401)
            self.assertEqual(c.head(url).status_code, 401)
        self.assertEqual(c.post(path, data=form, headers={"origin": "https://elsewhere.test"}).status_code, 403)
        self.assertEqual(c.post(path, data=form).status_code, 403)
        self.assertEqual(c.post(path, data=form, headers={**origin, "x-forwarded-proto": "http"}).status_code, 403)
        self.assertEqual(c.post(path, json=form, headers=origin).status_code, 400)
        bad = c.post(path, data={**form, "password": "incorrect"}, headers=origin)
        self.assertEqual(bad.status_code, 401)
        self.assertNotIn("www-authenticate", bad.headers)
        self.assertFalse(c.cookies)
        ok = c.post(path + "&next=https://elsewhere.test", data=form, headers=origin)
        self.assertEqual(ok.status_code, 303)
        self.assertEqual(ok.headers["location"], path)
        for flag in ("HttpOnly", "Secure", "Path=/", "SameSite=lax"):
            self.assertIn(flag, ok.headers["set-cookie"])
        self.assertNotIn(password, ok.headers["set-cookie"])
        home = c.get(path)
        self.assertIn("/terminal.js", home.text)
        self.assertNotIn('rel="stylesheet"', home.text)
        self.assertIn("body[data-ui=", home.text)
        self.assertEqual(home.text, c.get("/index.html").text)
        self.assertEqual(home.headers["cache-control"], "no-store")
        self.assertEqual(c.get("/v2/status").status_code, 200)
        self.assertEqual(c.get("/admin/").status_code, 404)
        self.assertEqual(c.post("/v2/session", json={}).status_code, 403)
        self.assertEqual(c.post(itinerary, data=form, headers=origin).headers["location"], itinerary)
        with patch.object(web_demo, "_LIFETIME", -1):
            self.assertIn("expiré", c.get("/").text)
            self.assertEqual(c.get("/v2/status").status_code, 401)
        with patch.object(main, "_render_auth", secrets.token_bytes(32)):
            self.assertEqual(c.get("/terminal.js").status_code, 401)

    def test_protected_service(self):
        script = """
import os
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import preparer_render

with patch.object(preparer_render, "YOLO", Path("preparer_render.py")), \\
        patch("services.terminal.speech.available", return_value=True), patch("services.terminal.speech.prewarm"):
    from services.main import app
    with TestClient(app, base_url='https://rihla-prive.onrender.com') as c:
        assert c.get('/health').json() == {"status": "ok", "mode": "simulation"}
        assert c.head('/health').status_code == 200
        assert c.get('/health').headers['x-rihla-release'] == 'a' * 12
        assert c.get('/', headers={'host':'other.onrender.com'}).status_code == 400
        assert c.get('/', headers={'x-forwarded-proto':'http'}).status_code == 403
        assert c.get('/', auth=('rihla','errone')).status_code == 401
        for path in ('/', '/terminal.js', '/vendor/vision/yunet-2023mar.bin', '/v2/status', '/v2/ticket/RX101.png', '/admin/',
                     '/v2/itinerary/' + 'a' * 24):
            result = c.get(path)
            assert result.status_code == 401 and result.headers['www-authenticate'].startswith('Basic ')
            assert result.headers['cache-control'] == 'no-store'
        for path in ('/health', '/v2/session', '/v2/vision/frame', '/v2/vision/proximity', '/v2/transcribe'):
            assert c.post(path, json={}).status_code == 401
        c.auth = ('rihla', os.environ['RIHLA_ACCESS_PASSWORD'])
        home = c.get('/')
        assert home.status_code == 200 and 'microphone=(self)' in home.headers['permissions-policy']
        status = c.get('/v2/status').json()
        assert all(status[k] for k in ('interactive','vision','transcription','scan','web_demo','auto_media'))
        assert not status['cloud_chat']
        assert status['preview_focus']
        with patch.dict(os.environ, RIHLA_AUTO_MEDIA="0", RIHLA_PREVIEW_FOCUS="0"):
            flags = c.get('/v2/status').json()
            assert not flags['auto_media'] and not flags['preview_focus']
        for asset in ('/direct.js','/portrait/07.webp','/portrait/20.webp','/framing-worker.js',
                      '/local-framing.js','/local-focus.js','/yunet.js','/vendor/vision/LICENSE'):
            assert c.get(asset).status_code == 200
        assert len(c.get('/vendor/vision/yunet-2023mar.bin').content) == 212416
        assert c.get('/admin/').status_code == c.get('/openapi.json').status_code == 404
        assert c.post('/v2/session', json={}).status_code == 403
        c.headers['X-Rihla'] = '1'
        assert c.post('/v2/session', json={'kiosk':'B01'}).json()['session_id']
"""
        subprocess.run([sys.executable, "-B", "-c", script], cwd=main.ROOT, check=True, timeout=45)
