"""Essai âge sans caméra, réseau, poids réels ni visage."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np

import essai_age as age


class AgeLocalTests(unittest.TestCase):
    def test_consent_and_index_before_opening(self):
        with patch.object(age, "run") as run, redirect_stderr(io.StringIO()):
            for args in (
                ["--camera", "0"],
                ["--camera", "-1", "--volontaire"],
                ["--camera", "photo.jpg", "--volontaire"],
                ["--camera", "0", "--volontaire", "--preparer"],
            ):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    age.main(args)
            run.assert_not_called()

    def test_prepare_integrity_and_reuse(self):
        data = b"model"
        with (
            TemporaryDirectory() as tmp,
            patch.object(age, "MODEL", Path(tmp) / "age.onnx"),
            patch.object(age, "SIZE", len(data)),
            patch.object(age, "DIGEST", sha256(data).hexdigest()),
            patch.object(age, "urlopen") as download,
            patch("preparer_visage.prepare") as prepare,
            patch.object(age.cv, "VideoCapture") as camera,
            redirect_stdout(io.StringIO()),
        ):
            for bad in (b"x", b"xxxxx", data + b"x"):
                download.return_value = io.BytesIO(bad)
                self.assertEqual(age.main(["--preparer"]), 1)
                self.assertFalse(age.MODEL.exists())
            download.return_value = io.BytesIO(data)
            self.assertEqual(age.main(["--preparer"]), 0)
            self.assertEqual(age.MODEL.read_bytes(), data)
            download.reset_mock()
            self.assertEqual(age.main(["--preparer"]), 0)
            age.MODEL.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                age._load()
            self.assertEqual(age.MODEL.read_bytes(), b"wrong")
            download.assert_not_called()
            prepare.assert_called()
            camera.assert_not_called()

    def test_no_implicit_download(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(age, "MODEL", Path(tmp) / "missing.onnx"),
            patch.object(age, "urlopen") as download,
            patch("preparer_visage.prepare") as prepare,
            patch.object(age.cv, "VideoCapture") as camera,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(age.main(["--camera", "0", "--volontaire"]), 1)
            camera.assert_not_called()
            prepare.assert_not_called()
            download.assert_not_called()

    def test_four_seconds_single_inference_and_cleanup(self):
        frames = [
            np.full((128, 128, 3), [10, 30, 50], dtype=np.uint8) for _ in range(9)
        ]
        with (
            patch.object(age, "_load") as load,
            patch.object(age.cv, "VideoCapture") as camera,
            patch.object(age.Attention, "__init__", return_value=None),
            patch.object(
                age.Attention, "_detect", return_value=[((20, 20, 80, 80), True)]
            ),
            patch(
                "services.vision.attention.monotonic",
                side_effect=[i / 2 for i in range(9)],
            ),
            patch.object(age, "urlopen") as download,
            patch("preparer_visage.prepare") as prepare,
            redirect_stdout(io.StringIO()) as out,
        ):
            # Le constructeur est remplacé pour éviter toute dépendance aux poids YuNet.
            detector = age.Attention()
            detector.reset()
            with patch.object(age, "Attention", return_value=detector):
                camera.return_value.read.side_effect = [
                    (True, frame) for frame in frames
                ]
                scores = np.eye(1, 8, 4, dtype=np.float32)
                net = load.return_value
                net.forward.return_value = scores
                self.assertEqual(age.main(["--camera", "0", "--volontaire"]), 0)
                net.forward.assert_called_once()
                self.assertEqual(camera.return_value.read.call_count, 9)
                self.assertIn("25–32", out.getvalue())
                camera.return_value.release.assert_called_once()
                self.assertTrue(all(not frame.any() for frame in frames))
                self.assertFalse(net.setInput.call_args.args[0].any())
                self.assertFalse(scores.any())
                prepare.assert_not_called()
                download.assert_not_called()

    def test_ambiguous_output_or_bad_crop(self):
        frame = np.zeros((128, 128, 3), np.uint8)
        net = Mock()
        self.assertIsNone(age._estimate(net, frame, (-2, 0, 80, 80)))
        net.forward.assert_not_called()
        for values in ([0.5, 0.5] + [0.0] * 6, [float("nan")] * 8, [0.8] * 8, [1.0]):
            net.forward.return_value = np.array([values], np.float32)
            self.assertIsNone(age._estimate(net, frame, (10, 10, 100, 100)))

    def test_optional_comfort_exposes_no_band(self):
        frame = np.zeros((128, 128, 3), np.uint8)
        with patch.object(age, "_load") as load, patch.object(age, "_estimate") as estimate:
            for result in [*age.BANDS, None]:
                estimate.return_value = result
                self.assertIs(age.suggest_comfort(frame, (0, 0, 80, 80)), result == age.BANDS[-1])
            load.side_effect = ValueError("corrupt model")
            self.assertFalse(age.suggest_comfort(frame, (0, 0, 80, 80)))

    def test_release_on_interruption(self):
        with (
            patch.object(age, "_load") as load,
            patch.object(age.cv, "VideoCapture") as camera,
            patch.object(age, "Attention") as attention,
            redirect_stdout(io.StringIO()),
        ):
            frame = np.ones((100, 100, 3), np.uint8)
            camera.return_value.read.return_value = (True, frame)
            attention.return_value.observe.side_effect = KeyboardInterrupt
            self.assertEqual(age.main(["--camera", "0", "--volontaire"]), 130)
            camera.return_value.release.assert_called_once()
            load.return_value.forward.assert_not_called()
            self.assertFalse(frame.any())
