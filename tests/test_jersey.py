"""Comparaison locale du tissu. Aucun visage réel, matériel ou accès distant."""
import json
import os
from threading import Event
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np

from services.terminal import presence
from services.terminal.runtime import Lab
from services.terminal.schemas import Match, Settings, Source
from services.vision import Capture, Engine
from services.vision.attention import Attention
from services.vision.capture import sample_stream
from services.vision.jersey import JerseyObservation, JerseyWorker, jersey_side


MATCH = Match(team="Atlas", opponent="Rif", stadium="Test", city="Rabat", time="17 h", jersey=True)
BOX = (270, 100, 100, 100)
FACE = [(BOX, True)]
RED = (45, 39, 193)
BLUE = (183, 89, 21)


def shirt(colour):
    frame = np.zeros((360, 640, 3), np.uint8)
    frame[245:330, 240:400] = colour
    return frame


class ShirtColour(unittest.TestCase):
    def test_match_or_abstain(self):
        red_frame = shirt(RED)
        self.assertEqual(jersey_side(red_frame, BOX, MATCH), "team")
        self.assertEqual(jersey_side(shirt(BLUE), BOX, MATCH.model_dump()), "opponent")
        white_opponent = MATCH.model_copy(update={"opponent_color": "#FFFFFF"})
        self.assertEqual(jersey_side(red_frame, BOX, white_opponent), "team")
        self.assertIsNone(jersey_side(shirt((210, 212, 210)), BOX, white_opponent))
        for invalid in (None, {}, MATCH.model_copy(update={"jersey": False}),
                        MATCH.model_copy(update={"opponent_color": "#C22026"})):
            self.assertIsNone(jersey_side(red_frame, BOX, invalid))
        for colour in ((255, 255, 255), (0, 0, 0), (25, 25, 25), (95, 103, 96), (0, 180, 0)):
            self.assertIsNone(jersey_side(shirt(colour), BOX, MATCH))

    def test_bicolour_match_is_not_a_nationality_or_team_classifier(self):
        from services.vision.kits import KITS, colours

        def stripe(base, accent):
            frame = shirt(base)
            frame[245:330, 295:314] = accent
            return frame

        match = colours("MA,ES")
        green, yellow = (65, 98, 0), (45, 198, 248)
        self.assertIsNone(jersey_side(shirt(RED), BOX, match))
        self.assertEqual(jersey_side(stripe(RED, green), BOX, match), "team")
        self.assertEqual(jersey_side(stripe(RED, yellow), BOX, match), "opponent")
        both = stripe(RED, yellow)
        both[245:330, 325:342] = green
        self.assertIsNone(jersey_side(both, BOX, match))
        self.assertIsNone(jersey_side(stripe(RED, green), BOX, colours("MA,PT")))
        self.assertIsNone(jersey_side(stripe(BLUE, (233, 233, 233)), BOX, colours("FR,JP")))
        self.assertEqual(jersey_side(stripe((232, 188, 117), (225, 220, 215)), BOX,
                                     colours("AR,BR")), "team")
        noise = shirt(RED)
        noise[245:330:3, 245:392:3] = green
        self.assertIsNone(jersey_side(noise, BOX, match))
        for code, (_, base, accent) in KITS.items():
            self.assertRegex(base, r"^#[0-9A-F]{6}$", code)
            self.assertRegex(accent, r"^#[0-9A-F]{6}$", code)

    def test_calibrated_white_and_pale_non_motif(self):
        from services.vision.kits import colours
        beige = shirt(RED)
        beige[245:330, 295:314] = (142, 179, 217)
        self.assertIsNone(jersey_side(beige, BOX, colours("MA,ES")))
        light = (.75, .89, 1.04)
        frame = shirt((255, 255, 255))
        frame[245:330, 295:314] = (80, 123, 0)
        warm = np.clip(frame.astype(float) * light, 0, 255).astype(np.uint8)
        match = colours("DZ,ES")
        for white in ("", "777,777,777", "140,140,250", "erreur"):
            with patch.dict(os.environ, RIHLA_KIT_WHITE_RGB=white):
                self.assertIsNone(jersey_side(warm, BOX, match))
        with patch.dict(os.environ, RIHLA_KIT_WHITE_RGB="239,205,172"):
            self.assertEqual(jersey_side(warm, BOX, match), "team")

    @patch.dict(os.environ, RIHLA_KIT_WHITE_RGB="")
    def test_catalogue_pairs_with_synthetic_jpeg_stripes(self):
        """Contrôle des références entre elles, sans prétendre mesurer des maillots réels."""
        import cv2 as cv
        from services.vision.kits import KITS, colours

        accepted = 0
        for code, (_, main, detail) in KITS.items():
            frame = shirt(list(bytes.fromhex(main[1:])[::-1]))
            frame[245:330, 295:314] = list(bytes.fromhex(detail[1:])[::-1])
            ok, data = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 76])
            self.assertTrue(ok)
            image = cv.imdecode(data, cv.IMREAD_COLOR)
            for opponent in KITS:
                if code == opponent:
                    continue
                pair = f"{code},{opponent}"
                result = jersey_side(image, BOX, colours(pair))
                self.assertIn(result, (None, "team"), pair)
                accepted += result == "team"
        self.assertGreater(accepted, .90 * len(KITS) * (len(KITS) - 1))

    def test_both_bands_must_match_no_face_pixels(self):
        frame = shirt(RED)
        frame[:200] = BLUE
        self.assertEqual(jersey_side(frame, BOX, MATCH), "team")
        frame[290:] = BLUE
        self.assertIsNone(jersey_side(frame, BOX, MATCH))
        frame = shirt(RED)
        frame[:, :320] = BLUE
        self.assertIsNone(jersey_side(frame, BOX, MATCH))
        for box in (None, (0, 0, 0, 0), (-4, 100, 100, 100), (270, 200, 100, 100)):
            self.assertIsNone(jersey_side(frame, box, MATCH))

    def test_one_stable_front_only(self):
        self.enterContext(patch("services.vision.attention.verify"))
        self.enterContext(patch("services.vision.attention.cv.FaceDetectorYN"))
        detector = self.enterContext(patch.object(Attention, "_detect", return_value=FACE))
        for failure in ([], FACE + FACE, [(BOX, False)], [((10, 100, 100, 100), True)],
                        [((310, 100, 100, 100), True)]):
            detector.return_value = FACE
            observer = JerseyObservation(MATCH)
            for i in range(8):
                self.assertIsNone(observer.observe(shirt(RED), i * .5))
            self.assertEqual(observer.observe(shirt(RED), 4), "team")
            detector.return_value = failure
            self.assertIsNone(observer.observe(shirt(RED), 4.1))
            detector.return_value = FACE
            self.assertIsNone(observer.observe(shirt(RED), 4.4))
        self.assertIsNone(observer.observe(shirt(RED), 12))

    def test_late_change_or_ambiguous_torso_breaks_consensus(self):
        self.enterContext(patch("services.vision.attention.verify"))
        self.enterContext(patch("services.vision.attention.cv.FaceDetectorYN"))
        self.enterContext(patch.object(Attention, "_detect", return_value=FACE))
        observer = JerseyObservation(MATCH)
        for i in range(8):
            self.assertIsNone(observer.observe(shirt(RED), i * .5))
        self.assertIsNone(observer.observe(shirt(BLUE), 4))
        self.assertIsNone(observer.observe(shirt(BLUE), 4.5))
        self.assertEqual(observer.observe(shirt(BLUE), 5), "opponent")
        self.assertIsNone(observer.observe(shirt((0, 0, 0)), 5.1))


