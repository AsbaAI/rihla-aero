"""Parcours v2, concurrence, console, isolement caméra et aide humaine."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import io
import os
import secrets
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from services.main import app
from services.core.app import DEMO
from services.terminal.api import _cache
from services.terminal.runtime import lab
from services.terminal.schemas import Settings


class Terminal(unittest.TestCase):
    def setUp(self):
        key = secrets.token_hex(20)
        self.enterContext(
            patch.dict(
                os.environ,
                RIHLA_ADMIN_TOKEN=key,
                RIHLA_FIDS_URL="",
                RIHLA_LLM_URL="",
                RIHLA_RTSP_URL="",
                RIHLA_YOLO_ONNX="",
            )
        )
        _cache.clear()
        lab.configure(Settings())
        lab.requests.clear()
        lab.errors.clear()
        lab.all_errors.clear()
        self.admin = {"Authorization": "Bearer " + key}
        self.c = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.post("session", kiosk="B01", lang="fr")["session_id"]

    def post(self, path, status=200, **data):
        auth = self.admin if path.startswith("admin/") else {}
        r = self.c.post("/v2/" + path, headers=auth, json=data)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def settings(self, status=200, **changes):
        return self.post("admin/config", status, **{**lab.settings.model_dump(), **changes})

    def route(self, **opts):
        return self.post("route", **{"session_id": self.sid, "flight_code": "RX101", **opts})

    def test_all_steps(self):
        for code, gate in (("RX101", "gate.A03"), ("RX102", "gate.A01"), ("RX103", "gate.B04")):
            for accessible in [True, False]:
                p = self.route(flight_code=code, accessible=accessible)["payload"]
                self.assertEqual(p["gate_id"], gate)
                self.assertEqual(p["node_ids"][1:], [s["to"] for s in p["steps"]])
                self.assertEqual(p["node_ids"][:-1], [s["from"] for s in p["steps"]])
                self.assertEqual(sum(s["minutes"] for s in p["steps"]), p["duration_min"])
                self.assertEqual(all(s["step_free"] for s in p["steps"]), accessible)
        self.assertEqual(self.route(coffee=True)["payload"]["duration_min"], 48)
        self.settings(force_busy=True)
        self.assertEqual(self.route(coffee=True)["payload"]["duration_min"], 36)
        self.settings(closed=["hall_a"])
        self.assertEqual(self.route()["payload"]["reason"], "NO_PATH")
        self.assertEqual(self.route(flight_code="RX103")["decision"], "GUIDE")

    def test_pois_all_kiosks(self):
        for kiosk in ["B01", "B02", "B03"]:
            sid = self.post("session", kiosk=kiosk)["session_id"]
            for p in self.c.get("/v2/status", params={"kiosk": kiosk}).json()["pois"]:
                res = self.post("route", session_id=sid, poi=p["id"], accessible=True)
                self.assertEqual(res["payload"]["node_ids"][-1], p["id"])
                self.assertNotIn("boarding_at", res["payload"])
            self.post("route", 422, session_id=sid, poi="poi.secret")
            self.post("route", 422, session_id=sid, poi="poi.help", flight_code="RX101")

    def test_gallery_access_and_compatible_guidance(self):
        with patch.dict(os.environ, NOURIA_KIOSK_ID="B03"):
            self.assertEqual(self.c.get("/v2/presence?kiosk=B02").status_code, 403)
        self.post("session", 422, kiosk="B04")
        self.assertEqual(self.c.get("/v2/status?kiosk=B04").status_code, 422)
        status = self.c.get("/v2/status?kiosk=B03").json()
        self.assertEqual({p["id"] for p in status["pois"]},
                         {"poi.help", "poi.cafe", "poi.prayer", "poi.wc"})
        sid = self.post("session", kiosk="B03")["session_id"]
        for code, edges in (("RX103", ["gate_b04"]), ("RX102", ["hallB_hallA", "gate_a01"]),
                            ("RX101", ["hallB_hallA", "gate_a03"])):
            guide = self.post("route", session_id=sid, flight_code=code, accessible=True,
                              coffee=True, busy=True)["payload"]
            self.assertEqual(guide["node_ids"][0], "node.hallB")
            self.assertEqual(guide["edge_ids"], edges)
            self.assertNotIn("video", guide)
            self.assertNotIn("offer", guide)
            self.assertTrue(all(s["step_free"] for s in guide["steps"]))
            if code == "RX103":
                self.assertEqual(guide["steps"][0]["turn"], "right")
                self.assertEqual(guide["duration_min"], 5)
            else:
                self.assertEqual([step["turn"] for step in guide["steps"]], ["left", "straight"])
        for poi in ("node.checkin", "poi.train"):
            blocked = self.post("route", session_id=sid, poi=poi)
            self.assertEqual(blocked["payload"]["reason"], "NO_PATH")
        self.settings(closed=["hallB_hallA"])
        self.assertEqual(self.post("route", session_id=sid, flight_code="RX102")["decision"], "BLOCK")
        self.assertEqual(self.route(flight_code="RX102")["decision"], "GUIDE")

    def test_gallery_information_instead_of_return_through_formalities(self):
        sid = self.post("session", kiosk="B03")["session_id"]
        for text in ("Zone 1", "Check-in", "Où se trouve la gare ?", "la gare et l’information"):
            response = self.post("ask", session_id=sid, text=text)
            self.assertEqual((response["intent"], response["poi"]), ("gallery_help", "poi.help"))
        response = self.post("ask", session_id=sid, text="Café puis train")
        self.assertEqual(response["choices"], ["poi.cafe", "poi.help"])
        self.assertEqual(self.post("ask", session_id=sid, text="J’ai perdu ma fille à la gare")["assist"],
                         "lost_child")

    def test_one_time_transfer_recalculates(self):
        self.route(accessible=True)
        code = self.post("transfer", session_id=self.sid, lang="ar")["code"]
        self.post("route", 410, session_id=self.sid, flight_code="RX101")
        self.post("resume", 404, code=code, kiosk="B01")

        def claim(i):
            return self.c.post("/v2/resume", json={"kiosk": "B02", "code": code})

        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(claim, [0, 1]))
        self.assertEqual(sorted(c.status_code for c in claims), [200, 404])
        r = next(c.json() for c in claims if c.status_code == 200)
        self.assertTrue(r["accessible"])
        self.assertEqual(r["lang"], "ar")
        self.assertEqual(self.route(session_id=r["session_id"])["payload"]["duration_min"], 22)

    def test_expiry_and_isolation(self):
        self.route()
        other = self.post("session", kiosk="B01")["session_id"]
        for key, expected in [(self.sid, "RX101"), (other, None)]:
            self.assertEqual(
                self.post("ask", session_id=key, text="Where is my gate?")["flight_code"], expected
            )
        code = self.post("transfer", session_id=self.sid, lang="ar")["code"]
        lab.passes[code] = (0, *lab.passes[code][1:])
        self.post("resume", 404, code=code, kiosk="B02")
        lab.sessions[other].last -= 121
        self.post("ask", 410, session_id=other, text="bonjour")
        self.post("end", session_id=other)

    def test_exercise_closes_sessions_and_hides_ad(self):
        self.settings(ad="Café du hall", ad_flight="RX999")
        self.assertIsNone(self.c.get("/v2/status").json()["ad"])
        self.settings(ad_flight="RX101")
        self.assertTrue(self.c.get("/v2/status").json()["ad"])
        self.route()
        code = self.post("transfer", session_id=self.sid)["code"]
        self.settings(alert="staff")
        status = self.c.get("/v2/status").json()
        self.assertFalse(status["ad"] or status["flights"])
        self.assertIn("EXERCICE", status["alert"])
        self.post("session", 409, kiosk="B01")
        self.settings(alert="off")
        self.post("resume", 404, kiosk="B02", code=code)

    def test_touch_urgent_help_retires_route(self):
        for kind in ("lost_child", "medical"):
            self.route()
            result = self.post("assist", session_id=self.sid, kind=kind)
            self.assertFalse(result["delivered"])
            self.post("transfer", 409, session_id=self.sid, remember=True)

    def test_emergency_needs_no_flight_feed(self):
        with patch("services.terminal.api.feed", side_effect=AssertionError("no network")):
            for text, intent in (("Mi hijo no respira", "medical"),
                                 ("Il y a de la fumée dans les toilettes", "security"),
                                 ("Ma femme a disparu", "missing_person")):
                r = self.post("ask", session_id=self.sid, text=text, language_mode="auto")
                self.assertEqual((r["agent"], r["intent"]), ("assistance", intent))
                self.assertIn("B01", r["message"])
                self.assertFalse(r["poi"] or r["flight_code"])
        self.assertFalse(lab.requests)

    def test_assist_and_ack(self):
        with patch("services.terminal.api.feed", side_effect=AssertionError("no network")):
            r = self.post("ask", session_id=self.sid, text="Je ne trouve plus mon enfant")
        self.assertEqual(r["assist"], "lost_child")
        issue = self.post("assist", session_id=self.sid, kind="lost_child")
        self.assertFalse(issue["delivered"])
        self.assertEqual(issue, self.post("assist", session_id=self.sid, kind="lost_child"))
        self.post("end", session_id=self.sid)
        r = self.c.get("/v2/admin/overview", headers=self.admin)
        self.assertNotIn(self.sid, r.text)
        self.assertNotIn("mon enfant", r.text)
        self.assertEqual(len(r.json()["requests"]), 1)
        self.post("admin/ack/" + issue["reference"])
        self.post("admin/ack/" + issue["reference"], 404)

    def test_only_admin(self):
        for p in ["config", "source", "ack/ref"]:
            self.assertEqual(self.c.post("/v2/admin/" + p, json={}).status_code, 401)
        self.assertEqual(self.c.get("/v2/admin/overview").status_code, 401)
        self.assertEqual(
            self.c.post(
                "/v2/session", json={"kiosk": "B01"}, headers={"Sec-Fetch-Site": "cross-site"}
            ).status_code,
            403,
        )
        self.settings(422, closed=["unknown"])
        self.settings(422, idle_fps=4, active_fps=3)
        self.settings(409, llm=True)
        self.settings(409, model="yolo")
        self.post("admin/source", 422, source="03", role="kiosk")
        self.post("admin/source", 409, source="rtsp", role="corridor")
        self.post("admin/source", 422, source="https://example.invalid", role="corridor")

    def test_qr_confirmation(self):
        image = self.c.get("/v2/ticket/RX102.png")
        b = io.BytesIO()
        Image.open(io.BytesIO(image.content)).convert("RGB").save(b, "JPEG")

        def send(raw, role="kiosk", scan="true"):
            return self.c.post(
                f"/v2/vision/frame?role={role}&scan={scan}",
                content=raw,
                headers={"Content-Type": "image/jpeg", "X-Session-ID": self.sid},
            )

        self.assertEqual(send(b.getvalue(), "corridor").status_code, 409)
        self.assertIsNone(send(b.getvalue(), scan="false").json()["flight_code"])
        self.assertEqual(send(b.getvalue()).json()["flight_code"], "RX102")
        self.post("transfer", 409, session_id=self.sid)
        self.assertEqual(self.route(flight_code="RX102")["payload"]["gate_id"], "gate.A01")
        self.post("vision/reset", session_id=self.sid)
        self.assertEqual(send(b"invalid").status_code, 422)
        self.assertEqual(send(bytes(2097153)).status_code, 413)
        self.settings(scan=False)
        self.assertEqual(send(b.getvalue()).status_code, 409)
        self.assertFalse(lab.sessions[self.sid].engines)
        self.post("end", session_id=self.sid)
        self.assertEqual(send(b.getvalue()).status_code, 410)

    def test_usb_reader_returns_only_a_candidate(self):
        record = "M1" + "TEST/SPECIMEN".ljust(20) + "EABC1234CMNCDGRX 00102" + "001Y001A00001100"
        before = lab.sessions[self.sid].last
        for code, expected in (
            ("rx 00101", "RX101"),
            (record, "RX102"),
            (record.replace("M1", "M2"), None),
            ("VOL: RX102", None),  # texte qui serait reconnu en mode OCR
            ("X" * 4096, None),
        ):
            with self.subTest(expected=expected):
                result = self.post("vision/code", session_id=self.sid, code=code)
                self.assertEqual(result, {"flight_code": expected})
        session = lab.sessions[self.sid]
        self.assertEqual(session.last, before)
        self.assertIsNone(session.flight_code)
        self.assertFalse(session.engines)
        self.assertNotIn("SPECIMEN", str(lab.snapshot()))
        self.post("transfer", 409, session_id=self.sid)
        self.assertEqual(self.route(flight_code="RX102")["payload"]["gate_id"], "gate.A01")

    def test_usb_reader_respects_input_and_session_controls(self):
        for code in ("", 123, "RX102".ljust(4097)):
            result = self.post("vision/code", 422, session_id=self.sid, code=code)
            self.assertEqual(result, {"detail": "INVALID_INPUT"})
        self.post("vision/code", 422, session_id=self.sid, code="RX102", ocr=True)
        self.settings(scan=False)
        self.post("vision/code", 409, session_id=self.sid, code="RX102")
        self.settings(scan=True, vision=False)
        self.post("vision/code", 409, session_id=self.sid, code="RX102")
        self.settings(vision=True, alert="paused")
        self.post("vision/code", 409, session_id=self.sid, code="RX102")
        self.settings(alert="off")
        self.post("vision/code", 410, session_id=self.sid, code="RX102")

    def test_closed_feed(self):
        with patch(
            "services.terminal.api.feed", return_value=("unavailable", {**DEMO, "flights": []})
        ):
            self.assertEqual(self.route()["payload"]["reason"], "SOURCE_UNAVAILABLE")
            self.assertEqual(
                self.post("route", session_id=self.sid, poi="poi.help")["decision"], "GUIDE"
            )

    def test_server_corridor(self):
        self.post("admin/source", source="03", role="corridor")
        try:
            until = time.monotonic() + 7
            while time.monotonic() < until and not lab.busy():
                time.sleep(0.1)
            self.assertTrue(lab.busy())
            self.assertEqual(self.route()["payload"]["duration_min"], 36)
            self.assertFalse(self.c.get("/v2/status").json()["present"])
        finally:
            self.post("admin/source", source="off", role="corridor")
        self.assertEqual(self.route()["payload"]["duration_min"], 30)

    def test_manual_gate_is_not_a_flight(self):
        for q in ["A03", "Où est la porte A03 ?", "Gate A 03"]:
            obj = self.post("ask", session_id=self.sid, text=q)
            self.assertIsNone(obj["flight_code"])
            self.assertEqual(obj["poi"], "gate.A03")
            result = self.post("route", session_id=self.sid, poi=obj["poi"])
            self.assertNotIn("boarding_at", result["payload"])
        self.post("transfer", 409, session_id=self.sid)

    def test_explicit_step_free_flight_and_gate(self):
        for text, lang, destination in (
            ("Je veux rejoindre le vol RX101 sans escaliers.", "fr", "RX101"),
            ("I need to get to RX101 without stairs", "en", "RX101"),
            ("أريد الوصول إلى الرحلة RX101 بدون سلالم", "ar", "RX101"),
            ("Comment aller à la porte A03 sans marches ?", "fr", "gate.A03"),
            ("How do I get to gate A03 without stairs?", "en", "gate.A03"),
            ("عافاك فين كاينا البوابة A03 بلا الدروج؟", "ar", "gate.A03"),
        ):
            with self.subTest(text=text):
                sid = self.post("session", kiosk="B01")["session_id"]
                msg = self.post("ask", session_id=sid, text=text)
                self.assertTrue(msg["accessible"])
                self.assertEqual(msg["lang"], lang)
                self.assertEqual(msg["flight_code"] or msg["poi"], destination)
                target = {key: msg[key] for key in ("flight_code", "poi", "accessible")}
                guide = self.post("route", session_id=sid, **target)["payload"]
                self.assertEqual(guide["duration_min"], 36)
                self.assertTrue(all(step["step_free"] for step in guide["steps"]))
                self.post("end", session_id=sid)

    def test_step_free_followup_and_explicit_reset(self):
        def ask(text):
            return self.post("ask", session_id=self.sid, text=text)

        msg = ask("Trajet sans marches")
        self.assertEqual(msg["intent"], "step_free")
        self.assertTrue(self.route(accessible=msg["accessible"])["payload"]["accessible"])
        self.assertFalse(self.route(accessible=False)["payload"]["accessible"])
        msg = ask("Sans escaliers")
        self.assertEqual(msg["flight_code"], "RX101")
        self.assertTrue(self.route(accessible=msg["accessible"])["payload"]["accessible"])
        self.assertIsNone(ask("Mon vol vers Madrid sans escalier")["flight_code"])
        self.post("route", session_id=self.sid, poi="gate.B04")
        self.assertEqual(ask("Step-free please")["poi"], "gate.B04")
        self.assertEqual(ask("Je veux un fauteuil roulant")["assist"], "staff")

    def test_coffee_uses_flight_margin(self):
        for code, text, expected in (
            ("RX102", "Puis-je prendre un café avant l’embarquement ?", "TIGHT"),
            ("RX102", "Can I grab a coffee before boarding?", "TIGHT"),
            ("RX101", "واش نقدر نشرب قهوة قبل الصعود؟", "PAUSE_SELECTED"),
        ):
            with self.subTest(text=text):
                self.route(flight_code=code)
                msg = self.post("ask", session_id=self.sid, text=text)
                self.assertEqual(msg["intent"], "coffee_flight")
                self.assertIsNone(msg["poi"])
                self.assertEqual(msg["flight_code"], code)
                guide = self.route(flight_code=msg["flight_code"], coffee=msg["coffee"])["payload"]
                self.assertEqual(guide["advice"], expected)
                self.assertIn("margin_min", guide)
                self.assertEqual("poi.cafe" in guide["node_ids"], expected == "PAUSE_SELECTED")
        msg = self.post("ask", session_id=self.sid, text="Un café avant le vol RX999 ?")
        self.assertEqual(msg["intent"], "unknown")
        self.assertIsNone(msg["poi"])
        self.assertIsNone(msg["flight_code"])
        self.assertEqual(self.post("ask", session_id=self.sid, text="Café")["poi"], "poi.cafe")

    def test_baggage_claim_does_not_report_a_loss(self):
        for text in ("Où récupérer mes bagages ?", "Where is baggage claim?", "أين أستلم أمتعتي؟"):
            msg = self.post("ask", session_id=self.sid, text=text)
            self.assertEqual(msg["intent"], "baggage_claim", text)
            self.assertIsNone(msg["poi"])

    def test_scan_request_keeps_confirmation_voluntary(self):
        for text in ("Je veux scanner mon billet", "Je veux scanner", "Scan my boarding pass",
                     "أريد مسح بطاقة الصعود", "بغيت نسكاني التذكرة"):
            msg = self.post("ask", session_id=self.sid, text=text)
            self.assertEqual(msg["intent"], "scan_ticket", text)
            self.assertIsNone(msg["poi"])
            self.assertIsNone(msg["flight_code"])
            self.assertFalse(lab.sessions[self.sid].engines)
        for text in ("Je ne veux pas scanner mon billet", "Mon enfant a disparu, je veux scanner mon billet"):
            self.assertNotEqual(self.post("ask", session_id=self.sid, text=text)["intent"], "scan_ticket")
        self.settings(scan=False)
        self.assertEqual(self.post("ask", session_id=self.sid, text="Scan my ticket")["intent"],
                         "scan_unavailable")

    def test_ask_clears_outdated_selection(self):
        for q in (
            "RX101 ou RX102", "Vol RX999", "Vol RX102", "Où sont les toilettes ?",
            "Je ne trouve plus mon enfant",
        ):
            with self.subTest(q=q):
                self.route()
                self.post("ask", session_id=self.sid, text=q)
                again = self.post("ask", session_id=self.sid, text="Where is my gate?")
                self.assertIsNone(again["flight_code"])
                self.post("transfer", 409, session_id=self.sid)
        self.route()
        self.post("ask", session_id=self.sid, text="Merci")
        again = self.post("ask", session_id=self.sid, text="Where is my gate?")
        self.assertEqual(again["flight_code"], "RX101")

    def test_congestion_only_affects_reachable_corridor(self):
        # Après le passage central, B02 conserve le même chemin et sa pause.
        b02 = self.post("session", kiosk="B02")["session_id"]
        for options in ({"session_id": b02}, {"accessible": True}):
            with self.subTest(options=options):
                before = self.route(**options, coffee=True)["payload"]
                after = self.route(**options, coffee=True, busy=True)["payload"]
                self.assertEqual(after, before)
        self.settings(closed=["central_out"])
        self.assertEqual(self.route(busy=True)["payload"], self.route()["payload"])
        self.settings(closed=["east_in", "cafe_in"])
        p = self.route(busy=True)["payload"]
        self.assertEqual(p["duration_min"], 42)
        self.assertEqual(p["steps"][0]["minutes"], 17)

    def test_transfer_keeps_flight_identity_and_rechecks_gate(self):
        p = self.route()["payload"]
        code = self.post("transfer", session_id=self.sid)["code"]
        r = self.post("resume", kiosk="B02", code=code)
        self.assertEqual(r["flight_id"], p["flight_id"])
        changes = deepcopy(DEMO)
        with patch("services.terminal.api.feed", return_value=("fids", changes)):
            first = changes["flights"][0]
            first["gate_id"] = "gate.B04"
            new = self.route(session_id=r["session_id"])["payload"]
            self.assertEqual((new["gate_id"], new["duration_min"]), ("gate.B04", 23))
            first["id"] = "next.day.RX101"
            blocked = self.route(session_id=r["session_id"])
            self.assertEqual(blocked["decision"], "BLOCK")
            self.assertEqual(blocked["payload"]["reason"], "STATUS_UNCERTAIN")

    def test_departure_id_and_duplicate_code(self):
        first = DEMO["flights"][0]
        self.assertEqual(self.route(flight_id=first["id"])["decision"], "GUIDE")
        self.assertEqual(self.route(flight_id="another.departure")["decision"], "BLOCK")
        self.post("transfer", 409, session_id=self.sid)
        self.post("route", 422, session_id=self.sid, flight_id=first["id"], poi="poi.help")
        other = {**first, "id": "next.day.RX101"}
        dupes = {**DEMO, "flights": [first, other]}
        with patch("services.terminal.api.feed", return_value=("fids", dupes)):
            self.assertEqual(self.route(flight_id=first["id"])["payload"]["reason"], "AMBIGUOUS")

    def test_status_retires_departure_and_targeted_ad(self):
        self.settings(ad="Café du hall", ad_flight="RX101")
        data = deepcopy(DEMO)
        data["clock"] = data["flights"][0]["boarding_at"]
        with patch("services.terminal.api.feed", return_value=("fids", data)):
            status = self.c.get("/v2/status").json()
            self.assertIsNone(status["ad"])
            self.assertEqual(status["flights"][0]["state"], "UNKNOWN")
            self.assertIsNone(status["flights"][0]["gate_id"])
            self.assertEqual(self.route()["decision"], "BLOCK")
            self.assertEqual(data["flights"][0]["state"], "PLANNED")

    def test_fids_ttl_limits_guidance(self):
        now = datetime.fromisoformat(DEMO["clock"])
        data = {**DEMO, "feed_as_of": (now - timedelta(seconds=57)).isoformat()}
        with patch("services.terminal.api.feed", return_value=("fids", data)):
            response = self.route()
            self.assertEqual(datetime.fromisoformat(response["valid_until"]), now + timedelta(seconds=3))

    def test_outage_keeps_services_on_current_clock(self):
        with patch.dict(os.environ, RIHLA_FIDS_URL="http://127.0.0.1:8760/unused"), patch(
            "services.terminal.api.load_dataset", side_effect=AssertionError("cache actif")
        ):
            _cache.update(until=time.monotonic() + 3, data=None)
            before = datetime.now(timezone.utc)
            state = self.c.get("/v2/status").json()
            self.assertEqual(state["source"], "unavailable")
            self.assertFalse(state["flights"])
            route = self.post("route", session_id=self.sid, poi="poi.help")
            after = datetime.now(timezone.utc)
            for stamp in (state["clock"], route["as_of"]):
                self.assertLessEqual(before, datetime.fromisoformat(stamp))
                self.assertLessEqual(datetime.fromisoformat(stamp), after)

    @patch.dict(os.environ, RIHLA_FIDS_URL="https://example.invalid/departures")
    @patch("services.agents.feed.request_json")
    def test_feed_cannot_undo_cancellation_with_an_older_snapshot(self, request_json):
        now = datetime.now(timezone.utc)
        flight = {**DEMO["flights"][0], "boarding_at": (now + timedelta(hours=1)).isoformat()}

        def refresh(offset, revision=None, state="PLANNED"):
            snapshot = {
                "as_of": (now + timedelta(seconds=offset)).isoformat(),
                "flights": [{**flight, "state": state}],
            }
            if revision is not None:
                snapshot["revision"] = revision
            request_json.return_value = snapshot
            _cache["until"] = 0
            return self.route()

        self.assertEqual(refresh(-6, 11, "CANCELLED")["payload"]["reason"], "CANCELLED")
        for offset, revision in ((-5, 10), (-4, None), (-3, 11), (-7, 12)):
            with self.subTest(offset=offset, revision=revision):
                result = refresh(offset, revision)
                self.assertEqual(result["decision"], "BLOCK")
                self.assertEqual(result["payload"]["reason"], "SOURCE_UNAVAILABLE")
        self.assertEqual(refresh(-2, 11, "CANCELLED")["payload"]["reason"], "CANCELLED")
        self.assertEqual(refresh(-1, 12)["decision"], "GUIDE")

    @patch.dict(os.environ, RIHLA_FIDS_URL="https://example.invalid/departures")
    @patch("services.agents.feed.request_json")
    def test_unversioned_feed_uses_snapshot_time(self, request_json):
        now = datetime.now(timezone.utc)
        current = {**DEMO["flights"][0], "boarding_at": (now + timedelta(hours=1)).isoformat()}
        request_json.return_value = {"as_of": now.isoformat(), "flights": [current]}
        self.assertEqual(self.route()["decision"], "GUIDE")
        _cache["until"] = 0
        request_json.return_value["as_of"] = (now - timedelta(seconds=1)).isoformat()
        self.assertEqual(self.route()["decision"], "BLOCK")

    def test_transfer_expiring_during_resume(self):
        self.route()
        code = self.post("transfer", session_id=self.sid)["code"]
        new = lab.new

        def expire_then_create(*args):
            lab.passes[code] = (0, *lab.passes[code][1:])
            return new(*args)

        with patch.object(lab, "new", side_effect=expire_then_create):
            self.post("resume", 404, kiosk="B02", code=code)
        self.assertNotIn(code, lab.passes)
        self.assertFalse(lab.sessions)

    def test_match(self):
        self.settings(
            match=dict(team="Atlas", opponent="Lions", city="Casa", stadium="Stade démo", time="19 h")
        )
        r = self.post("ask", session_id=self.sid, text="Où se joue le match ?")
        self.assertIn("Stade démo", r["message"])


if __name__ == "__main__":
    unittest.main()
