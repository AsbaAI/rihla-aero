"""Contrôles fonctionnels de la seule API de simulation."""
from copy import deepcopy
import unittest

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from services.core.app import DEMO, SCHEMA, app, dataset


class TestRoutes(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(DEMO)
        app.dependency_overrides[dataset] = lambda: self.data
        self.addCleanup(app.dependency_overrides.pop, dataset)
        self.client = self.enterContext(TestClient(app))

    def query(self, flight_code="RX101", **params):
        res = self.client.post("/v1/route", json={"flight_code": flight_code, **params})
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.headers["cache-control"], "no-store")
        reply = res.json()
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(reply)
        return reply

    def test_readiness(self):
        self.assertEqual(self.client.get("/health").json()["mode"], "simulation")
        self.assertEqual(self.client.get("/v1/flights").json()["flights"], DEMO["flights"])
        self.assertIn("/v1/route", self.client.get("/openapi.json").json()["paths"])

    def test_four_examples(self):
        for code, busy, coffee, duration, margin, advice, gate in [
            ("RX101", False, False, 30, 55, "PAUSE_OPTION", "gate.A03"),
            ("RX101", False, True, 48, 37, "PAUSE_SELECTED", "gate.A03"),
            ("RX102", False, True, 29, -13, "TIGHT", "gate.A01"),
            ("RX101", True, True, 36, 49, "DETOUR", "gate.A03"),
        ]:
            with self.subTest(code=code, busy=busy, coffee=coffee):
                p = self.query(code, busy=busy, coffee=coffee)["payload"]
                self.assertEqual((p["duration_min"], p["margin_min"], p["advice"], p["gate_id"]),
                                 (duration, margin, advice, gate))
                self.assertEqual(p["node_ids"][-1], gate)
                self.assertEqual(len(p["node_ids"]), len(p["edge_ids"]) + 1)
                self.assertEqual("east_in" in p["edge_ids"], busy)

    def test_unknown_or_ambiguous(self):
        self.assertEqual(self.query("RX999")["payload"], {"reason": "UNKNOWN"})
        self.data["flights"].append(dict(self.data["flights"][0], id="second"))
        answer = self.query()
        self.assertEqual(answer["decision"], "SELECT")
        self.assertEqual(answer["payload"], {"reason": "AMBIGUOUS"})

    def test_reassigned_gate_and_revision(self):
        before = self.query("RX102")
        self.data["flights"][1]["gate_id"] = "gate.B04"
        self.data["revision"] += 1
        after = self.query("RX102")
        self.assertGreater(after["revision"], before["revision"])
        self.assertNotEqual(after["session_id"], before["session_id"])
        self.assertEqual(after["payload"]["gate_id"], "gate.B04")
        self.assertNotIn("gate.A01", after["payload"]["node_ids"])

    def test_status_and_missing_gate(self):
        f = self.data["flights"][0]
        for status in ("STALE", "CANCELLED"):
            f["state"] = status
            self.assertEqual(self.query()["payload"], {"reason": status})
        f.update(state="PLANNED", gate_id="gate.Z99")
        self.assertEqual(self.query()["payload"], {"reason": "UNKNOWN_GATE"})

    def test_closures(self):
        self.data["closed_edges"] = ["cafe_in"]
        direct = self.query(coffee=True)["payload"]
        self.assertEqual((direct["duration_min"], direct["advice"]), (30, "DIRECT"))
        self.data["closed_edges"] = ["central_in"]
        self.assertEqual(self.query()["payload"]["duration_min"], 36)
        self.data["closed_edges"] = ["hall_a"]
        self.assertEqual(self.query()["payload"], {"reason": "NO_PATH"})
        self.data["closed_edges"] = ["missing"]
        self.assertEqual(self.query()["payload"], {"reason": "SOURCE_UNAVAILABLE"})

    def test_small_penalty(self):
        self.data["delay_busy_min"] = 3
        p = self.query(busy=True)["payload"]
        self.assertIn("central_in", p["edge_ids"])
        self.assertEqual((p["duration_min"], p["advice"]), (33, "DIRECT"))

    def test_coffee_cutoff_and_date_change(self):
        self.data["clock"] = "2030-06-17T15:37:00Z"
        self.assertEqual(self.query(coffee=True)["payload"]["advice"], "DIRECT")
        self.assertEqual(self.query("RX102")["payload"], {"reason": "STATUS_UNCERTAIN"})
        self.data["clock"] = "2030-06-17T23:50:00Z"
        self.data["flights"][0]["boarding_at"] = "2030-06-18T00:50:00Z"
        p = self.query()["payload"]
        self.assertEqual((p["arrival_at"], p["margin_min"]), ("2030-06-18T00:20:00Z", 10))

    def test_strict_input(self):
        for patch in ({"busy": 1}, {"coffee": "false"}, {"gate": "A03"}, {"flight_code": " "},
                      {"flight_code": 102}, {"flight_code": "RX101!"}):
            with self.subTest(patch=patch):
                res = self.client.post("/v1/route", json={"flight_code": "RX101", **patch})
                self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
