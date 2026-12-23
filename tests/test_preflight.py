"""Autocontrôle local de la démo, sans accès à un périphérique physique."""

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import verifier_demo as demo


class Preflight(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                RIHLA_YOLO_ONNX="",
                RIHLA_RTSP_URL="rtsp://localhost/confidentiel",
            )
        )

    def cli(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            rc = demo.main(["--json", *args])
        self.assertNotIn("confidentiel", output.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result["ready"], rc == 0)
        return rc, {c["id"]: c["status"] for c in result["checks"]}

    def test_default_replays_three_videos_without_camera(self):
        with patch.object(demo, "camera") as camera, patch.object(demo, "yolo") as yolo:
            rc, status = self.cli()
        self.assertEqual(rc, 0)
        self.assertEqual([status[f"clip_0{i}"] for i in (1, 2, 3)], ["ok"] * 3)
        self.assertEqual(status["guidance"], "ok")
        self.assertEqual(status["camera"], "skipped")
        self.assertEqual(status["yolo"], "skipped")
        camera.assert_not_called()
        yolo.assert_not_called()

    def test_missing_optional_ocr_and_required_yolo(self):
        with (
            patch.object(demo, "replay", return_value=True),
            patch.object(demo, "ocr", return_value=False),
        ):
            rc, status = self.cli()
            self.assertEqual((rc, status["ocr"]), (0, "warning"))
            rc, status = self.cli("--exiger-yolo")
            self.assertEqual((rc, status["yolo"]), (1, "error"))

    def test_missing_environment_still_reports_json(self):
        # Sans les paquets installés, la commande reste utilisable.
        proc = subprocess.run(
            [sys.executable, "-S", "-B", str(demo.ROOT / "verifier_demo.py"), "--json"],
            capture_output=True,
            timeout=10,
            check=False,
            env={**os.environ, "PYTHONPATH": ""},
        )
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ready"])
        self.assertIn(
            "dependencies",
            [row["id"] for row in data["checks"] if row["status"] == "error"],
        )

    def test_yolo_checks_actual_engine_and_occupancy(self):
        def outcome(model, count):
            return {"model": model, "count": count}

        for values, expected in (
            ([outcome("motion", 0)], False),
            ([outcome("yolo", 0), outcome("motion", 1)], False),
            ([outcome("yolo", 0), outcome("yolo", 1), outcome("yolo", 1)], False),
            ([outcome("yolo", 0), outcome("yolo", 1), outcome("yolo", 4)], True),
        ):
            with self.subTest(values=values), patch("services.vision.Engine") as engine:
                engine.return_value.process.side_effect = values
                self.assertEqual(demo.yolo_inference(), expected)

    def test_camera_failure_and_invalid_model_stay_private(self):
        with (
            patch.dict(os.environ, RIHLA_YOLO_ONNX="confidentiel/inexistant.onnx"),
            patch.object(demo, "replay", return_value=True),
            patch.object(demo, "ocr", return_value=True),
            patch.object(
                demo, "camera", side_effect=OSError(os.environ["RIHLA_RTSP_URL"])
            ) as camera,
        ):
            rc, status = self.cli("--camera", "rtsp")
            self.assertEqual(
                (rc, status["camera"], status["yolo"]), (1, "error", "error")
            )
            camera.assert_called_once_with("rtsp")

    def test_usb_released_even_after_timeout(self):
        with (
            patch("services.vision.Capture") as capture,
            patch.object(demo, "Event") as event,
        ):
            event.return_value.wait.return_value = False
            self.assertFalse(demo.camera("usb"))
            event.return_value.wait.assert_called_once_with(timeout=8)
            capture.return_value.stop.assert_called_once()

    def test_raw_url_rejected_without_reprinting(self):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as invalid:
            demo.main(["--camera", os.environ["RIHLA_RTSP_URL"]])
        self.assertEqual(invalid.exception.code, 2)
        self.assertNotIn("confidentiel", err.getvalue())
