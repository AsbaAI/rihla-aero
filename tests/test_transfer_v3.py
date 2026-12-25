"""Traversée des trois bornes depuis un navigateur. Données fictives uniquement."""

import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from services import main
from services.core.app import DEMO
from services.terminal import api, commerce
from services.terminal.runtime import Lab
from services.terminal.schemas import Settings


class TransferV3(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.set_lab()
        self.client = self.enterContext(TestClient(main.app, headers={"X-Rihla": "1"}))

    def set_lab(self):
        self.lab = Lab()
        for module in main, api:
            self.enterContext(patch.object(module, "lab", self.lab))

    def post(self, path, expected=200, **data):
        r = self.client.post("/v2/" + path, json=data)
        self.assertEqual(r.status_code, expected, r.text)
        return r.json()

    def issue(self, kiosk="B01", remember=True, **target):
        sid = self.post("session", kiosk=kiosk, lang="ar")["session_id"]
        r = self.post("route", session_id=sid, accessible=True, **(target or {"flight_code": "RX103"}))
        self.assertEqual(r["decision"], "GUIDE")
        return self.post("transfer", journey=True, session_id=sid, remember=remember,
                         audio=True, slow=True, contrast=True, seated=True, large=True)

    def scan(self, image):
        with Image.open(BytesIO(base64.b64decode(image.split(",")[1]))) as decoded:
            buf = BytesIO()
            decoded.convert("RGB").save(buf, format="JPEG")
        r = self.client.post("/v2/resume-qr", content=buf.getvalue(), headers={"Content-Type": "image/jpeg"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["code"]

    def test_full_journey_scan_then_code_and_forget(self):
        issued = self.issue()
        self.assertEqual(issued["expires_in"], 3600)
        qr = self.scan(issued["image"])
        self.assertRegex(qr, r"^NOURIA1:[A-Za-z0-9_-]{32}$")
        self.assertIsNone(self.scan(commerce.png("RX103")))
        self.post("resume", 404, code=qr, kiosk="B01")
        at_two = self.post("resume", code=qr, kiosk="B02")
        at_three = self.post("resume", code=issued["code"], kiosk="B03")
        for state in at_two, at_three:
            self.assertEqual((state["lang"], state["gate_id"]), ("ar", "gate.B04"))
            for field in "remember accessible large seated contrast slow audio on_path".split():
                self.assertTrue(state[field], field)
        self.assertLessEqual(at_three["remaining_ms"], at_two["remaining_ms"])
        self.post("route", 410, session_id=at_two["session_id"], flight_code="RX103")
        r = self.post("route", session_id=at_three["session_id"], flight_code="RX103",
                      flight_id=at_three["flight_id"], accessible=True)
        self.assertEqual(r["payload"]["node_ids"], ["node.hallB", "gate.B04"])
        self.assertEqual(at_three["remaining_nodes"], r["payload"]["node_ids"])
        self.assertEqual(at_two["simulated_clock"][11:16], "15:14")
        self.assertEqual(at_three["simulated_clock"][11:16], "15:32")
        self.assertEqual((r["payload"]["arrival_at"][11:16], r["payload"]["margin_min"]), ("15:37", 3))
        self.assertFalse(r["payload"].get("can_wait"))
        self.post("forget", code=qr)
        self.post("resume", 404, code=issued["code"], kiosk="B03")
        self.assertFalse(self.lab.sessions)

    def test_direct_changed_gate_off_path_and_replacement(self):
        code = self.issue()["code"]
        changed = deepcopy(DEMO)
        next(f for f in changed["flights"] if f["code"] == "RX103")["gate_id"] = "gate.A03"
        with patch.object(api, "feed", return_value=("fids", changed)):
            r = self.post("resume", code=code, kiosk="B03")
            self.assertFalse(r["on_path"])
            self.assertEqual(r["remaining_nodes"], [])
            self.assertIsNone(r["simulated_clock"])
        self.assertFalse(self.post("resume", code=self.issue(flight_code="RX101")["code"], kiosk="B03")["on_path"])
        sid = self.post("resume", code=code, kiosk="B02")["session_id"]
        self.post("route", session_id=sid, flight_code="RX103")
        new = self.post("transfer", session_id=sid, journey=True, remember=True)["code"]
        self.post("resume", 404, code=code, kiosk="B03")
        self.post("resume", 404, code=new, kiosk="B02")
        direct = self.post("resume", code=new, kiosk="B03")
        self.assertTrue(direct["on_path"])
        self.assertEqual(direct["simulated_clock"][11:16], "15:32")

    def test_one_use_poi_without_extra_preferences(self):
        issued = self.issue(remember=False, poi="poi.wc")
        qr = self.scan(issued["image"])
        r = self.post("resume", code=issued["code"], kiosk="B03")
        self.assertEqual(r["poi"], "poi.wc")
        self.assertTrue(r["accessible"])
        for field in "remember seated large contrast slow audio on_path".split():
            self.assertFalse(r[field], field)
        self.post("resume", 404, code=qr, kiosk="B03")
        self.post("transfer", 409, session_id=r["session_id"], journey=True)

    def test_changed_access_late_flight_and_active_session_revocation(self):
        code = self.issue()["code"]
        self.lab.configure(Settings(closed=["gate_b04"]))
        r = self.post("resume", kiosk="B02", code=code)
        self.assertFalse(r["on_path"])
        result = self.post("route", session_id=r["session_id"], flight_code="RX103")
        self.assertEqual(result["decision"], "BLOCK")
        self.lab.configure(Settings())
        late = {**DEMO, "clock": "2030-06-17T15:59:00Z"}
        for source, data in (("fids", late), ("unavailable", DEMO)):
            with patch.object(api, "feed", return_value=(source, data)):
                self.assertFalse(self.post("resume", kiosk="B03", code=code)["on_path"])
        current = self.post("resume", kiosk="B02", code=code)["session_id"]
        self.post("forget", code=code)
        self.post("route", 410, session_id=current, flight_code="RX103")
        self.post("resume", 404, kiosk="B03", code=code)

    def test_competing_qr_and_digits_single_use(self):
        issued = self.issue(remember=False)
        qr = self.scan(issued["image"])

        def claim(params):
            kiosk, code = params
            return self.client.post("/v2/resume", json={"kiosk": kiosk, "code": code})

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(claim, [("B02", issued["code"]), ("B03", qr)]))
        self.assertEqual(sorted(r.status_code for r in results), [200, 404])
        sid = next(r.json()["session_id"] for r in results if r.status_code == 200)
        self.post("forget", code=qr)
        self.post("route", 410, session_id=sid, flight_code="RX103")

    def test_status_revocation_without_touching_session(self):
        code = self.issue()["code"]
        sid = self.post("resume", kiosk="B02", code=code)["session_id"]
        last = self.lab.sessions[sid].last

        def valid(kiosk):
            return self.client.get("/v2/status?kiosk=" + kiosk,
                                   headers={"X-Session-ID": sid}).json()["session_valid"]

        self.assertNotIn("session_valid", self.client.get("/v2/status?kiosk=B02").json())
        self.assertTrue(valid("B02"))
        self.assertFalse(valid("B03"))
        self.assertEqual(self.lab.sessions[sid].last, last)
        self.post("resume", kiosk="B03", code=code)
        self.assertFalse(valid("B02"))
        sid = self.post("resume", kiosk="B02", code=code)["session_id"]
        self.post("forget", code=code)
        self.assertFalse(valid("B02"))

    def test_web_scope_and_fixed_kiosk(self):
        for field in "interactive web_demo protected".split():
            self.enterContext(patch.object(main.app.state, field, True))
        issued = self.issue()
        qr = self.scan(issued["image"])
        with patch.dict(os.environ, NOURIA_KIOSK_ID="B03"):
            self.assertEqual(self.client.get("/v2/status?kiosk=B01").status_code, 403)
            self.post("session", 403, kiosk="B02")
            self.post("resume", 403, kiosk="B02", code=qr)
            status = self.client.get("/v2/status?kiosk=B03").json()
            self.assertTrue(status["handoff"] and status["fixed_kiosk"])
            resumed = self.post("resume", kiosk="B03", code=qr)
            self.assertTrue(self.lab.get(resumed["session_id"]).interactive)
        with patch.object(main.app.state, "protected", False):
            self.assertFalse(self.client.get("/v2/status").json()["handoff"])
            for path in "resume-qr resume transfer forget".split():
                self.post(path, 404)

    def test_persistent_opt_in_expiry_and_alert(self):
        directory = self.enterContext(TemporaryDirectory())
        db = Path(directory) / "journeys.sqlite3"
        os.environ.update(NOURIA_HANDOFF_DB=str(db), NOURIA_HANDOFF_KEY="t" * 32)
        self.set_lab()
        issued = self.issue()
        qr = self.scan(issued["image"])
        once = self.issue(remember=False)
        self.assertNotIn(qr.encode(), db.read_bytes())
        self.assertNotIn(issued["code"].encode(), db.read_bytes())
        self.set_lab()
        self.post("resume", 404, kiosk="B03", code=once["code"])
        self.post("resume", kiosk="B03", code=qr)
        self.post("forget", code=issued["code"])
        self.set_lab()
        self.assertFalse(self.lab.passes)
        self.issue()
        self.lab.configure(Settings(alert="paused"))
        self.set_lab()
        self.assertFalse(self.lab.passes)
        self.issue()
        with patch("time.time", return_value=time.time() + 3601):
            self.set_lab()
            self.assertFalse(self.lab.passes)
