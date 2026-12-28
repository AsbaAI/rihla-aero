"""Validation du profil Render protégé sans télécharger les modèles en CI."""

import os
import secrets
import subprocess
import sys
import unittest
from unittest.mock import patch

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
        for path in ('/', '/terminal.js', '/v2/status', '/v2/ticket/RX101.png', '/admin/',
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
        with patch.dict(os.environ, RIHLA_AUTO_MEDIA="0"):
            assert not c.get('/v2/status').json()['auto_media']
        for asset in ('/direct.js','/portrait/07.webp','/portrait/20.webp'):
            assert c.get(asset).status_code == 200
        assert c.get('/admin/').status_code == c.get('/openapi.json').status_code == 404
        assert c.post('/v2/session', json={}).status_code == 403
        c.headers['X-Rihla'] = '1'
        assert c.post('/v2/session', json={'kiosk':'B01'}).json()['session_id']
"""
        subprocess.run([sys.executable, "-B", "-c", script], cwd=main.ROOT, check=True, timeout=45)
