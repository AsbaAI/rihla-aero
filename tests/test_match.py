"""Billets fictifs. Le sport ne sélectionne aucun vol et ne modifie aucune identité."""

import os
import secrets
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np
from fastapi.testclient import TestClient
from pydantic import ValidationError
import zxingcpp as zx

from services.main import app
from services.terminal.runtime import lab
from services.terminal.schemas import Match, Settings
from services.vision.ticket import read_ticket


EVENT = dict(team="Atlas", opponent="Rif", stadium="Stade démo", city="Casa", time="19 h")


def qr(text):
    code = zx.create_barcode(text, zx.BarcodeFormat.QRCode)
    return np.asarray(zx.write_barcode_to_image(code, scale=6))


class MatchContract(unittest.TestCase):
    def test_legacy_match_and_scores(self):
        original = Match(**EVENT)
        self.assertEqual((original.event_id, original.phase), ("MATCH01", "upcoming"))
        self.assertFalse(original.jersey)
        self.assertIsNone(original.team_score)
        final = Match(**EVENT, phase="finished", team_score=0, opponent_score=0)
        self.assertEqual(final.team_score, 0)
        with self.assertRaises(ValidationError):
            Match(**{**EVENT, "opponent": " atlas "})
        for invalid in (
            dict(phase="finished"), dict(team_score=1), dict(phase="ended"),
            dict(team_score=1, opponent_score=0), dict(phase="live", team_score=True, opponent_score=0),
            dict(phase="live", team_score=-1, opponent_score=0),
            dict(phase="live", team_score=1, opponent_score=100), dict(team_color="red"),
            dict(opponent_color="#000"), dict(jersey="yes"),
            dict(event_id="a1"), dict(event_id="A"), dict(event_id="A" * 17),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                Match(**EVENT, **invalid)

    def test_ambiguous_codes_and_no_ocr_on_invalid_marker(self):
        # Même identifiant dans les deux familles de billets.
        left, right = qr("RIHLA:MATCH:RX101"), qr("RX101")
        both = np.full((300, 560), 255, dtype=np.uint8)
        both[:left.shape[0], :left.shape[1]] = left
        both[:right.shape[0], 300:300 + right.shape[1]] = right
        self.assertEqual(len(zx.read_barcodes(both)), 2)
        with patch("services.vision.ticket.shutil.which", return_value="tesseract"), \
                patch("services.vision.ticket.subprocess.run") as ocr:
            self.assertEqual(read_ticket(both, ocr=True), (None, None))
            self.assertEqual(read_ticket(qr("RIHLA:MATCH:RX101?x"), ocr=True), (None, "match"))
            ocr.assert_not_called()


class MatchScanner(unittest.TestCase):
    def setUp(self):
        self.token = secrets.token_hex(20)
        self.enterContext(patch.dict(os.environ, RIHLA_USB_KIOSK="", RIHLA_FIDS_URL="",
                                     RIHLA_SETTINGS_PATH=":memory:", RIHLA_ADMIN_TOKEN=self.token))
        self.addCleanup(lab.configure, lab.settings)
        lab.configure(Settings(match=EVENT))
        self.client = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]

    def usb(self, code, status=200):
        response = self.client.post("/v2/vision/code", json={"session_id": self.sid, "code": code})
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def frame(self, image, status=200):
        response = self.client.post(
            "/v2/vision/frame?role=kiosk&scan=true", content=cv.imencode(".jpg", image)[1].tobytes(),
            headers={"Content-Type": "image/jpeg", "X-Session-ID": self.sid},
        )
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def test_scanner_does_not_change_flight_or_outfit(self):
        session = lab.sessions[self.sid]
        session.colors = ("red", "blue")
        self.client.post("/v2/route", json={"session_id": self.sid, "flight_code": "RX102"})
        lab.configure(Settings(match=Match(**EVENT, event_id="RX101")))
        self.assertEqual(self.usb("RX101"), {"flight_code": "RX101"})
        self.assertEqual(self.usb("RIHLA:MATCH:RX101"), {"flight_code": None, "match_id": "RX101"})
        result = self.frame(qr("RIHLA:MATCH:RX101"))
        self.assertIsNone(result["flight_code"])
        self.assertEqual(result["match_id"], "RX101")
        self.assertEqual(session.flight_code, "RX102")
        self.assertEqual(session.colors, ("red", "blue"))

    def test_real_admin_ticket_and_inactive_events(self):
        ticket = self.client.get("/v2/admin/match-ticket/MATCH01.png",
                                 headers={"Authorization": "Bearer " + self.token})
        self.assertEqual(ticket.status_code, 200)
        image = cv.imdecode(np.frombuffer(ticket.content, np.uint8), cv.IMREAD_GRAYSCALE)
        self.assertEqual(self.frame(image)["match_id"], "MATCH01")
        lab.configure(Settings(events=[EVENT]))
        self.assertEqual(self.usb("RIHLA:MATCH:MATCH01"), {"flight_code": None, "match_id": None})
        self.assertIsNone(self.frame(image)["match_id"])

    def test_malformed_and_other_match_ids_are_not_echoed(self):
        for code in ("RIHLA:MATCH:RX101", "rihla:match:match01", "RIHLA:MATCH:MATCH01 ",
                     "RIHLA:MATCH:MATCH01/PRIVATE", "RIHLA:MATCH:"):
            with self.subTest(code=code):
                self.assertEqual(self.usb(code), {"flight_code": None, "match_id": None})
                result = self.frame(qr(code))
                self.assertIsNone(result["match_id"])
                self.assertIsNone(result["flight_code"])
                self.assertNotIn("PRIVATE", str(result))

    def test_reconfiguration_during_frame_and_controls(self):
        def switch_event(*args, **kwargs):
            lab.configure(Settings(match=Match(**EVENT, event_id="OTHER")))
            return "MATCH01", "match"

        with patch("services.vision.engine.read_ticket", side_effect=switch_event):
            self.assertIsNone(self.frame(qr("RIHLA:MATCH:MATCH01"))["match_id"])
        for control in [dict(scan=False), dict(vision=False)]:
            lab.configure(Settings(match=EVENT, **control))
            self.usb("RIHLA:MATCH:MATCH01", 409)
            self.frame(qr("RIHLA:MATCH:MATCH01"), 409)
        lab.configure(Settings(match=EVENT, alert="staff"))
        self.usb("RIHLA:MATCH:MATCH01", 409)
        self.assertIsNone(self.client.get("/v2/status").json()["match"])
