"""Reconnaissance d'une borne à l'autre. Personnage de synthèse, aucun visage de volontaire."""

import os
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np
from fastapi.testclient import TestClient

from services.main import app
from services.terminal.runtime import lab
from services.terminal.schemas import Settings
from services.vision import visitor

PORTRAIT = Path(__file__).resolve().parents[1] / "apps/terminal/portrait/01.webp"


def vector(*values):
    v = np.zeros(128, np.float32)
    v[:len(values)] = values
    return v / np.linalg.norm(v)


def photo(tint=(1, 1, 1), size=1.0):
    image = cv.resize(cv.imread(str(PORTRAIT)), (480, 600)).astype(np.float32) * tint
    frame = np.full((600, 900, 3), 150, np.uint8)
    image = cv.resize(np.clip(image, 0, 255).astype(np.uint8), None, fx=size, fy=size)
    h, w = min(600, image.shape[0]), image.shape[1]
    frame[:h, 450 - w // 2:450 - w // 2 + w] = image[:h]
    return cv.imencode(".jpg", frame, [1, 88])[1].tobytes()


def fabric(colour):
    return visitor._histogram(np.full((40, 40, 3), colour, np.uint8))


class Cascade(unittest.TestCase):
    """Les règles sont vérifiées avec des mesures choisies, sans dépendre du modèle."""

    def setUp(self):
        self.colours = (fabric((20, 20, 20)), None, fabric((160, 40, 30)), None)
        self.other = (fabric((20, 20, 20)), None, fabric((30, 160, 220)), None)
        self.shape = np.zeros(4, np.float32)

    def profile(self, face, colours=None):
        return visitor.Profile(colours or self.colours, 2.6, self.shape, face)

    def seen(self, similarity, colours=None, shape=0.0, shoulders=2.6, profiles=None):
        known = vector(1)
        looked = vector(similarity, (1 - similarity ** 2) ** .5)
        with patch.object(visitor, "_open", return_value=np.zeros((360, 640, 3), np.uint8)), \
                patch.object(visitor, "_faces", return_value=[np.ones(15, np.float32)]), \
                patch.object(visitor, "_colours", return_value=colours or self.colours), \
                patch.object(visitor, "_shape", return_value=self.shape + shape), \
                patch.object(visitor, "_shoulders", return_value=shoulders), \
                patch.object(visitor, "_embed", return_value=looked):
            return visitor.recognise(b"", profiles or {"a": self.profile(known)})

    def test_same_clothes_need_only_a_light_face_check(self):
        self.assertEqual(self.seen(.47), ("a", "outfit"))
        self.assertIsNone(self.seen(.40))

    def test_changed_clothes_or_build_fall_back_to_a_strict_face_check(self):
        self.assertIsNone(self.seen(.47, self.other))
        self.assertEqual(self.seen(.60, self.other), ("a", "face"))
        self.assertIsNone(self.seen(.47, shape=.2))
        self.assertIsNone(self.seen(.47, shoulders=3.6))
        self.assertEqual(self.seen(.60, shoulders=3.6), ("a", "face"))

    def test_clothes_alone_never_identify(self):
        self.assertIsNone(self.seen(.10))

    def test_two_close_profiles_are_ambiguous(self):
        twins = {"a": self.profile(vector(1)), "b": self.profile(vector(1, .03))}
        self.assertIsNone(self.seen(.9, profiles=twins))

    def test_no_profile_means_no_image_analysis(self):
        with patch.object(visitor, "_open") as opened:
            self.assertIsNone(visitor.recognise(b"", {}))
            opened.assert_not_called()

    def test_fabric_tolerates_another_camera(self):
        for colour in ((160, 40, 30), (40, 40, 180), (60, 130, 50), (30, 30, 30), (225, 225, 225)):
            first = (None, None, fabric(colour), None)
            shifted = np.clip(np.array(colour) * (.88, 1, 1.1) * .8, 0, 255)
            self.assertGreater(visitor.clothing(first, (None, None, fabric(shifted), None)), visitor.CLOTHES)
        self.assertLess(visitor.clothing(self.colours, self.other), visitor.CLOTHES)
        self.assertIsNone(visitor.clothing((None,) * 4, self.colours))


@unittest.skipUnless(visitor.available(), "python preparer_visage.py --reconnaissance")
class Model(unittest.TestCase):
    def test_enrol_then_recognise_under_another_light_and_distance(self):
        profile = visitor.enrol(photo())
        self.assertEqual(profile.face.shape, (128,))
        self.assertAlmostEqual(float(np.linalg.norm(profile.face)), 1, places=4)
        for image in (photo((.7, .7, .7)), photo((.9, 1, 1.1), .8), photo(size=1.2)):
            self.assertEqual(visitor.recognise(image, {"k": profile})[0], "k")

    def test_empty_scene(self):
        empty = cv.imencode(".jpg", np.full((360, 640, 3), 120, np.uint8))[1].tobytes()
        self.assertIsNone(visitor.enrol(empty))
        with self.assertRaises(ValueError):
            visitor.enrol(b"not an image")


class Journey(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, RIHLA_FIDS_URL="", RIHLA_LLM_URL=""))
        self.enterContext(patch.object(app.state, "interactive", True))
        self.enterContext(patch.object(app.state, "protected", True))
        self.enterContext(patch("services.terminal.api.face_available", return_value=True))
        self.available = self.enterContext(patch.object(visitor, "available", return_value=True))
        self.look = visitor.Profile((None,) * 4, None, np.zeros(4), vector(1))
        self.enterContext(patch.object(visitor, "enrol", side_effect=lambda raw: self.look))
        self.enterContext(patch.object(
            visitor, "recognise", side_effect=lambda raw, known: (next(iter(known)), "outfit") if known else None))
        lab.configure(Settings())
        lab.visitors.clear()
        lab.errors.clear()
        lab.all_errors.clear()
        self.c = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))

    def post(self, path, expected=200, **data):
        res = self.c.post("/v2/" + path, json=data)
        self.assertEqual(res.status_code, expected, res.text)
        return res.json()

    def image(self, path, expected=200, sid=None):
        res = self.c.post("/v2/visitor/" + path, content=b"jpeg", headers={
            "Content-Type": "image/jpeg", **({"X-Session-ID": sid} if sid else {})})
        self.assertEqual(res.status_code, expected, res.text)
        return res.json()

    def expected(self, kiosk="B02"):
        return self.c.get("/v2/visitor/expected?kiosk=" + kiosk).json()["expected"]

    def save(self, kiosk="B01", **target):
        sid = self.post("session", kiosk=kiosk)["session_id"]
        self.post("route", session_id=sid, **(target or {"flight_code": "RX101"}))
        return sid, self.image("save?consent=yes&lang=es", sid=sid)

    def test_recognised_traveller_resumes_after_yes(self):
        sid, saved = self.save()
        self.assertEqual(saved["expires_in"], 3600)
        self.assertFalse(self.expected("B01"))
        self.assertTrue(self.expected())
        found = self.image("recognise?kiosk=B02")
        self.assertEqual({k: found[k] for k in ("from", "lang", "flight_code", "poi")},
                         {"from": "B01", "lang": "es", "flight_code": "RX101", "poi": None})
        trip = self.post("visitor/answer", visitor=found["visitor"], kiosk="B02", accepted=True)
        self.assertEqual((trip["flight_code"], trip["lang"]), ("RX101", "es"))
        self.assertEqual(lab.sessions[trip["session_id"]].kiosk, "B02")
        self.assertIn(sid, lab.sessions)  # La carte reste affichée à la première borne.
        self.assertFalse(lab.passes)
        self.assertGreater(trip["visitor_expires_in"], 3500)
        # Salué une fois par borne, puis attendu à la suivante.
        self.assertFalse(self.expected())
        self.assertTrue(self.expected("B03"))
        self.post("visitor/answer", 404, visitor=found["visitor"], kiosk="B02", accepted=True)

    def test_no_erases_the_profile(self):
        _, saved = self.save(poi="poi.cafe")
        found = self.image("recognise?kiosk=B02")
        self.assertEqual(found["poi"], "poi.cafe")
        self.post("visitor/answer", visitor=saved["visitor"], kiosk="B02", accepted=False)
        self.assertFalse(lab.visitors)
        self.assertIsNone(self.image("recognise?kiosk=B02")["visitor"])

    def test_forget_expiry_vision_off_and_alert_erase_the_profile(self):
        _, saved = self.save()
        self.post("visitor/forget", visitor=saved["visitor"])
        self.assertFalse(lab.visitors)
        _, saved = self.save()
        lab.visitors[saved["visitor"]].expires = time.monotonic() - 1
        self.assertFalse(self.expected())
        self.assertFalse(lab.visitors)
        for change in ({"vision": False}, {"alert": "paused"}):
            self.save()
            lab.configure(Settings(**change))
            self.assertFalse(lab.visitors)
            lab.configure(Settings())

    def test_consent_session_route_and_framing_are_required(self):
        sid = self.post("session", kiosk="B01")["session_id"]
        self.image("save?consent=yes", 409, sid)
        self.image("save", 422, sid)
        self.image("save?consent=yes", 401)
        self.post("route", session_id=sid, flight_code="RX101")
        self.look = None
        self.assertIsNone(self.image("save?consent=yes", sid=sid)["visitor"])
        self.assertFalse(lab.visitors)

    def test_new_destination_replaces_the_profile_of_the_session(self):
        sid, _ = self.save()
        self.post("route", session_id=sid, poi="poi.cafe")
        self.image("save?consent=yes", sid=sid)
        self.assertEqual([v.saved.poi for v in lab.visitors.values()], ["poi.cafe"])

    def test_same_person_from_another_kiosk_keeps_one_profile(self):
        self.save()
        self.save("B02", poi="poi.cafe")
        self.assertEqual([v.saved.origin for v in lab.visitors.values()], ["B02"])
        self.look = visitor.Profile((None,) * 4, None, np.zeros(4), vector(0, 1))
        self.save()
        self.assertEqual(len(lab.visitors), 2)

    def test_disabled_outside_the_private_service(self):
        sid, _ = self.save()
        for off in (patch.object(app.state, "protected", False),
                    patch.dict(os.environ, RIHLA_RECOGNITION="0")):
            with off:
                self.assertFalse(self.expected())
                self.assertFalse(self.c.get("/v2/status").json()["recognition"])
                self.image("recognise?kiosk=B02", 404)
                self.image("save?consent=yes", 404, sid)
        self.available.return_value = False
        self.assertFalse(self.expected())


if __name__ == "__main__":
    unittest.main()
