"""Cas de recette sans webcam physique, sans accès réseau, sans poids externes."""
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
from threading import Event
import time
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np
import zxingcpp as zx

from services.vision import Capture, Engine
from services.vision.capture import sample_stream
from services.vision.detection import Line, Yolo
from services.vision.ticket import extract_code, read_ticket

ROOT = Path(__file__).resolve().parents[1]


def jpeg(frame):
    ok, raw = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 85])
    assert ok
    return raw.tobytes()


def read_clip(number):
    video = cv.VideoCapture(str(ROOT / "fixtures/videos" / f"{number}.mp4"))
    try:
        assert video.isOpened()
        engine = Engine("corridor" if number == "03" else "kiosk")
        rows = []
        for i in range(192):
            if i % 12:
                video.grab()
                continue
            ok, frame = video.read()
            assert ok
            data = jpeg(cv.resize(frame, (640, 360)))
            rows.append(engine.jpeg(data, scan=number == "02" and 72 <= i <= 120))
        return rows
    finally:
        video.release()


class TestVision(unittest.TestCase):
    def test_clip_arrival_and_departure(self):
        rows = read_clip("01")
        self.assertFalse(rows[0]["present"])
        self.assertTrue(rows[7]["present"])
        self.assertFalse(rows[-1]["present"])
        self.assertFalse(any(row["busy"] for row in rows))
        self.assertGreaterEqual(sum(row["entries"] for row in rows), 1)

    def test_clip_code39_after_browser_jpeg(self):
        rows = read_clip("02")
        self.assertEqual({r["flight_code"] for r in rows}, {None, "RX102"})
        self.assertIsNone(rows[-1]["flight_code"])

    def test_clip_corridor(self):
        rows = read_clip("03")
        self.assertTrue(all(r["busy"] for r in rows[6:11]))
        self.assertFalse(rows[-1]["busy"])
        self.assertTrue(all(r["flight_code"] is None for r in rows))

    def test_anti_bounce(self):
        line = Line()
        counts = [line.update([(x, 0.5)]) for x in [0.3, 0.48, 0.51, 0.7, 0.45, 0.36]]
        self.assertEqual(counts, [(0, 0)] * 3 + [(1, 0), (0, 0), (0, 1)])
        line.update([])
        self.assertEqual(line.update([(0.60, 0.5)]), (0, 0))

    def test_line_independent_of_detection_order(self):
        # Une arrivée près d'un sujet immobile ne doit pas lui voler sa position.
        fixed, new = (0.58, 0.5), (0.44, 0.5)
        for current in ([new, fixed], [fixed, new]):
            with self.subTest(current=current):
                line = Line()
                line.update([fixed])
                self.assertEqual(line.update(current), (0, 0))
                self.assertEqual(line.update([fixed]), (0, 0))
                self.assertEqual(line.update([new]), (0, 1))

    def test_ocr_conflicting_candidates_require_manual_selection(self):
        self.assertIsNone(extract_code("VOL RX102\nRX101", ocr=True))
        self.assertIsNone(extract_code("RX101\nFLIGHT RX102", ocr=True))
        self.assertEqual(extract_code("VOL RX102\nRX0102", ocr=True), "RX102")

    def test_multiple_legs_block_ocr_fallback(self):
        record = ("M2" + "TEST/SPECIMEN".ljust(20) + "E" +
                  "ABC1234CMNCDGRX 00102001Y001A00001100" +
                  "DEF5678CDGICNRX 00101002Y001A00001100")
        qr = zx.create_barcode(record, zx.BarcodeFormat.QRCode)
        gray = np.asarray(zx.write_barcode_to_image(qr, scale=4))
        self.assertEqual(zx.read_barcode(gray).text, record)
        with patch("services.vision.ticket.shutil.which", return_value="tesseract"), \
                patch("services.vision.ticket.subprocess.run") as ocr:
            ocr.return_value.stdout = b"VOL RX102"
            self.assertEqual(read_ticket(gray, ocr=True), (None, None))
            ocr.assert_not_called()

    def test_bcbp_no_personal_fields(self):
        record = "M1" + "TEST/SPECIMEN".ljust(20) + "E" + "ABC1234" + "CMNCDGRX 00102" + "001Y001A00001100"
        self.assertEqual(len(record), 60)
        self.assertEqual(extract_code(record), "RX102")
        self.assertIsNone(extract_code(record.replace("M1", "M2")))
        self.assertIsNone(extract_code("https://example.invalid/RX102"))
        self.assertIsNone(extract_code("RX101\nRX102", ocr=True))
        self.assertEqual(extract_code("VOL RX 102", ocr=True), "RX102")
        for fmt in [zx.BarcodeFormat.QRCode, zx.BarcodeFormat.PDF417]:
            gray = np.asarray(zx.write_barcode_to_image(zx.create_barcode(record, fmt), scale=4))
            data = jpeg(cv.cvtColor(gray, cv.COLOR_GRAY2BGR))
            e = Engine()
            self.assertIsNone(e.jpeg(data)["flight_code"])
            self.assertIsNone(Engine("corridor").jpeg(data, scan=True)["flight_code"])
            result = e.jpeg(data, scan=True)
            self.assertEqual(result["flight_code"], "RX102")
            self.assertEqual(set(result), {"present", "busy", "count", "entries", "exits",
                                           "model", "flight_code"})
            self.assertNotIn("ABC1234", str(result))
            self.assertNotIn("SPECIMEN", str(result))

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract facultatif")
    def test_ocr(self):
        img = np.full((220, 720), 255, dtype=np.uint8)
        cv.putText(img, "VOL RX103", (40, 132), cv.FONT_HERSHEY_SIMPLEX, 3, 0, 5, cv.LINE_AA)
        self.assertEqual(read_ticket(img, ocr=True), ("RX103", "ocr"))

    def test_invalid_image(self):
        e = Engine()
        for data in [b"invalid", b"X" * (2 * 1024 * 1024 + 1),
                     jpeg(np.zeros((64, 1921, 3), np.uint8)),
                     cv.imencode(".png", np.zeros((64, 64, 3), np.uint8))[1].tobytes()]:
            with self.assertRaises(ValueError):
                e.jpeg(data)

    def test_onnx_layouts_nms_and_fallback(self):
        with patch.dict(os.environ, RIHLA_YOLO_ONNX=""):
            self.assertEqual(Engine(model="yolo").model, "motion")
        for size in (84, 85):
            rows = np.zeros((1, 4, size), np.float32)
            offset = 4 if size == 84 else 5
            if size == 85:
                rows[0, :, 4] = 0.9
            rows[0, :, :4] = [
                [320, 320, 40, 100], [321, 321, 40, 100],  # chevauchement
                [80, 320, 40, 100], [400, 10, 40, 100],   # autre classe et marge noire
            ]
            rows[0, :, offset] = 0.8
            rows[0, 0, offset] = 0.9
            rows[0, 2, offset + 1] = 0.95
            for out in (rows, rows.transpose(0, 2, 1)):
                self.assertEqual(Yolo.centers(out, 640, 360, 1, 0, 140), [(0.5, 0.5)])

    @unittest.skipUnless(find_spec("onnx"), "Générateur ONNX facultatif")
    def test_opencv_onnx_inference(self):
        # Un petit réseau de test émet une boîte constante. Aucun poids entraîné.
        from tempfile import TemporaryDirectory
        from onnx import TensorProto, helper, numpy_helper, save

        layers = [
            helper.make_node("GlobalAveragePool", ["image"], ["pooled"]),
            helper.make_node("Conv", ["pooled", "weight", "bias"], ["boxes"], kernel_shape=[1, 1]),
            helper.make_node("Reshape", ["boxes", "axes"], ["detections"]),
        ]
        graph = helper.make_graph(layers, "fixture",
            [helper.make_tensor_value_info("image", TensorProto.FLOAT, [1, 3, 640, 640])],
            [helper.make_tensor_value_info("detections", TensorProto.FLOAT, [1, 5, 1])],
            initializer=[
                numpy_helper.from_array(np.zeros((5, 3, 1, 1), np.float32), "weight"),
                numpy_helper.from_array(np.array([320, 320, 100, 200, .9], np.float32), "bias"),
                numpy_helper.from_array(np.array([1, 5, 1], np.int64), "axes"),
            ])
        model = helper.make_model(graph, ir_version=7, opset_imports=[helper.make_opsetid("", 12)])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.onnx"
            save(model, path)
            with patch.dict(os.environ, RIHLA_YOLO_ONNX=str(path)):
                engine = Engine(model="yolo")
                frame = np.zeros((360, 640, 3), np.uint8)
                for present in (False, True):
                    sample = engine.process(frame)
                    self.assertEqual(sample["present"], present)
                    self.assertEqual(sample["count"], 1)
                    self.assertEqual(sample["model"], "yolo")

    def test_capture_start_stop(self):
        seen = Event()
        capture = Capture("01", Engine(), lambda _: seen.set())
        capture.start()
        try:
            self.assertTrue(seen.wait(5))
            self.assertEqual(capture.status()["status"], "running")
        finally:
            capture.stop()
        self.assertEqual(capture.status()["status"], "stopped")
        self.assertFalse(capture._thread.is_alive())

    def test_clip_duration_and_no_background_scan(self):
        # Horloge virtuelle. Les images ignorées à la fin font partie du clip.
        video = cv.VideoCapture(str(ROOT / "fixtures/videos/02.mp4"))
        stop, samples, elapsed = Event(), [], 0.0

        def advance(delay):
            nonlocal elapsed
            elapsed += delay
            return stop.is_set()

        try:
            self.assertTrue(video.isOpened())
            duration = video.get(cv.CAP_PROP_FRAME_COUNT) / video.get(cv.CAP_PROP_FPS)
            with patch("services.vision.capture.monotonic", lambda: elapsed), \
                    patch.object(stop, "wait", advance), \
                    patch("services.vision.engine.read_ticket") as reader:
                sample_stream(video, Engine(), samples.append, 1, 2, stop, playback=True)
                reader.assert_not_called()
            self.assertTrue(any(item["present"] for item in samples))
            self.assertTrue(all(item["flight_code"] is None for item in samples))
            self.assertAlmostEqual(elapsed, duration)
        finally:
            video.release()

    def test_capture_retries_without_disclosing_url(self):
        with patch.dict(os.environ, RIHLA_RTSP_URL="rtsp://localhost/secret"):
            source = Capture("rtsp", Engine(), lambda _: None)
            with patch.object(source, "_hardware", side_effect=OSError("secret")):
                source.start()
                try:
                    until = time.monotonic() + 3
                    while source.status()["retries"] < 1 and time.monotonic() < until:
                        time.sleep(0.01)
                    self.assertEqual(source.status()["status"], "retrying")
                    self.assertNotIn("secret", str(source.status()))
                finally:
                    source.stop()
        for src in ("file:///etc/passwd", "../../", "rtsp://example.invalid/stream"):
            with self.assertRaises(ValueError):
                Capture(src, Engine(), lambda _: None)


