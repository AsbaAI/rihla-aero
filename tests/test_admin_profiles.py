"""Profils opérateur isolés, publication d'un match et billet de démonstration."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from PIL import Image
import zxingcpp

from services import main
from services.terminal import api, presence
from services.terminal.config_store import ConfigStore, restore
from services.terminal.runtime import Lab
from services.terminal.schemas import Settings, Source


PUBLIC = dict(event_id="CUP01", team="Atlas", opponent="Lions", stadium="Stade démo",
              city="Rabat", time="19 h", phase="live", team_score=2, opponent_score=0)
DRAFT = dict(event_id="CUP02", team="Gazelles", opponent="Dauphins", stadium="Stade privé",
             city="Tanger", time="21 h")


class IsolatedProfile(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, RIHLA_DEMO="", RIHLA_USB_KIOSK="",
                                     RIHLA_FIDS_URL="", RIHLA_YOLO_ONNX="", RIHLA_LLM_URL=""))
        os.environ.pop("RIHLA_SETTINGS_PATH", None)
        self.lab = Lab()


class ProfileStore(IsolatedProfile):
    def test_switch_profile_and_restart_do_not_overwrite_disk(self):
        restore(self.lab, self.root)
        saved = self.lab.store
        self.lab.configure(Settings(voice=False))
        restarted = Lab()
        restore(restarted, self.root)
        self.assertNotEqual(restarted.revision, self.lab.revision)
        with patch.dict(os.environ, RIHLA_DEMO="1"):
            restore(self.lab, self.root)
            self.assertTrue(self.lab.settings.voice)
            self.assertFalse(saved.load().voice)
        with patch.dict(os.environ, RIHLA_SETTINGS_PATH=":memory:"):
            restore(self.lab, self.root)
            self.assertIsNone(self.lab.store)

    def test_separate_site_and_demo_profiles_and_restart(self):
        restore(self.lab, self.root)
        self.assertEqual(self.lab.settings, Settings())
        self.assertFalse(self.lab.store.path.exists())
        self.lab.new("B01", "fr")
        cfg = Settings(zone_labels={"B01": "الاستقبال"}, events=[DRAFT], match=PUBLIC)
        self.lab.configure(cfg)
        site = self.root / "local" / "site.json"
        self.assertEqual(json.loads(site.read_bytes()), cfg.model_dump())
        with patch.dict(os.environ, RIHLA_DEMO="1"):
            demo = Lab()
            restore(demo, self.root)
            self.assertEqual(demo.settings, Settings())
            demo.configure(Settings(voice=False))
            self.assertFalse(ConfigStore(site.with_name("demo.json")).load().voice)
        restarted = Lab()
        restore(restarted, self.root)
        self.assertEqual(restarted.settings, cfg)
        self.assertFalse(restarted.sessions)
        self.assertFalse(restarted.totals)

    def test_memory_mode_never_writes(self):
        with patch.dict(os.environ, RIHLA_SETTINGS_PATH=":memory:"):
            restore(self.lab, self.root)
            self.lab.configure(Settings(voice=False))
        self.assertFalse(self.lab.snapshot()["persistent"])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_external_engines_unavailable_on_restart(self):
        path = self.root / "custom" / "profile.json"
        stored = Settings(llm=True, llm_model="local", model="yolo", threshold=7)
        ConfigStore(path).write(stored)
        with patch.dict(os.environ, RIHLA_SETTINGS_PATH=str(path)):
            restore(self.lab, self.root)
        self.assertEqual(self.lab.settings, Settings(threshold=7))
        self.assertEqual(ConfigStore(path).load(), stored)

    def test_corrupt_or_invalid_file_is_never_silently_replaced(self):
        path = self.root / "bad.json"
        for raw in (b"{", b'{"threshold":0}', b'{"voice":true,"session_id":"invalid"}'):
            with self.subTest(raw=raw), patch.dict(os.environ, RIHLA_SETTINGS_PATH=str(path)):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    restore(self.lab, self.root)
                self.assertIsNone(self.lab.store)
                self.assertEqual(path.read_bytes(), raw)


class AdminProfiles(IsolatedProfile):
    def setUp(self):
        super().setUp()
        key = secrets.token_hex(20)
        self.headers = {"Authorization": "Bearer " + key}
        self.enterContext(patch.dict(os.environ, RIHLA_ADMIN_TOKEN=key))
        for module in (main, api, presence):
            self.enterContext(patch.object(module, "lab", self.lab))
        self.enterContext(patch.object(api, "face_available", return_value=False))
        restore(self.lab, self.root)
        self.client = self.enterContext(TestClient(main.app, headers={"X-Rihla": "1"}))

    def configure(self, status=200, expected=None, **changes):
        headers = self.headers.copy()
        if expected is not None:
            headers["If-Match"] = str(expected)
        body = {**self.lab.settings.model_dump(), **changes}
        response = self.client.post("/v2/admin/config", json=body, headers=headers)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def overview(self):
        response = self.client.get("/v2/admin/overview", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_journey_preferences_keep_sessions_and_capabilities_separate(self):
        def status():
            return self.client.get("/v2/status").json()

        defaults = dict(voice_style="marin", voice_rate=100, zellige=5, comfort=True,
                        offer_comfort=False, gestures=True, presence_ms=400)
        current = status()
        self.assertEqual({k: current[k] for k in defaults}, defaults)
        sid = self.lab.new("B01", "fr")
        changes = dict(voice_style="system", voice_rate=75, zellige=0, comfort=False,
                       offer_comfort=True, gestures=True, presence_ms=2000)
        self.assertFalse(self.configure(**changes)["restart_sources"])
        self.assertIn(sid, self.lab.sessions)
        current = status()
        self.assertEqual({k: current[k] for k in changes}, {**changes, "offer_comfort": False})
        self.assertTrue(self.lab.store.load().offer_comfort)
        self.configure(comfort=True, vision=False)
        self.assertFalse(status()["gestures"])
        self.assertTrue(status()["offer_comfort"])
        self.configure(vision=True)
        self.assertTrue(status()["gestures"])

    def test_invalid_journey_settings_leave_profile_unchanged(self):
        revision = self.lab.revision
        for invalid in (
            {"presence_ms": 199}, {"presence_ms": 2001}, {"presence_ms": "400"},
            {"voice_rate": 74}, {"voice_rate": 121}, {"voice_rate": False},
            {"voice_style": "other"}, {"zellige": -1}, {"zellige": 7}, {"zellige": 0.5},
            {"gestures": 1}, {"comfort": "false"}, {"offer_comfort": 0},
        ):
            with self.subTest(invalid=invalid):
                self.configure(422, **invalid)
        self.assertEqual(self.lab.revision, revision)

    def test_status_matches_presence_sensor_with_custom_arrival_delay(self):
        self.configure(presence_ms=1200)
        sensor = Mock()
        sensor.status.return_value = {"status": "running"}
        self.lab.captures["kiosk"] = (sensor, Source(source="01", role="kiosk"))

        def seen(elapsed, present=True):
            self.lab.latest["kiosk"] = {"at": 100 + elapsed, "kiosk": "B01", "present": present}
            with patch.object(self.lab, "background", side_effect=lambda key: self.lab.latest.get(key, {})):
                response = self.client.get("/v2/status").json()
                self.assertEqual(response["presence_ms"], 1200)
                self.assertEqual(response["present"], main.app.state.presence.read("B01") == "present")
                return response["present"]

        self.assertFalse(seen(0))
        self.assertFalse(seen(.6))
        self.assertTrue(seen(1.2))
        self.assertTrue(seen(2, False))
        self.assertTrue(seen(2.7, False))
        self.assertFalse(seen(2.8, False))

    def test_leisure_thresholds_apply_to_active_kiosk_without_restart(self):
        sid = self.lab.new("B01", "fr")

        def route(code="RX101", **choices):
            response = self.client.post("/v2/route", json={
                "session_id": sid, "flight_code": code, **choices,
            })
            self.assertEqual(response.status_code, 200)
            return response.json()["payload"]

        self.assertEqual(route(shop=True)["coupon"], "shop")
        self.assertEqual(route("RX103")["timing"], "TIGHT")
        saved = self.configure(priority_minutes=5, shopping_minutes=60, coffee_minutes=60,
                               coupon_minutes=8)
        self.assertFalse(saved["restart_sources"])
        self.assertEqual(self.lab.store.load(), self.lab.settings)
        self.assertEqual(self.overview()["settings"]["shopping_minutes"], 60)
        self.assertEqual(route("RX103")["timing"], "NORMAL")
        for activity in ("coffee", "shop"):
            p = route(**{activity: True})
            self.assertEqual(p["duration_min"], 30)
            self.assertNotIn("coupon", p)

    def test_departure_orientation_is_local_to_the_selected_kiosk(self):
        def status(kiosk):
            response = self.client.get("/v2/status", params={"kiosk": kiosk})
            self.assertEqual(response.status_code, 200)
            data = response.json()
            return data["orientation"], data["arrow_seconds"], data["arrow_size"]

        self.assertEqual(status("B01"), (0, 3, 100))
        self.assertEqual(status("B02"), (0, 3, 100))
        session = self.lab.new("B01", "fr")
        # Un profil historique ne doit pas prolonger la flèche au-delà de trois secondes.
        saved = self.configure(orientation={"B01": 90, "B02": 270, "B03": 180}, arrow_seconds=12, arrow_size=125)
        self.assertFalse(saved["restart_sources"])
        self.assertIn(session, self.lab.sessions)
        self.assertEqual(status("B01"), (90, 3, 125))
        self.assertEqual(status("B02"), (270, 3, 125))
        self.assertEqual(status("B03"), (180, 3, 125))
        self.assertEqual(self.lab.store.load(), self.lab.settings)
        self.configure(orientation={"B02": 180}, arrow_seconds=0, arrow_size=60)
        self.assertEqual(status("B01"), (0, 0, 60))
        self.assertEqual(status("B02"), (180, 0, 60))

    def test_invalid_orientation_or_arrow_preferences_are_rejected(self):
        revision = self.lab.revision
        for invalid in (
            *({"orientation": {"B01": v}} for v in (False, -90, 45, 360, "90")),
            {"orientation": {"B04": 90}},
            {"arrow_seconds": -1}, {"arrow_seconds": 13}, {"arrow_seconds": 1.5},
            {"arrow_size": 59}, {"arrow_size": 126},
        ):
            with self.subTest(invalid=invalid):
                self.configure(422, **invalid)
        self.assertEqual(self.lab.revision, revision)

    def test_if_match_rejects_stale_write_without_overwriting_new_values(self):
        overview = self.overview()
        self.assertTrue(overview["persistent"])
        revision = overview["revision"]
        current = self.configure(expected=revision, voice=False)["revision"]
        self.assertEqual(current, revision + 1)
        stale = self.configure(409, expected=revision, voice=True, threshold=9)
        self.assertEqual(stale["detail"], "CONFIG_CHANGED")
        self.assertEqual(self.overview()["revision"], current)
        self.assertEqual(self.lab.settings, Settings(voice=False))
        self.assertEqual(self.lab.store.load(), self.lab.settings)
        self.configure(expected=current, threshold=8)
        self.assertEqual(self.lab.store.load(), Settings(voice=False, threshold=8))

    def test_two_consoles_cannot_both_commit_the_same_revision(self):
        revision = self.overview()["revision"]
        headers = {**self.headers, "If-Match": str(revision)}

        def submit(threshold):
            response = self.client.post("/v2/admin/config", json={"threshold": threshold},
                                        headers=headers)
            return response.status_code, threshold

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = dict(workers.map(submit, (5, 9)))
        self.assertEqual(set(results), {200, 409})
        self.assertEqual(self.lab.revision, revision + 1)
        self.assertEqual(self.lab.settings.threshold, results[200])
        self.assertEqual(self.lab.store.load(), self.lab.settings)

    def test_failed_replacement_leaves_live_state_and_original_file_intact(self):
        revision = self.configure(match=PUBLIC, events=[DRAFT])["revision"]
        previous = self.lab.settings.model_copy(deep=True)
        sid = self.lab.new("B02", "ar")
        path = self.lab.store.path
        original = path.read_bytes()
        with patch("services.terminal.config_store.os.replace", side_effect=PermissionError):
            response = self.configure(503, expected=revision, alert="paused", vision=False)
        self.assertEqual(response, {"detail": "CONFIG_WRITE_FAILED"})
        self.assertEqual(self.lab.settings, previous)
        self.assertEqual(self.lab.revision, revision)
        self.assertEqual(self.lab.get(sid).epoch, 0)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_catalogue_is_private_and_only_published_match_reaches_passengers(self):
        self.configure(events=[DRAFT])
        self.assertIsNone(self.client.get("/v2/status").json()["match"])
        self.configure(match=PUBLIC)
        settings = self.overview()["settings"]
        self.assertEqual(settings["events"][0]["event_id"], "CUP02")
        for kiosk in ("B01", "B02"):
            status = self.client.get("/v2/status", params={"kiosk": kiosk})
            self.assertEqual(status.json()["match"], settings["match"])
            self.assertNotIn("events", status.json())
            self.assertNotIn("CUP02", status.text)
            self.assertNotIn("Gazelles", status.text)
        sid = self.lab.new("B01", "fr")
        reply = self.client.post("/v2/ask", json={"session_id": sid, "text": "Où se joue le match ?"})
        self.assertIn("Atlas", reply.json()["message"])
        self.assertNotIn("Gazelles", reply.text)
        self.configure(alert="staff")
        self.assertIsNone(self.client.get("/v2/status").json()["match"])

    def test_qr_is_admin_only_and_revoked_on_publication_change_or_alert(self):
        url = "/v2/admin/match-ticket/CUP01.png"
        self.configure(match=PUBLIC, events=[DRAFT])
        self.assertEqual(self.client.get(url).status_code, 401)
        draft = "/v2/admin/match-ticket/CUP02.png"
        self.assertEqual(self.client.get(draft, headers=self.headers).status_code, 404)
        response = self.client.get(url, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["cache-control"], "no-store")
        with Image.open(BytesIO(response.content)) as image:
            code = zxingcpp.read_barcode(image.convert("L"))
        self.assertIsNotNone(code)
        self.assertEqual(code.format, zxingcpp.BarcodeFormat.QRCode)
        self.assertEqual(code.text, "RIHLA:MATCH:CUP01")
        self.configure(match=DRAFT, events=[PUBLIC])
        self.assertEqual(self.client.get(url, headers=self.headers).status_code, 404)
        self.assertEqual(self.client.get(draft, headers=self.headers).status_code, 200)
        self.configure(alert="paused")
        self.assertEqual(self.client.get(draft, headers=self.headers).status_code, 404)

    def test_duplicate_codes_invalid_scores_and_thirteenth_match_are_rejected(self):
        # Un catalogue valide et multilingue peut dépasser 8 Kio en UTF-8.
        fields = {"team": "أ" * 70, "opponent": "ب" * 70, "stadium": "ج" * 70,
                  "city": "د" * 70, "time": "هـ" * 35}
        events = [{**fields, "event_id": f"D{i:02}"} for i in range(12)]
        revision = self.configure(match=PUBLIC, events=events[:11])["revision"]
        for invalid in (
            {"events": [DRAFT, DRAFT]},
            {"events": [{**DRAFT, "event_id": "CUP01"}]},
            {"events": events},
            {"match": {**PUBLIC, "event_id": "bad/id"}},
            {"match": {**PUBLIC, "team_score": None}},
            {"match": {**DRAFT, "phase": "finished"}},
        ):
            with self.subTest(invalid=invalid):
                self.configure(422, **invalid)
        self.assertEqual(self.lab.revision, revision)
        self.assertEqual(self.lab.store.load(), Settings(match=PUBLIC, events=events[:11]))
