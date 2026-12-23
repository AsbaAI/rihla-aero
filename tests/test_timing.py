"""Conseil de départ et visite facultative de la boutique sur le trajet du vol."""

from datetime import UTC, datetime, timedelta
from itertools import combinations
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.core.app import DEMO
from services.main import app
from services.terminal.api import _cache
from services.terminal.runtime import lab
from services.terminal.schemas import Settings


class Timing(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, RIHLA_FIDS_URL="", RIHLA_USB_KIOSK=""))
        self.enterContext(patch.dict(_cache, clear=True))
        lab.configure(Settings())
        self.client = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]

    def route(self, code="RX101", decision="GUIDE", **options):
        data = {"session_id": self.sid, "flight_code": code, **options}
        response = self.client.post("/v2/route", json=data)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["decision"], decision, result)
        return result["payload"]

    def test_timing_thresholds(self):
        # B01 -> A03 prend 30 min, la réserve vaut 20 min.
        lab.configure(Settings(priority_minutes=0, shopping_minutes=30))
        boarding = datetime.fromisoformat("2030-06-17T16:45:00Z")
        for seconds, timing in (
            (-1, "LATE"), (0, "LATE"), (1, "TIGHT"), (20 * 60, "TIGHT"),
            (21 * 60, "NORMAL"), (50 * 60 - 1, "NORMAL"), (50 * 60, "EARLY"),
        ):
            now = boarding - timedelta(minutes=30, seconds=seconds)
            with self.subTest(seconds_before_boarding=seconds), patch.dict(DEMO, clock=now.isoformat()):
                p = self.route()
                self.assertEqual(p["margin_min"], seconds // 60 - 20)
                self.assertEqual(p["timing"], timing)
                self.assertEqual(bool(p.get("offer")), timing == "EARLY")

    def test_visit_preserves_gate_and_route_and_is_reversible(self):
        direct = self.route()
        offer = {
            "shop": "Atlas", "discount_percent": 10, "family": True,
            "simulation": True, "stop": "node.checkin", "visit_min": 10,
        }
        self.assertEqual(direct["offer"], offer)
        self.assertIn(offer["stop"], direct["node_ids"])
        self.assertEqual(direct["pause_min"], 0)
        selected = self.route(shop=True)
        self.assertEqual(selected["offer"], offer)
        self.assertEqual(selected["advice"], "SHOP_SELECTED")
        self.assertEqual(selected["pause_min"], 10)
        self.assertEqual(selected["duration_min"], 40)
        self.assertEqual(selected["arrival_at"], "2030-06-17T15:40:00Z")
        self.assertEqual(selected["margin_min"], 45)
        self.assertEqual(selected["timing"], "EARLY")
        for key in ("flight_id", "gate_id", "edge_ids", "node_ids", "steps"):
            self.assertEqual(selected[key], direct[key])
        self.assertEqual(self.route(shop=False), direct)

    def test_visit_at_threshold_recomputes_timing(self):
        lab.configure(Settings(priority_minutes=0, shopping_minutes=30))
        with patch.dict(DEMO, clock="2030-06-17T15:25:00Z"):
            self.assertEqual(self.route()["timing"], "EARLY")
            p = self.route(shop=True)
            self.assertEqual(p["timing"], "NORMAL")
            self.assertEqual(p["margin_min"], 20)
            self.assertEqual(p["offer"]["visit_min"], p["pause_min"])
            self.assertFalse(p.get("can_wait"))

    def test_no_shop_on_path_bypassing_checkin(self):
        edges = [
            {**edge, "destination": "gate.A03"} if edge["id"] == "central_in" else edge
            for edge in DEMO["edges"]
        ]
        with patch.dict(DEMO, edges=edges):
            p = self.route(shop=True)
            self.assertNotIn("node.checkin", p["node_ids"])
            self.assertEqual(p["timing"], "EARLY")
            self.assertFalse(p.get("offer"))
            self.assertEqual(p["pause_min"], 0)

    def test_stay_keeps_direct_path_and_reserve(self):
        for accessible, latest in ((False, "15:55:00"), (True, "15:49:00")):
            with self.subTest(accessible=accessible):
                direct = self.route(accessible=accessible)
                stay = self.route(stay=True, accessible=accessible)
                self.assertEqual(stay["advice"], "STAY_SELECTED")
                self.assertEqual(stay["leave_by"], f"2030-06-17T{latest}Z")
                self.assertFalse(stay.get("offer"))
                self.assertEqual(stay["pause_min"], 0)
                self.assertEqual(stay["steps"], direct["steps"])

    def test_pause_is_never_added_on_insufficient_margin(self):
        for code, timing in (("RX102", "TIGHT"), ("RX103", "TIGHT")):
            for choice in ({}, {"shop": True}, {"stay": True}):
                with self.subTest(code=code, choice=choice):
                    p = self.route(code, **choice)
                    self.assertEqual(p["timing"], timing)
                    self.assertFalse(p.get("offer"))
                    self.assertNotIn(p["advice"], ("SHOP_SELECTED", "STAY_SELECTED"))
                    self.assertEqual(p["pause_min"], 0)

    def margin(self, minutes, **choices):
        # Le vol direct RX101 à B01 laisse 55 minutes nettes à 15 h.
        now = datetime.fromisoformat("2030-06-17T15:00:00Z") + timedelta(minutes=55 - minutes)
        with patch.dict(DEMO, clock=now.isoformat()):
            return self.route(**choices)

    def test_default_priority_and_discovery(self):
        for left, timing, coffee, shop in (
            (14, "TIGHT", False, False), (15, "NORMAL", False, False),
            (29, "NORMAL", False, False), (30, "EARLY", False, False),
            (32, "EARLY", False, False), (33, "EARLY", True, False),
            (44, "EARLY", True, False), (45, "EARLY", True, True),
            (119, "EARLY", True, True), (120, "EARLY", True, True),
        ):
            with self.subTest(margin=left):
                direct = self.margin(left)
                self.assertEqual(direct["timing"], timing)
                self.assertEqual(direct["discovery"], left >= 120)
                self.assertEqual(direct["advice"] == "PAUSE_OPTION", coffee)
                self.assertEqual(bool(direct.get("offer")), shop)
                self.assertEqual(self.margin(left, coffee=True)["pause_min"], 10 if coffee else 0)
                self.assertEqual(self.margin(left, shop=True)["pause_min"], 10 if shop else 0)
        self.assertFalse(self.margin(120, shop=True)["discovery"])
        self.assertFalse(self.margin(150, busy=True)["discovery"])

    def test_urgent_passengers_always_follow_the_direct_route(self):
        for left in (-20, -1, 0, 9, 14):
            direct = self.margin(left)
            self.assertEqual(direct["timing"], "LATE" if left == -20 else "TIGHT")
            self.assertEqual(direct["advice"], "TIGHT")
            for activity in ("coffee", "shop", "stay"):
                with self.subTest(margin=left, activity=activity):
                    self.assertEqual(self.margin(left, **{activity: True}), direct)
                    for key in ("can_wait", "offer", "coupon", "leave_by"):
                        self.assertNotIn(key, direct)

    def test_independent_config_and_post_visit_margin(self):
        lab.configure(Settings(priority_minutes=20, shopping_minutes=30, coffee_minutes=50))
        self.assertEqual(self.margin(19)["timing"], "TIGHT")
        self.assertEqual(self.margin(20)["timing"], "NORMAL")
        self.assertEqual(self.margin(30, shop=True)["margin_min"], 20)
        self.assertEqual(self.margin(49, coffee=True)["pause_min"], 0)
        self.assertEqual(self.margin(50, coffee=True)["margin_min"], 32)
        lab.configure(Settings(priority_minutes=20, shopping_minutes=120, coffee_minutes=25))
        self.assertEqual(self.margin(37, coffee=True)["pause_min"], 0)
        self.assertEqual(self.margin(38, coffee=True)["margin_min"], 20)
        self.assertFalse(self.margin(119, shop=True).get("offer"))
        self.assertEqual(self.margin(120, shop=True)["pause_min"], 10)
        for name, invalid in (("priority_minutes", (-1, 21)), ("coffee_minutes", (24, 91)),
                              ("shopping_minutes", (29, 121))):
            for value in (*invalid, True):
                with self.subTest(name=name, value=value), self.assertRaises(ValidationError):
                    Settings(**{name: value})

    def test_recheck_when_congestion_or_boarding_changes(self):
        self.assertEqual(self.route(shop=True)["advice"], "SHOP_SELECTED")
        for busy in (False, True):
            with self.subTest(busy=busy):
                clock = DEMO["clock"] if busy else "2030-06-17T16:15:00Z"
                with patch.dict(DEMO, clock=clock):
                    p = self.route(shop=True, busy=busy)
                    self.assertFalse(p.get("offer"))
                    self.assertNotEqual(p["advice"], "SHOP_SELECTED")
                    self.assertEqual(p["gate_id"], "gate.A03")
                    self.assertEqual(p["pause_min"], 0)
        # La file de l'escalier central ne concerne pas le trajet sans marches.
        accessible = self.route(accessible=True, busy=True, shop=True)
        self.assertEqual(accessible["advice"], "SHOP_SELECTED")
        self.assertTrue(all(step["step_free"] for step in accessible["steps"]))
        self.assertFalse(self.route(coffee=True).get("offer"))

    @patch.dict(os.environ, RIHLA_FIDS_URL="https://example.invalid/departures")
    @patch("services.agents.feed.request_json")
    def test_fids_never_promotes_demo_shop(self, read):
        now = datetime.now(UTC)
        flight = {**DEMO["flights"][0], "boarding_at": (now + timedelta(hours=2)).isoformat()}
        read.return_value = {"as_of": now.isoformat(), "flights": [flight], "revision": 1}
        for selected in (False, True):
            p = self.route(shop=selected)
            self.assertEqual(p["timing"], "EARLY")
            self.assertFalse(p.get("offer"))
            self.assertEqual(p["pause_min"], 0)
            self.assertNotEqual(p["advice"], "SHOP_SELECTED")
        _cache["until"] = 0
        flight["state"] = "CANCELLED"
        read.return_value["revision"] = 2
        self.assertEqual(self.route(shop=True, decision="BLOCK"), {"reason": "CANCELLED"})

    def test_incompatible_choices_and_services(self):
        for a, b in combinations(("shop", "stay", "coffee"), 2):
            data = {"session_id": self.sid, "flight_code": "RX101", a: True, b: True}
            self.assertEqual(self.client.post("/v2/route", json=data).status_code, 422)
        for option in ("shop", "stay"):
            data = {"session_id": self.sid, "poi": "poi.help", option: True}
            self.assertEqual(self.client.post("/v2/route", json=data).status_code, 422)