class LocalWorker(unittest.TestCase):
    def setUp(self):
        self.worker = JerseyWorker()
        self.addCleanup(self.worker.close)

    def test_queue_free_and_no_greeting_on_old_match_or_departure(self):
        entered, release = Event(), Event()

        def slow_frame(frame, timestamp):
            entered.set()
            release.wait(3)
            return "team"

        self.worker.request = {"generation": 1}
        with patch.object(JerseyObservation, "observe", side_effect=slow_frame) as observe:
            self.assertIsNone(self.worker.sample(shirt(RED), True, 1.))
            self.assertTrue(entered.wait(1))
            try:
                for t in (1.1, 1.2, 1.3):
                    self.assertIsNone(self.worker.sample(shirt(RED), True, t))
                self.assertEqual(observe.call_count, 1)
            finally:
                release.set()
            self.worker.pending.result(timeout=2)
            self.worker.request = {"generation": 2}
            self.assertIsNone(self.worker.sample(shirt(RED), True, 1.4))
            self.worker.pending.result(timeout=2)
            hint = self.worker.sample(shirt(RED), True, 1.5)
            self.assertEqual(hint["generation"], 2)
            self.assertEqual(hint["side"], "team")
            self.assertIsNone(self.worker.sample(shirt(RED), False, 1.6))
            self.assertIsNone(self.worker.sample(shirt(RED), True, 1.7))
            self.worker.request = None
            self.assertIsNone(self.worker.sample(shirt(RED), True, 1.8))

    def test_missing_detector_keeps_camera_working(self):
        with patch("services.vision.jersey.Attention", side_effect=ValueError) as load:
            self.assertIsNone(self.worker.sample(shirt(RED), True, .5))
            load.assert_not_called()
            self.worker.request = {"generation": 1}
            self.worker.sample(shirt(RED), True, 1)
            self.worker.pending.exception(timeout=2)
            for t in (1.4, 1.6, 2):
                self.assertIsNone(self.worker.sample(shirt(RED), True, t))
            load.assert_called_once()

    def test_no_jersey_on_corridor_or_clips_and_no_count_changes_on_failure(self):
        for role, replay in (("kiosk", True), ("corridor", False), ("kiosk", False)):
            camera, worker, stop = Mock(), Mock(), Event()
            camera.get.return_value = 2
            camera.retrieve.return_value = True, shirt(RED)
            worker.sample.side_effect = RuntimeError()
            engine = Engine(role)
            samples = []

            def receive(row):
                samples.append(row)
                stop.set()

            with patch.object(engine, "process", return_value=dict(count=1, present=True)):
                sample_stream(camera, engine, receive, 2, 8, stop, playback=replay, jersey=worker)
            self.assertEqual(worker.sample.call_count, int(role == "kiosk" and not replay))
            self.assertEqual(samples, [{"count": 1, "present": True}])


