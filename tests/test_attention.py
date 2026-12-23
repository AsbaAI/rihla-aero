"""Recette de l'accueil sans webcam, réseau ni photo de voyageur."""

import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import preparer_visage
from services.vision.attention import Attention

FRAME = np.zeros((360, 640, 3), dtype=np.uint8)
BOX = (270, 100, 100, 100)
FRONTAL = [(BOX, True)]


class TestAttention(unittest.TestCase):
    def setUp(self):
        with (
            patch("services.vision.attention.verify"),
            patch("services.vision.attention.cv.FaceDetectorYN") as model,
        ):
            self.detector = model.create.return_value
            self.attention = Attention()

    def observe(self, now, faces=FRONTAL):
        with patch.object(self.attention, "_detect", return_value=faces):
            return self.attention.observe(FRAME, now)

    def test_eye_alignment_and_original_pixel_box(self):
        large = np.zeros((720, 1280, 3), dtype=np.uint8)
        face = [*BOX, 300, 135, 340, 135, 320, 155, 305, 170, 335, 170, 0.95]
        self.detector.detect.return_value = (1, None)
        self.assertEqual(self.attention.observe(large)["state"], "absent")
        for index, value in ((6, 310), (7, 152), (8, 339), (9, 120), (12, 370)):
            misaligned = face.copy()
            misaligned[index] = value
            self.detector.detect.return_value = (1, [misaligned])
            self.assertEqual(self.attention.observe(large)["state"], "turn")
        self.detector.detect.return_value = (1, [face])
        self.assertEqual(self.attention.observe(large)["state"], "waiting")
        self.detector.setInputSize.assert_called_with((640, 360))
        self.assertEqual(self.attention.face_box, tuple(2 * v for v in BOX))

    def test_four_seconds_of_continuous_attention(self):
        for t in (0, 0.1, 0.85, 1.5, 2, 2.2, 3, 3.5, 3.999):
            self.assertEqual(self.observe(t)["state"], "waiting")
        for t in (4, 4.5, 5):
            self.assertEqual(
                self.observe(t),
                {"state": "ready", "elapsed_ms": 4000, "ready": True},
            )
        self.assertEqual(self.attention.face_box, BOX)
        self.attention.reset()
        self.assertIsNone(self.attention.face_box)
        self.assertEqual(self.observe(5.1)["elapsed_ms"], 0)

    def test_loss_of_attention_resets_timer(self):
        for expected, faces in (
            ("absent", []),
            ("multiple", FRONTAL + [((450, 120, 90, 90), True)]),
            ("turn", [(BOX, False)]),
            ("turn", [((295, 125, 50, 50), True)]),
            ("turn", [((5, 120, 90, 90), True)]),
            ("turn", [((270, 250, 100, 100), True)]),
        ):
            with self.subTest(expected=expected, faces=faces):
                self.attention.reset()
                for i in range(8):
                    self.observe(i / 2)
                self.assertEqual(
                    self.observe(3.8, faces),
                    {"state": expected, "elapsed_ms": 0, "ready": False},
                )
                self.assertIsNone(self.attention.face_box)
                self.assertEqual(self.observe(4)["elapsed_ms"], 0)

    def test_motion_and_slow_drift(self):
        for box in ((295, 100, 100, 100), (255, 85, 130, 130)):
            self.attention.reset()
            for i in range(8):
                drift = (270 + 2 * i, 100, 100, 100)
                self.assertEqual(
                    self.observe(i / 2, [(drift, True)])["state"], "waiting"
                )
            self.assertEqual(
                self.observe(4, [(box, True)]),
                {"state": "moving", "elapsed_ms": 0, "ready": False},
            )
            self.assertFalse(self.observe(4.5, [(box, True)])["ready"])

    def test_stale_duplicate_and_backwards_timestamps(self):
        for t in (4.351, 10, 3.5, 1):
            self.attention.reset()
            for i in range(8):
                self.observe(i / 2)
            self.assertEqual(self.observe(t)["state"], "moving")
            self.assertEqual(self.observe(t + 0.5)["elapsed_ms"], 500)

    def test_invalid_frame_and_clock_clear_previous_state(self):
        for frame, t in ((None, 1), (FRAME[:, :, 0], 1), (FRAME, float("nan"))):
            self.observe(0)
            with self.assertRaises(ValueError):
                self.attention.observe(frame, t)
            self.assertIsNone(self.attention.face_box)
            self.assertEqual(self.observe(0.5)["elapsed_ms"], 0)


class TestYuNet(unittest.TestCase):
    def test_no_download_or_overwrite_during_verification(self):
        with (
            TemporaryDirectory() as directory,
            patch("preparer_visage.urlopen") as request,
        ):
            dest = Path(directory) / "yunet.onnx"
            with self.assertRaises(ValueError):
                preparer_visage.verify(dest)
            dest.write_bytes(b"!" * preparer_visage.SIZE)
            with self.assertRaises(ValueError):
                preparer_visage.prepare(dest)
            self.assertEqual(dest.read_bytes(), b"!" * preparer_visage.SIZE)
            request.assert_not_called()

    def test_download_rejects_corrupt_model(self):
        with (
            TemporaryDirectory() as directory,
            patch("preparer_visage.urlopen") as request,
            patch("builtins.print"),
        ):
            dest = Path(directory) / "yunet.onnx"
            for size in (100, preparer_visage.SIZE, preparer_visage.SIZE + 1):
                request.return_value = BytesIO(b"x" * size)
                with self.assertRaises(ValueError):
                    preparer_visage.prepare(dest)
                self.assertFalse(dest.exists())

    @unittest.skipUnless(preparer_visage.DEFAULT.is_file(), "Modèle YuNet facultatif")
    def test_yunet_real_model_black_frame(self):
        with patch("preparer_visage.urlopen") as request:
            self.assertEqual(preparer_visage.prepare(), preparer_visage.DEFAULT)
            attention = Attention()
            self.assertEqual(
                attention.observe(FRAME),
                {"state": "absent", "elapsed_ms": 0, "ready": False},
            )
            self.assertIsNone(attention.face_box)
            request.assert_not_called()
