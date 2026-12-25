"""Recette du catalogue vidéo, des chemins non couverts et du mode de démonstration."""

from copy import deepcopy
from itertools import product, combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services.main import app
from services.agents import answer
from services.core.app import DEMO
from services.terminal import guidance
from services.terminal.navigation import BASE_EDGES, POIS, navigate
from services.terminal.runtime import lab
from services.terminal.schemas import Settings
import preparer_yolo


class Catalog(unittest.TestCase):
    def setUp(self):
        self.local = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(guidance, "LOCAL", self.local))

    def test_every_simulated_film(self):
        rows = guidance.inventory()
        self.assertEqual(len(rows), 48)
        self.assertEqual(
            {p.name for p in guidance.BUNDLED.glob("*.mp4")}, set(guidance.BY_NAME)
        )
        durations = {1: 12, 2: 17, 3: 22, 4: 27, 6: 37}
        self.assertEqual({len(row["edges"]) for row in rows}, set(durations))
        for row in rows:
            with self.subTest(filename=row["filename"]):
                self.assertIsNotNone(row["video"])
                self.assertEqual(row["video"]["duration_s"], durations[len(row["edges"])])
                self.assertEqual(row["video"]["source"], "simulation")

    def test_duration_limits_and_legacy_films(self):
        import cv2 as cv
        import numpy as np

        for frames, expected in (
            (7 * 24 - 1, None),
            (7 * 24, 7),
            (8 * 24, 8),
            (45 * 24, 45),
            (45 * 24 + 1, None),
        ):
            with self.subTest(frames=frames), patch.object(cv, "VideoCapture") as capture:
                cap = capture.return_value
                cap.get.side_effect = {
                    cv.CAP_PROP_FPS: 24,
                    cv.CAP_PROP_FRAME_COUNT: frames,
                    cv.CAP_PROP_FOURCC: int.from_bytes(b"avc1", "little"),
                }.__getitem__
                cap.read.return_value = True, np.zeros((9, 16, 3), dtype=np.uint8)
                path = self.local / f"clip-{frames}.mp4"
                self.assertEqual(guidance.probe(path, 1024, 0), expected)
                cap.release.assert_called_once()

    def test_ambiguous_and_disconnected_catalog(self):
        data = json.loads((guidance.BUNDLED / "catalogue.json").read_text())
        file = self.local / "test.json"
        first = data["routes"][0]
        for bad in (
            first,
            {**first, "filename": "b01-ambiguous.mp4"},
            {**first, "filename": "b01-other.mp4", "edge_ids": ["hall_a"]},
        ):
            file.write_text(json.dumps({**data, "routes": [first, bad]}))
            with self.assertRaises(ValueError):
                guidance.read_catalog(file)

    def test_no_substitution_for_unusable_recording(self):
        film = guidance.BY_NAME["b01-zone1-direct.mp4"]
        p = self.local / film.name
        p.write_bytes(b"invalid")
        self.assertIsNone(guidance.media(film))
        p.write_bytes((guidance.BUNDLED / film.name).read_bytes())
        self.assertEqual(guidance.media(film)[1]["source"], "local")
        r = navigate(DEMO, "B01", None, "node.checkin", False, False, False, [])
        self.assertIsNotNone(guidance.select_film("B01", r))
        self.assertIsNone(guidance.select_film("B02", r))
        self.assertIsNone(guidance.select_film("B01", dict(r, graph_version="other")))
        r["payload"]["edge_ids"].reverse()
        self.assertIsNone(guidance.select_film("B01", r))

    def test_guidance_coverage(self):
        # Au-delà du programme normal, autoriser une longue attente pour explorer tous les détours café.
        flags = (False, True)
        closures = [c for n in range(3) for c in combinations(sorted(BASE_EDGES), n)]
        choices = [(f["code"], None, pause) for f in DEMO["flights"] for pause in flags]
        places = (
            [p["id"] for p in POIS]
            + [f["gate_id"] for f in DEMO["flights"]]
            + ["node.checkin"]
        )
        choices += [(None, poi, False) for poi in places]
        matched = set()
        for extended in flags:
            flights = deepcopy(DEMO)
            if extended:
                for f in flights["flights"]:
                    f["boarding_at"] = "2030-06-17T20:00:00Z"
            ok = blocked = 0
            for k, b, a, c, (code, poi, pause) in product(
                ("B01", "B02"), flags, flags, closures, choices
            ):
                r = navigate(flights, k, code, poi, b, pause, a, c)
                if r["decision"] != "GUIDE":
                    blocked += 1
                    self.assertIsNone(guidance.select_film(k, r))
                    continue
                ok += 1
                v = guidance.select_film(k, r)
                self.assertIsNotNone(v, (k, b, a, c, code, poi, pause))
                movie = guidance.BY_NAME[v["url"].split("/")[-1]]
                self.assertEqual(movie.kiosk, k)
                self.assertEqual(movie.edges, tuple(r["payload"]["edge_ids"]))
                matched.add(movie.name)
            self.assertEqual((ok, blocked), (21164, 4156))
        self.assertEqual(matched, set(guidance.BY_NAME))

    def test_zone_dialogue(self):
        for question in (
            "Zone 1",
            "Comment aller à la zone une ?",
            "Where is Zone 1?",
            "فين كاينة المنطقة ١؟",
        ):
            self.assertEqual(answer(question, "fr", DEMO)["poi"], "node.checkin")
        reply = answer("Zone 1", "fr", dict(DEMO, kiosk="kiosk.b02"))
        self.assertEqual(reply["intent"], "already_here")
        self.assertIsNone(reply["poi"])
        self.assertIsNone(answer("Zone 10", "fr", DEMO)["poi"])
        self.assertEqual(
            answer("J’ai perdu ma fille zone 1", "fr", DEMO)["assist"], "lost_child"
        )

    def test_guide_transport(self):
        key = secrets.token_hex(24)
        self.enterContext(
            patch.dict(os.environ, RIHLA_FIDS_URL="", RIHLA_ADMIN_TOKEN=key)
        )
        lab.configure(Settings())
        self.addCleanup(lab.configure, Settings())
        c = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.assertEqual(c.get("/v2/admin/films").status_code, 401)
        auth = {"Authorization": "Bearer " + key}
        self.assertEqual(
            len(c.get("/v2/admin/films", headers=auth).json()["films"]), 48
        )
        sid = c.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]
        target = {"session_id": sid, "poi": "node.checkin"}

        def route(**opts):
            return c.post("/v2/route", json={**target, **opts}).json()["payload"]

        r = route()
        url = r["video"]["url"]
        self.assertEqual(url, "/v2/films/b01-zone1-direct.mp4")
        self.assertEqual(r["duration_min"], 8)
        self.assertEqual(
            route(accessible=True)["video"]["url"], "/v2/films/b01-zone1-east.mp4"
        )
        self.assertEqual(route(busy=True)["duration_min"], 14)
        partial = c.get(url, headers={"Range": "bytes=0-127"})
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(len(partial.content), 128)
        self.assertEqual(partial.headers["Content-Type"], "video/mp4")
        self.assertEqual(c.get("/v2/films/inconnu.mp4").status_code, 404)
        lab.configure(Settings(guidance=False))
        self.assertNotIn("video", route())
        self.assertEqual(c.get(url).status_code, 404)
        lab.configure(Settings(alert="paused"))
        self.assertEqual(c.get(url).status_code, 409)

    def test_model_download_rejects_unexpected_data(self):
        path = self.local / "test.onnx"
        with patch.object(preparer_yolo, "urlopen") as client:
            client.return_value.__enter__.return_value.read.return_value = b"bad"
            with self.assertRaises(ValueError):
                preparer_yolo.prepare(path)
            self.assertFalse(path.exists())
            path.write_bytes(b"existing")
            with self.assertRaises(ValueError):
                preparer_yolo.prepare(path)
            self.assertEqual(path.read_bytes(), b"existing")
