"""Flux de la console avec la vraie chaîne de publication, sans pilote matériel."""

import json
import os
import unittest
from unittest.mock import patch

from services.terminal.runtime import Lab
from services.terminal.schemas import Settings, Source
from services.vision import Capture


def sample(count=0, entries=0, exits=0, busy=False, model="motion"):
    return dict(count=count, entries=entries, exits=exits, busy=busy, model=model,
                present=bool(count))


class ZoneFlows(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(Capture, "start"))
        self.enterContext(patch.dict(os.environ, RIHLA_USB_INDEX="0",
                                     RIHLA_RTSP_URL="rtsp://private.invalid/secret"))
        self.clock = self.enterContext(patch("services.terminal.runtime.time.monotonic"))
        self.clock.return_value = 100.0
        self.utc = self.enterContext(patch("services.terminal.runtime.time.time"))
        self.utc.return_value = 60000.0
        self.lab = Lab()

    def activate(self, source, role="kiosk", kiosk="B01"):
        self.lab.start(Source(source=source, role=role, kiosk=kiosk))
        return self.lab.captures[role][0]

    def test_sessions_are_per_kiosk_even_without_sensor(self):
        sid = self.lab.new("B01", "fr")
        self.lab.get(sid)
        self.lab.new("B01", "ar")
        self.lab.new("B02", "en")
        self.lab.new("B03", "es")
        zones = self.lab.snapshot()["zones"]
        self.assertEqual(set(zones), {"B01", "B02", "B03", "CENTRAL"})
        self.assertNotIn(sid, json.dumps(zones))
        for key, sessions in (("B01", 2), ("B02", 1), ("B03", 1), ("CENTRAL", 0)):
            zone = zones[key]
            self.assertEqual(zone["status"], "off")
            for field in ("source", "kind", "model", "age_s", "count", "busy"):
                self.assertIsNone(zone[field])
            self.assertEqual(zone["series"][-1], {
                "minute": 1000, "sessions": sessions, "live": None, "clip": None,
            })

    def test_central_uses_real_observations_only_and_copies_totals(self):
        self.lab.configure(Settings(force_busy=True))
        cap = self.activate("rtsp", "corridor", "B02")
        cap._send(sample(5, entries=2, busy=True, model="yolo"))
        cap._send(sample(1, exits=3))
        zones = self.lab.snapshot()["zones"]
        central = zones["CENTRAL"]
        self.assertEqual(central["source"], "rtsp")
        self.assertEqual(central["kind"], "live")
        self.assertEqual(central["model"], "motion")
        self.assertEqual(central["count"], 1)
        self.assertIs(central["busy"], False)
        self.assertNotIn("private.invalid", json.dumps(zones))
        self.assertIsNone(zones["B02"]["series"][-1]["live"])
        cap._send(sample(6, entries=1, busy=True))
        self.assertEqual(central["series"][-1]["live"], {
            "frames": 2, "entries": 2, "exits": 3, "peak": 5, "busy_frames": 1,
        })
        latest = self.lab.snapshot()["zones"]["CENTRAL"]
        self.assertEqual(latest["series"][-1]["live"]["peak"], 6)

    def test_switching_source_and_kiosk_preserves_distinct_counts(self):
        camera = self.activate("usb")
        camera._send(sample(2, entries=1))
        clip = self.activate("02")
        camera.publish(sample(8, entries=8))  # Publication tardive après réaffectation.
        clip._send(sample(3, exits=2))
        self.activate("01", kiosk="B02")._send(sample())
        zones = self.lab.snapshot()["zones"]
        self.assertEqual(zones["B01"]["status"], "off")
        row = zones["B01"]["series"][-1]
        self.assertEqual(row["live"]["entries"], 1)
        self.assertEqual(row["clip"]["exits"], 2)
        self.assertEqual(zones["B02"]["kind"], "clip")
        self.assertEqual(zones["B02"]["count"], 0)
        self.assertEqual(zones["B02"]["series"][-1]["clip"]["peak"], 0)
        self.assertIsNone(zones["B02"]["series"][-1]["live"])

    def test_only_active_fresh_sources_report_occupancy(self):
        cap = self.activate("03", "corridor")
        cap._send(sample(4, busy=True))
        self.clock.return_value += 4
        self.assertTrue(self.lab.snapshot()["zones"]["CENTRAL"]["busy"])
        self.clock.return_value += 0.1
        central = self.lab.snapshot()["zones"]["CENTRAL"]
        self.assertEqual(central["status"], "stale")
        self.assertEqual(central["age_s"], 4.1)
        self.assertIsNone(central["count"])
        self.assertIsNone(central["busy"])
        cap._send(sample(5, busy=True))
        for state in ("ended", "retrying", "error"):
            cap._state = state
            zone = self.lab.snapshot()["zones"]["CENTRAL"]
            self.assertEqual(zone["status"], state)
            self.assertIsNone(zone["count"])
            self.assertIsNone(zone["busy"])
        self.lab.configure(Settings(vision=False))
        zone = self.lab.snapshot()["zones"]["CENTRAL"]
        self.assertEqual(zone["status"], "disabled")
        self.assertEqual(zone["series"][-1]["clip"]["frames"], 2)

    def test_scans_and_browser_frames_never_feed_zones(self):
        cap = self.activate("usb")
        ticket = dict(sample(model="ticket"), flight_code="RX101")
        cap.publish(ticket)
        self.lab.observe(ticket, "browser")
        self.lab.observe(sample(6, entries=4), "browser")
        overview = self.lab.snapshot()
        zone = overview["zones"]["B01"]
        self.assertIsNone(zone["age_s"])
        self.assertIsNone(zone["series"][-1]["live"])
        self.assertIsNone(zone["series"][-1]["clip"])
        self.assertNotIn("RX101", json.dumps(overview))
        self.assertEqual(overview["totals"]["browser_frames"], 2)

    def test_sixty_aligned_minutes_and_expiry(self):
        cap = self.activate("usb")
        self.lab.new("B01", "fr")
        cap._send(sample(1, entries=1))
        self.utc.return_value += 59 * 60
        cap._send(sample(1, exits=1))
        overview = self.lab.snapshot()
        rows = overview["zones"]["B01"]["series"]
        self.assertEqual([r["minute"] for r in rows], list(range(1000, 1060)))
        self.assertEqual([r["minute"] for r in rows], [r["minute"] for r in overview["series"]])
        self.assertEqual(rows[0]["live"]["entries"], 1)
        self.assertEqual(rows[0]["sessions"], 1)
        self.assertIsNone(rows[1]["live"])
        self.assertEqual(rows[-1]["live"]["exits"], 1)
        self.utc.return_value += 60
        rows = self.lab.snapshot()["zones"]["B01"]["series"]
        self.assertNotIn(1000, self.lab.zone_minutes)
        self.assertEqual(sum(r["sessions"] for r in rows), 0)
        self.assertIsNone(rows[-1]["live"])
        self.assertEqual(rows[-2]["live"]["exits"], 1)