class TestRTSP(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg requis pour la mire")
    def test_loopback_rtsp_reconnect(self):
        """Source de test RTSP/TCP sur la boucle locale. Deux connexions successives."""
        import re
        import socketserver
        import struct
        import subprocess
        from threading import Thread

        proc = subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=160x90:r=10",
            "-frames:v", "1", "-c:v", "libx264", "-preset", "ultrafast",
            "-tune", "zerolatency", "-g", "1", "-f", "h264", "-",
        ], capture_output=True)
        if proc.returncode:
            self.skipTest("Encodeur de mire H.264 indisponible")
        nals = [n for n in re.split(b"\\x00\\x00\\x00?\\x01", proc.stdout) if n]
        sdp = ("v=0\r\no=- 1 1 IN IP4 127.0.0.1\r\ns=Test\r\nt=0 0\r\n"
               "m=video 0 RTP/AVP 96\r\nc=IN IP4 127.0.0.1\r\n"
               "a=rtpmap:96 H264/90000\r\na=control:streamid=0\r\n").encode("ascii")

        class Handler(socketserver.StreamRequestHandler):
            timeout = 4

            def handle(self):
                try:
                    while line := self.rfile.readline(4096):
                        method = line.split()[0]
                        headers = {}
                        while (line := self.rfile.readline(4096).strip()):
                            k, v = line.split(b":", 1)
                            headers[k] = v.strip()
                        body = sdp if method == b"DESCRIBE" else b""
                        extras = {
                            b"OPTIONS": b"Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN\r\n",
                            b"DESCRIBE": b"Content-Type: application/sdp\r\n",
                            b"SETUP": (b"Session: 12345\r\n"
                                       b"Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\n"),
                            b"PLAY": b"Session: 12345\r\n",
                        }
                        self.wfile.write(b"RTSP/1.0 200 OK\r\nCSeq: " + headers[b"CSeq"] +
                                         b"\r\n" + extras.get(method, b"") +
                                         b"Content-Length: %d\r\n\r\n" % len(body) + body)
                        if method == b"PLAY":
                            for frame in range(65):
                                for j, nal in enumerate(nals):
                                    rtp = struct.pack("!BBHII", 128, 224 if j == len(nals)-1 else 96,
                                                      frame * len(nals) + j, frame * 9000, 17)
                                    self.wfile.write(b"$\0" + struct.pack("!H", len(rtp)+len(nal))
                                                     + rtp + nal)
                                time.sleep(0.014)
                            return  # déconnexion volontaire, le lecteur doit reprendre
                except OSError:
                    pass

        with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
            server.daemon_threads = True
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                url = f"rtsp://127.0.0.1:{server.server_address[1]}/fixture"
                with patch.dict(os.environ, RIHLA_RTSP_URL=url):
                    retried = Event()
                    received = []
                    attempts = set()

                    def on_frame(row):
                        received.append(row)
                        attempts.add(capture.status()["retries"])
                        if len(attempts) >= 2:
                            retried.set()

                    capture = Capture("rtsp", Engine("corridor"), on_frame)
                    capture.start()
                    try:
                        self.assertTrue(retried.wait(14), capture.status())
                        self.assertGreaterEqual(len(received), 2)
                        self.assertTrue(all(r["count"] == 0 for r in received))
                    finally:
                        capture.stop()
            finally:
                server.shutdown()
                worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
