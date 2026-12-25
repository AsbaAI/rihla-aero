"""Présence locale et lecture du billet, sans matériel ni poids externes."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from services.terminal import presence
from services.terminal.runtime import Lab
from services.terminal.schemas import Source
from services.vision import Engine
from services.vision.capture import configured_device


class TestPresence(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.enterContext(patch.object(presence, "lab", self.lab))
        self.monitor = presence.Presence()
        self.clock = self.enterContext(patch("services.terminal.runtime.time.monotonic"))
        self.clock.return_value = 100.0
        self.source = Mock()
        self.source.status.return_value = {"status": "running"}
        self.lab.captures["kiosk"] = (self.source, Source(source="01", role="kiosk"))

    def observe(self, elapsed, present):
        self.clock.return_value = 100 + elapsed
        self.lab.latest["kiosk"] = {
            "kiosk": "B01", "present": present, "at": self.clock.return_value,
        }
        return self.monitor.read("B01")

    def test_require_new_frames_for_arrival_and_departure(self):
        self.assertEqual(self.observe(0, False), "unavailable")
        self.assertEqual(self.observe(1, False), "absent")
        self.assertEqual(self.observe(2, True), "absent")
        self.clock.return_value += 0.6
        self.assertEqual(self.monitor.read("B01"), "absent")
        self.assertEqual(self.observe(2.7, True), "present")
        self.assertEqual(self.monitor.read("B02"), "unavailable")
        self.assertEqual(self.observe(3, False), "present")
        self.assertEqual(self.observe(3.6, True), "present")
        self.assertEqual(self.observe(4, False), "present")
        self.assertEqual(self.observe(5, False), "absent")

    def test_source_loss_and_alert_are_not_departures(self):
        self.observe(0, True)
        self.assertEqual(self.observe(0.5, True), "present")
        self.clock.return_value += 4.1
        self.assertEqual(self.monitor.read("B01"), "unavailable")
        self.assertEqual(self.observe(5, True), "unavailable")
        self.assertEqual(self.observe(5.5, True), "present")
        self.source.status.return_value = {"status": "retrying"}
        self.assertEqual(self.monitor.read("B01"), "unavailable")
        self.lab.settings.alert = "paused"
        self.assertEqual(self.monitor.read("B01"), "disabled")
        self.lab.settings.alert = "off"
        self.lab.settings.vision = False
        self.assertEqual(self.monitor.read("B01"), "disabled")

    def test_new_subscriber_cannot_replay_stale_arrival(self):
        self.observe(0, True)
        self.assertEqual(self.observe(0.5, True), "present")
        self.assertEqual(self.observe(30, False), "unavailable")
        self.assertEqual(self.observe(31, False), "absent")

    def test_gallery_usb_assigned_only_to_b03(self):
        with patch.dict(os.environ, RIHLA_USB_KIOSK="B03"), patch("services.vision.Capture"):
            presence.start_usb()
            self.assertEqual(self.lab.captures["kiosk"][1].kiosk, "B03")
            self.assertEqual(self.monitor.read("B01"), "unavailable")

    def test_opt_in_usb_device_and_kiosk(self):
        with patch.dict(os.environ, RIHLA_USB_KIOSK="", RIHLA_USB_INDEX="1"), \
                patch("services.vision.Capture") as capture:
            presence.start_usb()
            capture.assert_not_called()
            os.environ["RIHLA_USB_KIOSK"] = "B02"
            presence.start_usb()
            self.assertEqual(configured_device("usb"), 1)
            self.assertEqual(capture.call_args.kwargs["source"], "usb")
            self.assertEqual(self.lab.captures["kiosk"][1].kiosk, "B02")
            capture.return_value.start.assert_called_once()


class TestPresenceEvents(unittest.IsolatedAsyncioTestCase):
    async def test_two_subscriptions_only_read_the_same_sensor(self):
        lab = Lab()
        state = SimpleNamespace(presence=presence.Presence())
        request = SimpleNamespace(app=SimpleNamespace(state=state))
        with patch.object(presence, "lab", lab), patch.object(lab, "start") as start:
            first = presence.presence(request, "B02")
            second = presence.presence(request, "B02")
            expected = {"kiosk": "B02", "state": "unavailable"}
            self.assertEqual(await anext(first), expected)
            self.assertEqual(await anext(second), expected)
            await first.aclose()
            await second.aclose()
            self.assertFalse(lab.sessions)
            start.assert_not_called()


class TestScan(unittest.TestCase):
    def test_partial_text_never_supersedes_a_barcode(self):
        frame = np.zeros((360, 640, 3), np.uint8)
        engine = Engine()
        with (
            patch("services.vision.engine.monotonic") as clock,
            patch("services.vision.engine.read_ticket") as read,
        ):
            for now, code, method, expected in (
                (1, "ZZ9", "ocr", None),
                (1.1, "RX102", "barcode", "RX102"),
                (2, "ZZ9", "ocr", None),
                (3, "RX103", "ocr", None),
                (3.2, None, None, None),
                (4, "RX103", "ocr", "RX103"),
                (8, "RX103", "ocr", None),
                (9, None, None, None),
                (10, "RX103", "ocr", None),
            ):
                clock.return_value = now
                read.return_value = (code, method)
                self.assertEqual(engine.process(frame, scan=True)["flight_code"], expected)
            engine.reset()
            clock.return_value = 11
            self.assertIsNone(engine.process(frame, scan=True)["flight_code"])

    def test_ticket_processing_skips_detector_and_preserves_ocr_delay(self):
        frame = np.zeros((360, 640, 3), np.uint8)
        with patch("services.vision.engine.Yolo") as yolo, \
                patch("services.vision.engine.monotonic", side_effect=[5, 5.2, 6]), \
                patch("services.vision.engine.read_ticket", return_value=("RX101", "barcode")) as read:
            engine = Engine(model="yolo")
            for ocr in (True, False, True):
                result = engine.process(frame, scan=True)
                self.assertEqual(read.call_args.kwargs["ocr"], ocr)
                self.assertEqual(result, {
                    "model": "ticket", "flight_code": "RX101", "present": False,
                    "busy": False, "count": 0, "entries": 0, "exits": 0,
                })
            yolo.assert_not_called()
