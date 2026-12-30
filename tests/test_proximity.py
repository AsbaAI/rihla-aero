"""Veille privée, sans flux réel ni empreinte d'un voyageur."""

import os
from pathlib import Path
import shutil
import subprocess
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
    @unittest.skipUnless(shutil.which("node"), "Node.js nécessaire pour la caméra locale")
    def test_mobile_framing(self):
        # La même image de démo sans masque puis avec une occultation simulée.
        source = Path(__file__).resolve().parents[1] / "apps/terminal/portrait/01.webp"
        image = cv.resize(cv.imread(str(source)), (224, 280))[:224]
        frame = cv.cvtColor(image, cv.COLOR_BGR2RGBA)
        clear = frame.tobytes()
        mask = np.array([[93, 83], [114, 78], [135, 83], [132, 102], [114, 109], [96, 102]])
        cv.fillConvexPoly(frame, mask, (90, 175, 205, 255))
        subprocess.run(["node", str(Path(__file__).with_name("local-framing.test.mjs")), "--fixtures"],
                       input=clear + frame.tobytes(), check=True, timeout=20)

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
    def test_front_speaker_between_bystanders(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        front = face(60) + [150, 157, 140, 169, 160, 170, .93]
        left, right = face(53, cx=50), face(56, cx=248)
        for scene in [[left, front, right], [front, left], [right, front]]:
            detector.detect.return_value = None, scene
            for kits in [None, "MA,ES"]:
                self.assertEqual(proximity.detect_zone(blank(), kits), {
                    "zone": "focus", "side": None, "frame": [.4, .4, .2, .2],
                })
        for scene in [[left, right], [front, face(58, cx=206)], [front, face(80, cx=255)],
                      [face(60, cx=122), face(60, cx=179)], [face(50, cx=100), right]]:
            self.assertEqual(proximity._zone(scene, 300, 300), "group")
        self.assertEqual(proximity._zone([face(60, cx=65)], 300, 300), "away")

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_mouth_framing_only_for_the_selected_speaker(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        front = face(60) + [150, 157, 140, 169, 160, 170, .93]
        bystander = face(53, cx=50) + [50, 156, 38, 162, 62, 162, .97]
        raw = blank()
        crop = {"frame": [.4, .4, .2, .2], "mouth": [.275, .675, .45, .25],
                "close": True, "distance": 1.0, "covered": False}
        for scene, zone in [([front], "near"), ([front, face(20)], "near"), ([bystander, front], "focus"),
                            ([front, bystander], "focus")]:
            detector.detect.return_value = None, scene
            result = {"zone": zone, **crop}
            if zone == "focus":
                result["side"] = None
                result["candidates"] = [crop]
            self.assertEqual(proximity.detect_zone(raw, framing=True), result)
            self.assertEqual(proximity.detect_zone(raw, "MA,ES", framing=True),
                             {**result, "side": None})
        for scene, zone in [([], "away"), ([face(20)], "far"), ([face(35)], "middle")]:
            detector.detect.return_value = None, scene
            self.assertEqual(proximity.detect_zone(raw, framing=True), zone)
            self.assertEqual(proximity.detect_zone(raw, "MA,ES", framing=True),
                             {"zone": zone, "side": None})

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_mouth_window_optional_without_reliable_landmarks(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        # Aucun point communiqué, même si le visage est suffisamment net.
        for parts in [[], [140, 169, 160, 170, .87], [149, 169, 154, 170, .96],
                      [128, 169, 144, 170, .96], [140, 164, 160, 175, .96]]:
            detector.detect.return_value = None, [face(60) + ([150, 157] + parts if parts else [])]
            self.assertEqual(proximity.detect_zone(blank(), framing=True),
                             {"zone": "near", "frame": [.4, .4, .2, .2], "close": True, "distance": 1.0, "covered": False})

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_speech_distance_is_calibrated_separately_from_welcome(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        raw = blank()
        for width, close in [(40, False), (54, False), (55, True), (60, True), (90, True)]:
            detector.detect.return_value = None, [face(width)]
            self.assertEqual(proximity.detect_zone(raw), "near")
            result = proximity.detect_zone(raw, framing=True)
            self.assertIs(result["close"], close)
            self.assertIs(result["covered"], False)
        with patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.25"):
            detector.detect.return_value = None, [face(60)]
            self.assertIs(proximity.detect_zone(raw, framing=True)["close"], False)

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_face_against_the_screen_is_kept_when_eyes_and_mouth_are_visible(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        # À 25 cm environ, le front et le menton dépassent de la vignette.
        box = [15, -30, 270, 340, 90, 110, 210, 110, 150, 170, 105, 230, 195, 230, .9]
        detector.detect.return_value = None, [box]
        result = proximity.detect_zone(blank(), framing=True)
        self.assertEqual(result["zone"], "near")
        self.assertIs(result["close"], True)
        self.assertLess(result["distance"], .3)
        left, top, width, height = result["frame"]
        self.assertTrue(min(left, top) >= 0 and left + width <= 1 and top + height <= 1)
        # Bouche hors champ : le visage n'est pas exploitable.
        cut = [*box[:11], 310, box[12], 310, .9]
        detector.detect.return_value = None, [cut]
        self.assertNotEqual(proximity.detect_zone(blank(), framing=True), result)

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_group_only_returns_close_frontal_candidates_in_spatial_order(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        raw = blank()
        left, right = face(60, 110), face(60, 190)
        profile = face(60)
        profile[6] = profile[4] + 8
        scene = [left, right, face(68, 45), face(52), profile]
        for faces in (scene, scene[::-1]):
            detector.detect.return_value = None, faces
            self.assertEqual(proximity.detect_zone(raw), "group")
            result = proximity.detect_zone(raw, framing=True)
            self.assertEqual(result, {"zone": "group", "candidates": [
                {"frame": [.2667, .4, .2, .2], "close": True, "distance": 1.0, "covered": False},
                {"frame": [.5333, .4, .2, .2], "close": True, "distance": 1.0, "covered": False},
            ]})
        detector.detect.return_value = None, [face(60, cx) for cx in (90, 130, 170, 200)]
        self.assertEqual(len(proximity.detect_zone(raw, framing=True)["candidates"]), 3)
        detector.detect.return_value = None, [face(45), profile]
        self.assertEqual(proximity.detect_zone(raw, framing=True), {"zone": "group", "candidates": []})
        detector.detect.return_value = None, scene + [[1, 2]]
        self.assertEqual(proximity.detect_zone(raw, framing=True), "away")

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_occlusion_requires_a_broad_edge_above_the_mouth(self):
        detector = self.enterContext(patch.object(proximity, "_detector")).return_value
        target = face(100) + [150, 164, 132, 178, 168, 178, .93]
        detector.detect.return_value = None, [target]
        skin = (96, 142, 190)
        data = np.full((300, 300, 3), skin, np.uint8)

        def result():
            return proximity.detect_zone(cv.imencode(".jpg", data)[1].tobytes(), framing=True)

        self.assertFalse(result()["covered"])  # Pas de texture, aucune preuve d'occultation.
        data[135:155, 100:200] = 15
        self.assertFalse(result()["covered"])  # Lunettes sombres.
        data[:] = skin
        data[154:200, 100:200] = (48, 71, 95)
        self.assertFalse(result()["covered"])  # Ombre sur le bas du visage.
        data[:] = skin
        data[171:183, 130:170] = 45
        self.assertFalse(result()["covered"])  # Lèvres seules.
        data[168:200, 100:200] = 20
        self.assertFalse(result()["covered"])  # Barbe, bord sous le nez.
        data[154:200, 100:150] = 238
        self.assertFalse(result()["covered"])  # Éclairage latéral.
        for shade in ((20, 20, 20), (212, 178, 111), (230, 230, 230)):
            data[154:200, 100:200] = shade
            self.assertTrue(result()["covered"])
        detector.detect.return_value = None, [face(100)]
        self.assertFalse(result()["covered"])  # L'absence de repères ne prouve rien.
        detector.detect.return_value = None, [target, face(60, 215)]
        self.assertEqual([x["covered"] for x in result()["candidates"]], [True, False])
        detector.detect.return_value = None, [target, face(60, 55)]
        self.assertTrue(result()["covered"])
        with patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.40"):
            self.assertFalse(result()["covered"])  # Hors portée de parole.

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
            self.assertEqual(proximity.detect_zone(raw, "MA,ES", framing=True)["side"], expected)
        for pair in ("XX,ES", "ES,ES", "MA", "MA,ES,PT"):
            with self.assertRaises(ValueError):
                proximity.detect_zone(raw, pair)

    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_quality_gate_and_ambiguity(self):
        valid = face(60) + [150, 157, 140, 169, 160, 170, .93]
        self.assertEqual(proximity._zone([valid], 300, 300), "near")
        for index, value in [(14, .81), (7, float("nan")), (9, 121), (8, 178), (11, 130), (3, 8)]:
            invalid = valid.copy()
            invalid[index] = value
            self.assertEqual(proximity._zone([invalid], 300, 300), "away", (index, value))
        self.assertEqual(proximity._zone([valid, face(70, cx=280)], 300, 300), "group")
        self.assertEqual(proximity._zone([valid, [1, 2]], 300, 300), "away")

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

    @unittest.skipUnless(preparer_visage.DEFAULT.is_file(), "Modèle YuNet facultatif")
    @patch.dict(os.environ, RIHLA_FACE_WIDTH_AT_1M="0.20")
    def test_real_yunet_with_demo_portrait(self):
        # Les distances sont simulées par la taille du portrait de l’avatar.
        # Cette recette ne mesure ni la précision sur site ni la présence physique.
        source = Path(__file__).resolve().parents[1] / "apps/terminal/portrait/01.webp"
        portrait = cv.imread(str(source))
        def observe(frame, framing=False):
            jpeg = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 82])[1]
            return proximity.detect_zone(jpeg.tobytes(), framing=framing)
        for width, expected in ((180, "far"), (260, "middle"), (370, "near")):
            scene = np.zeros((448, 448, 3), np.uint8)
            shot = cv.resize(portrait, (width, int(width*1.25)))[:448]
            left = (448 - width) // 2
            scene[:len(shot), left:left+width] = shot
            self.assertEqual(observe(scene), expected)
        self.assertEqual(observe(np.tile(scene[:,112:336], (1, 2, 1))), "group")
        # Même portrait à trois positions, avec le vrai modèle YuNet.
        crowd = np.zeros_like(scene)
        for x in (75, 224, 373):
            crowd[:, x-74:x+74] = shot[:, width//2-74:width//2+74]
        result = observe(crowd)
        self.assertEqual(result["zone"], "focus")
        self.assertIsNone(result["side"])
        x, _, w, _ = result["frame"]
        self.assertAlmostEqual(x + w / 2, .5, delta=.05)
        for image, zone in [(scene, "near"), (crowd, "focus")]:
            result = observe(image, framing=True)
            self.assertEqual(result["zone"], zone)
            left, top, width, height = result["mouth"]
            self.assertAlmostEqual(left + width / 2, .5, delta=.1)
            self.assertAlmostEqual(top + height / 2, .75, delta=.1)
            self.assertTrue(.4 <= width <= .6)
            self.assertEqual(height, .25)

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
        focus = {"zone": "focus", "frame": [.4, .4, .2, .2], "side": None}
        with patch.object(proximity, "detect_zone", return_value=focus):
            self.assertEqual(send().json(), focus)
        with patch.object(proximity, "detect_zone", return_value={"zone": "near", "side": "opponent"}) as detect:
            response = client.post(path + "?kits=MA%2CES", content=packet, headers={
                "X-Rihla": "1", "Content-Type": "image/jpeg"})
            detect.assert_called_once_with(packet, "MA,ES")
            self.assertEqual(response.json(), {"zone": "near", "side": "opponent"})
        with patch.object(proximity, "_detector") as detector:
            detector.return_value.detect.return_value = None, [
                face(60) + [150, 157, 140, 169, 160, 170, .93]]
            self.assertEqual(send(packet).json(), {"zone": "near"})
            expected = {"zone": "near", "frame": [.4, .4, .2, .2], "mouth": [.275, .675, .45, .25],
                        "close": True, "distance": 1.0, "covered": False}
            for query in ["?framing=1", "?framing=1&kits=MA%2CES"]:
                response = client.post(path + query, content=packet, headers={
                    "X-Rihla": "1", "Content-Type": "image/jpeg"})
                self.assertEqual(response.json(), expected if "kits" not in query else {**expected, "side": None})
                self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertFalse(lab.sessions or lab.totals)
        for exc, status in [(BlockingIOError, 429), (RuntimeError, 503)]:
            with patch.object(proximity, "detect_zone", side_effect=exc):
                self.assertEqual(send().status_code, status)
        with patch.object(lab, "settings", lab.settings.model_copy(update={"vision": False})):
            self.assertEqual(send().status_code, 409)