class JerseyEvents(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.monitor = presence.Presence()
        self.enterContext(patch.object(presence, "lab", self.lab))
        self.enterContext(patch.dict(os.environ, RIHLA_USB_INDEX="0"))
        self.clock = self.enterContext(patch("services.terminal.runtime.time", wraps=time)).monotonic
        self.clock.return_value = time.monotonic()
        self.enterContext(patch("services.vision.capture.monotonic", self.clock))
        self.lab.configure(Settings(match=MATCH))
        with patch.object(Capture, "start"):
            self.lab.start(Source(role="kiosk", source="usb"))
        self.sensor = self.lab.captures["kiosk"][0]
        self.addCleanup(self.lab.stop, "kiosk")

    def event(self, kiosk="B01"):
        return presence.presence_event(self.monitor, kiosk)

    def send(self, after=.5, present=True, side="team", version=None):
        self.clock.return_value += after
        packet = dict(generation=version or self.sensor._jersey_generation, side=side,
                      observed=self.clock.return_value)
        self.sensor._send(dict(model="motion", present=present, count=int(present), busy=False,
                               entries=0, exits=0, jersey_hint=packet))
        return self.event()

    def test_volatile_signal_on_designated_present_kiosk_only(self):
        self.assertNotIn("jersey_hint", self.send())
        self.assertEqual(self.send(), {"kiosk": "B01", "state": "present",
                                      "jersey_hint": {"event_id": MATCH.event_id, "side": "team"}})
        self.assertNotIn("jersey_hint", self.event("B02"))
        self.assertNotIn("jersey_hint", str(self.lab.snapshot()))
        self.assertNotIn("jersey_hint", str(self.lab.latest))
        self.clock.return_value += 1.2
        self.assertNotIn("jersey_hint", self.event())
        self.assertEqual(self.send(side="opponent")["jersey_hint"]["side"], "opponent")
        self.assertNotIn("jersey_hint", self.send(side="unknown"))
        self.assertNotIn("jersey_hint", self.send(present=False))
        self.lab.stop("kiosk")
        self.assertNotIn("jersey_hint", self.event())

    def test_control_pipe_is_private_and_revocable(self):
        worker = JerseyWorker()
        self.addCleanup(worker.close)
        reader, writer = os.pipe()
        self.addCleanup(os.close, reader)
        thread = worker.listen(reader)
        try:
            for config in (MATCH, None):
                self.lab.configure(Settings(match=config))
                os.write(writer, self.sensor._command)
                deadline = time.monotonic() + 2
                while bool(worker.request) != bool(config) and time.monotonic() < deadline:
                    time.sleep(.01)
                if config:
                    self.assertEqual(worker.request, dict(generation=self.sensor._jersey_generation,
                                     team_color=MATCH.team_color, opponent_color=MATCH.opponent_color,
                                     jersey=True))
                else:
                    self.assertIsNone(worker.request)
        finally:
            os.close(writer)
            thread.join(2)
            self.assertFalse(thread.is_alive())

    def test_revoke_change_and_reactivation_need_fresh_samples(self):
        self.send()
        old = self.sensor._jersey_generation
        self.assertIn("jersey_hint", self.send())
        self.lab.configure(Settings(match=MATCH.model_copy(update={"phase": "live"})))
        self.assertIn("jersey_hint", self.event())
        for change in ({"team_color": "#118B46"}, {"event_id": "NEW"},
                       {"team_accent": "#008855", "opponent_accent": "#FFFFFF"},
                       {"opponent": "Another"}, {"jersey": False}):
            result = self.lab.configure(Settings(match=MATCH.model_copy(update=change)))
            if "team_accent" in change:
                command = json.loads(self.sensor._command)
                for key, colour in change.items():
                    self.assertEqual(command[key], colour)
            self.assertFalse(result["restart_sources"])
            self.assertNotIn("jersey_hint", self.event())
            self.assertNotIn("jersey_hint", self.send(version=old))
            self.lab.configure(Settings(match=MATCH))
            self.assertNotIn("jersey_hint", self.send(version=old))
            old = self.sensor._jersey_generation
            self.assertIn("jersey_hint", self.send())
        self.lab.configure(Settings())
        self.assertIsNone(json.loads(self.sensor._command))
        self.assertNotIn("jersey_hint", self.send())
