"""Reprise temporaire. Images synthétiques, horloges contrôlées et aucun modèle requis."""

import os
import time
import unittest
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from services.main import app
from services.terminal.runtime import lab
from services.terminal.schemas import Match, Settings


class Reprise(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, RIHLA_FIDS_URL="", RIHLA_LLM_URL=""))
        lab.configure(Settings())
        lab.errors.clear()
        self.c = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.open()
        buf = BytesIO()
        Image.new("RGB", (640, 360), "blue").save(buf, "JPEG")
        self.jpeg = buf.getvalue()

    def post(self, path, expected=200, **data):
        res = self.c.post("/v2/" + path, json=data)
        self.assertEqual(res.status_code, expected, res.text)
        return res.json()

    def open(self, kiosk="B01"):
        return self.post("session", kiosk=kiosk)["session_id"]

    def issue(self, sid=None, **options):
        sid = sid or self.sid
        self.post("route", session_id=sid, flight_code="RX101", accessible=True)
        return self.post("transfer", session_id=sid, remember=True, **options)

    def image(self, sid, args="attention=true&outfit=true", expected=200, raw=None):
        res = self.c.post(
            "/v2/vision/frame?" + args,
            content=raw or self.jpeg,
            headers={"Content-Type": "image/jpeg", "X-Session-ID": sid},
        )
        self.assertEqual(res.status_code, expected, res.text)
        return res.json()

    def face(self, sid, colors=True):
        # Seule la localisation du visage est simulée. La montre, le JPEG,
        # les couleurs, l’API et les règles de transfert passent par le code réel.
        with (
            patch("services.vision.attention.verify"),
            patch("services.vision.attention.cv.FaceDetectorYN"),
            patch(
                "services.vision.attention.Attention._detect",
                return_value=[((270, 65, 90, 90), True)],
            ),
            patch("services.vision.attention.monotonic") as clock,
        ):
            for i in range(9):
                clock.return_value = i / 2
                result = self.image(sid, "attention=true&outfit=" + str(colors).lower())
                self.assertEqual(result["ready"], i == 8)
                self.assertEqual(result["elapsed_ms"], i * 500)
                self.assertEqual(
                    set(result), {"state", "elapsed_ms", "ready", "hint", "outfit"}
                )
                if i < 8:
                    self.assertFalse(result["hint"] or result["outfit"])
            return result

    def test_reuse_expire_at_absolute_deadline(self):
        start = time.monotonic()
        issued = self.issue(lang="ar", large=True, audio=True)
        key = issued["code"]
        self.assertEqual((len(key), issued["expires_in"]), (12, 43200))
        end, snapshot = lab.passes[key]
        self.assertAlmostEqual(end - start, 43200, delta=3)
        self.assertEqual(snapshot.flight, "RX101")
        self.post("resume", 404, kiosk="B01", code=key)
        r = self.post("resume", kiosk="B02", code=key)
        self.assertEqual(r["lang"], "ar")
        self.assertTrue(r["accessible"] and r["large"] and r["audio"])
        # Revenir à 11 h 59 min 59 s, sans repousser l'expiration initiale.
        deadline = time.monotonic() + 1
        lab.passes[key] = (deadline, snapshot)
        r2 = self.post("resume", kiosk="B02", code=key)
        self.assertLessEqual(r2["remaining_ms"], 1000)
        self.assertEqual(lab.passes[key][0], deadline)
        self.assertNotIn(r["session_id"], lab.sessions)
        self.assertEqual(
            self.post("ask", session_id=r2["session_id"], text="Where is my gate?")[
                "flight_code"
            ],
            "RX101",
        )
        lab.passes[key] = (time.monotonic(), snapshot)
        self.post("resume", 404, kiosk="B02", code=key)
        self.assertNotIn(r2["session_id"], lab.sessions)
        self.assertNotIn(key, lab.passes)

    def test_wall_expiry_and_forget(self):
        code = self.issue()["code"]
        sid = self.post("resume", kiosk="B02", code=code)["session_id"]
        deadline, saved = lab.passes[code]
        lab.passes[code] = (deadline, replace(saved, until=time.time() - 1))
        self.post("ask", 410, session_id=sid, text="Bonjour")
        self.assertNotIn(code, lab.passes)
        code = self.issue(self.open())["code"]
        self.post("forget", code=code)
        self.post("forget", code=code)
        self.post("resume", 404, kiosk="B02", code=code)

    def test_service_survives_thanks(self):
        self.post("route", session_id=self.sid, poi="poi.prayer")
        self.post("ask", session_id=self.sid, text="Merci")
        self.post("transfer", 409, session_id=self.sid)
        code = self.post("transfer", session_id=self.sid, remember=True)["code"]
        r = self.post("resume", kiosk="B02", code=code)
        self.assertIsNone(r["flight_id"])
        self.assertEqual(r["poi"], "poi.prayer")
        plan = self.post("route", session_id=r["session_id"], poi=r["poi"])
        self.assertEqual(plan["payload"]["node_ids"][0], "node.checkin")

    def test_no_colors_without_two_permissions(self):
        self.assertFalse(self.face(self.sid, False)["outfit"])
        self.assertFalse(self.issue(outfit=True)["outfit"])
        sid = self.open()
        self.assertTrue(self.face(sid)["outfit"])
        self.post("transfer", 422, session_id=sid, outfit=True)
        self.assertFalse(self.issue(sid)["outfit"])
        self.assertTrue(all(v.colors is None for _, v in lab.passes.values()))

    def test_single_hint_requires_code_and_duplicates_suppress(self):
        self.assertTrue(self.face(self.sid)["outfit"])
        self.image(self.sid, expected=409)
        code = self.issue(outfit=True)["code"]
        sid = self.open("B02")
        self.assertTrue(self.face(sid)["hint"])
        self.assertIsNone(lab.sessions[sid].colors)
        self.assertIsNone(lab.sessions[sid].flight_code)
        self.assertNotIn(code, str(lab.snapshot()))
        self.assertNotIn("blue", str(lab.snapshot()))
        other = self.open()
        self.face(other)
        self.issue(other, outfit=True)
        self.assertFalse(self.face(self.open("B02"))["hint"])
        self.assertEqual(
            self.post("resume", kiosk="B02", code=code)["flight_code"], "RX101"
        )
        self.post("forget", code=code)
        self.assertTrue(all(s.pass_code != code for s in lab.sessions.values()))

    def test_opt_in_hint_b03_is_not_a_login(self):
        start = lab.totals.copy()
        self.face(self.sid)
        self.issue(outfit=True, journey=True)
        sid = self.open("B03")
        self.assertTrue(self.face(sid)["hint"])
        self.assertFalse(self.face(self.open("B03"), False)["hint"])
        self.assertIsNone(lab.sessions[sid].flight_code)
        self.assertIsNone(lab.sessions[sid].colors)
        self.assertEqual(lab.totals["outfit_trials"] - start["outfit_trials"], 1)
        self.assertEqual(lab.totals["outfit_hints"] - start["outfit_hints"], 1)

    def test_front_camera_optional_hints(self):
        match = Match(team="Atlas", opponent="Rif", stadium="Stade", city="Casa",
                      time="19 h", jersey=True, opponent_color="#0000FF")
        lab.configure(Settings(match=match))
        with (
            patch.dict(os.environ, RIHLA_DEMO="1", RIHLA_AGE_DEMO="1"),
            patch("services.vision.attention.verify"),
            patch("services.vision.attention.cv.FaceDetectorYN"),
            patch("services.vision.attention.Attention._detect",
                  return_value=[((270, 65, 90, 90), True)]),
            patch("services.vision.attention.monotonic") as clock,
            patch("essai_age.MODEL") as model,
            patch("essai_age.suggest_comfort", return_value=True) as suggest,
        ):
            model.is_file.return_value = True
            self.image(self.sid, "age_opt_in=true", 409)
            for demo, enable, accept, expected in (
                ("0", "1", True, False), ("1", "0", True, False),
                ("1", "1", False, False), ("1", "1", True, True),
            ):
                os.environ.update(RIHLA_DEMO=demo, RIHLA_AGE_DEMO=enable)
                sid = self.open()
                suggest.reset_mock()
                for i in range(9):
                    clock.return_value = i / 2
                    event = self.image(sid, "attention=true&age_opt_in=" + str(accept).lower())
                    if i < 8:
                        suggest.assert_not_called()
                        self.assertNotIn("jersey_hint", event)
                        self.assertNotIn("comfort_hint", event)
                self.assertEqual(event["jersey_hint"], {"event_id": "MATCH01", "side": "opponent"})
                self.assertEqual(event.get("comfort_hint", False), expected)
                self.assertEqual(suggest.call_count, int(expected))
                self.assertEqual(lab.sessions[sid].engines, {"greeted": True})
                self.assertIsNone(lab.sessions[sid].colors)
                self.image(sid, "attention=true&age_opt_in=true", 409)
                self.assertEqual(suggest.call_count, int(expected))

    def test_isolate_modes_reset_and_exercise(self):
        for mode in (
            "attention=true&scan=true",
            "attention=true&role=corridor",
            "outfit=true",
        ):
            self.image(self.sid, mode, 409)
        with patch("services.vision.attention.verify", side_effect=ValueError):
            self.image(self.sid, expected=503)
        self.face(self.sid)
        self.post("vision/reset", session_id=self.sid)
        self.assertFalse(lab.sessions[self.sid].engines)
        code = self.issue(outfit=True)["code"]
        lab.configure(Settings(alert="paused"))
        self.assertNotIn(code, lab.passes)
        self.post("resume", 409, kiosk="B02", code=code)
        lab.configure(Settings(vision=False))
        self.image(self.open(), expected=409)

    def test_short_codes_keep_capacity(self):
        code = self.issue()["code"]
        for i in range(95):
            lab.passes[f"p{i}"] = lab.passes[code]
        sid = self.open()
        self.post("route", session_id=sid, flight_code="RX101")
        self.post("transfer", 429, session_id=sid, remember=True)
        short = self.post("transfer", session_id=sid)
        self.assertEqual((len(short["code"]), short["expires_in"]), (6, 180))
        self.assertFalse(short["outfit"])
