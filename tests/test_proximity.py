"""Veille privée, sans flux réel ni empreinte d'un voyageur."""

import os
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np
from fastapi.testclient import TestClient

import preparer_visage
from services import main, web_demo
from services.terminal import api
from services.terminal.runtime import Lab
from services.vision import proximity


def face(width, cx=150, cy=150):
    return [cx - width / 2, cy - width / 2, width, width,
            cx - width / 4, cy, cx + width / 4, cy]


def blank(size=300):
    return cv.imencode(".jpg", np.zeros((size, size, 3), np.uint8))[1].tobytes()


class Proximity(unittest.TestCase):
    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_distances_and_calibration(self):
        # À 1 m sur une vignette carrée de 300 pixels, le visage mesure 60 px.
        for width, expected in [
            (19, "away"), (20, "far"), (29, "far"), (30, "middle"),
            (39, "middle"), (40, "near"), (120, "near"),
        ]:
            self.assertEqual(proximity._zone([face(width)], 300, 300), expected)
        with patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.25"):
            self.assertEqual(proximity._zone([face(40)], 300, 300), "middle")
        for value in ["nan", "inf", "0", "-1", "0.7", "inconnu"]:
            with patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M=value), self.assertRaises(RuntimeError):
                proximity._zone([face(40)], 300, 300)

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_off_axis_profile_and_background(self):
        profile = face(80)
        profile[6] = profile[4] + 10
        for faces in [None, [], [face(80, cx=255)], [face(80, cy=25)], [profile]]:
            self.assertEqual(proximity._zone(faces, 300, 300), "away")
        self.assertEqual(proximity._zone([face(20), face(80)], 300, 300), "near")

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_distinguish_foreground_group_from_a_passerby(self):
        first = face(66, cx=105)
        self.assertEqual(proximity._zone([first, face(60, cx=190)], 300, 300), "group")
        self.assertEqual(proximity._zone([first, face(20, cx=190)], 300, 300), "near")
        self.assertEqual(proximity._zone([face(80, cy=278)], 300, 300), "away")
        profile = first + [135, 160, 93, 173, 113, 173, .92]
        self.assertEqual(proximity._zone([profile], 300, 300), "away")

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_kit_vote_needs_one_near_person(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        data = np.zeros((300, 300, 3), np.uint8)
        data[190:260, 100:200] = (45, 39, 193)
        data[190:260, 125:136] = (65, 98, 0)
        raw = cv.imencode(".jpg", data)[1].tobytes()
        for faces, expected in [([face(60)], "team"), ([face(60), face(20)], None),
                                ([face(60), face(55, cx=80)], None), ([face(30)], None)]:
            detector.detect.return_value = None, faces
            self.assertEqual(proximity.detect_zone(raw, "MA,ES")["side"], expected)
        for pair in ("XX,ES", "ES,ES", "MA", "MA,ES,PT"):
            with self.assertRaises(ValueError):
                proximity.detect_zone(raw, pair)

    def test_parallel_requests_do_not_queue(self):
        with proximity._lock, self.assertRaises(BlockingIOError):
            proximity.detect_zone(blank())
        with patch.object(proximity, "_detector", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            proximity.detect_zone(blank())
        with self.assertRaises(ValueError):
            proximity.detect_zone(blank(449))
        self.assertFalse(proximity._lock.locked())

    @unittest.skipUnless(preparer_visage.DEFAULT.is_file(), "Modèle YuNet facultatif")
    def test_blank_with_real_yunet(self):
        with patch("preparer_visage.urlopen") as request:
            for size in (448, 320):
                self.assertEqual(proximity.detect_zone(blank(size)), "away")
            request.assert_not_called()

    def test_private_endpoint(self):
        with patch.dict(os.environ, {}, clear=True):
            lab = Lab()
            web_demo.configure(lab, interactive=True)
        for module in (main, api):
            self.enterContext(patch.object(module, "lab", lab))
        for key in ("web_demo", "interactive"):
            self.enterContext(patch.object(main.app.state, key, True))
        client = self.enterContext(TestClient(main.app))
        path = "/v2/vision/proximity"

        def send(raw=b"x", **headers):
            return client.post(path, content=raw, headers={
                "X-Rihla": "1", "Content-Type": "image/jpeg", **headers,
            })

        with patch.object(main.app.state, "interactive", False):
            self.assertEqual(send().status_code, 404)
            self.assertFalse(client.get("/v2/status").json()["proximity"])
        with patch.object(api, "face_available", return_value=True):
            self.assertTrue(client.get("/v2/status").json()["proximity"])
        with patch.object(api, "face_available", return_value=False):
            self.assertFalse(client.get("/v2/status").json()["proximity"])
        self.assertEqual(send(**{"X-Rihla": ""}).status_code, 403)
        self.assertEqual(send(**{"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(send(**{"Content-Type": "image/gif"}).status_code, 415)
        self.assertEqual(send(b"x" * 131073).status_code, 413)
        self.assertEqual(send().status_code, 422)
        with patch.object(proximity, "detect_zone", return_value="near") as detect:
            packet = blank()
            response = send(packet)
            detect.assert_called_once_with(packet)
            self.assertEqual(response.json(), {"zone": "near"})
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertFalse(lab.sessions or lab.totals)
        with patch.object(proximity, "detect_zone", return_value={"zone": "near", "side": "opponent"}) as detect:
            response = client.post(path + "?kits=MA%2CES", content=packet, headers={
                "X-Rihla": "1", "Content-Type": "image/jpeg"})
            detect.assert_called_once_with(packet, "MA,ES")
            self.assertEqual(response.json(), {"zone": "near", "side": "opponent"})
        for exc, status in [(BlockingIOError, 429), (RuntimeError, 503)]:
            with patch.object(proximity, "detect_zone", side_effect=exc):
                self.assertEqual(send().status_code, status)
        with patch.object(lab, "settings", lab.settings.model_copy(update={"vision": False})):
            self.assertEqual(send().status_code, 409)
