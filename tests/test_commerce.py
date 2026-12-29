"""Recette en mémoire du mémo de trajet et du bon famille de démonstration."""

from base64 import b64decode
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
import secrets
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from PIL import Image
import zxingcpp

from services.main import app
from services.terminal import api, commerce
from services.terminal.runtime import Lab
from services.terminal.schemas import Settings


def decode(src):
    prefix, data = src.split(",", 1)
    if prefix != "data:image/png;base64":
        raise ValueError("QR invalide")
    with Image.open(BytesIO(b64decode(data))) as qr:
        return zxingcpp.read_barcode(qr).text


class CommerceTest(unittest.TestCase):
    def setUp(self):
        admin, merchant = secrets.token_hex(18), secrets.token_hex(18)
        self.enterContext(patch.dict(os.environ, RIHLA_FIDS_URL="", RIHLA_USB_KIOSK="",
                                     RIHLA_ADMIN_TOKEN=admin, RIHLA_MERCHANT_TOKEN=merchant))
        self.admin = {"Authorization": "Bearer " + admin}
        self.merchant = {"Authorization": "Bearer " + merchant}
        self.lab = Lab()
        self.enterContext(patch.object(api, "lab", self.lab))
        self.client = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.lab.new("B01", "fr")

    def post(self, url, expected=200, **body):
        r = self.client.post("/v2/" + url, json={"session_id": self.sid, **body})
        self.assertEqual(r.status_code, expected, r.status_code)
        return r.json()

    def bill(self, code, op="verify", *, admin=False, expected=200):
        base = "/v2/admin" if admin else "/v2/merchant"
        response = self.client.post(base + "/coupon/" + op, json={"code": code},
                                    headers=self.admin if admin else self.merchant)
        self.assertEqual(response.status_code, expected, response.status_code)
        return response.json()

    def test_merchant_auth_and_limited_access(self):
        self.assertEqual(self.client.get("/v2/merchant").status_code, 200)
        for path in ("admin", "merchant"):
            self.assertEqual(self.client.post("/v2/" + path + "/coupon/verify",
                                              json={"code": "dummy"}).status_code, 401)
        self.assertEqual(self.client.get("/v2/admin/overview", headers=self.merchant).status_code, 401)
        self.assertEqual(self.client.post("/v2/admin/coupon/verify", json={"code": "dummy"},
                                          headers=self.merchant).status_code, 401)

    def test_cafe_and_shop_max_one_per_session_per_place(self):
        codes = set()
        for merchant in ("coffee", "shop"):
            self.post("route", flight_code="RX101", **{merchant: True})
            coupon = self.post("coupon", merchant=merchant)
            qr = decode(coupon["image"])
            codes.add(coupon["code"])
            self.assertIn(coupon["code"], qr)
            self.assertNotIn(self.sid, qr)
            self.assertNotIn("RX101", qr)
            self.assertEqual(self.bill(qr)["merchant"], merchant)
            self.assertEqual(self.bill(coupon["code"], admin=True)["discount_percent"], 10)
            self.assertEqual(self.post("coupon", merchant=merchant)["code"], coupon["code"])
            self.bill(qr.replace("10%", "40%"), expected=410)
            self.bill(qr[1:], expected=410)
            self.assertTrue(self.bill(qr, "redeem")["used"])
            self.bill(qr, "redeem", expected=409)
            self.post("coupon", expected=409, merchant=merchant)
        self.assertEqual(len(codes), 2)
        self.assertEqual(self.lab.totals["coupon_issued"], 2)
        self.assertEqual(self.lab.totals["coupon_redeemed"], 2)

    def test_issued_coupon_survives_passenger_departure_but_expires(self):
        self.lab.configure(Settings(coupon_minutes=2))
        self.post("route", flight_code="RX101", shop=True)
        coupon = self.post("coupon", merchant="shop")
        self.assertAlmostEqual(coupon["expires_at"] - time.time(), 120, delta=2)
        self.post("end")
        self.bill(coupon["code"])
        with patch("services.terminal.commerce.time.time", return_value=coupon["expires_at"]):
            self.bill(coupon["code"], "redeem", expected=410)
            self.lab.clean()
            self.assertEqual(self.lab.coupons, {})

    def test_scans_never_qualify_stale_or_urgent_sessions(self):
        self.post("coupon", expected=409, merchant="shop")
        for attrs in (dict(flight_code="RX102", coffee=True), dict(flight_code="RX101", stay=True),
                      dict(flight_code="RX101"), dict(poi="poi.cafe"), dict(flight_code="RX101", busy=True, shop=True)):
            result = self.post("route", **attrs)
            self.assertNotIn("coupon", result["payload"])
            for merchant in ("coffee", "shop"):
                self.post("coupon", expected=409, merchant=merchant)
        self.post("route", flight_code="RX101", coffee=True)
        self.post("coupon", expected=409, merchant="shop")
        self.lab.configure(Settings(agents={"commercial": False}))
        self.post("coupon", expected=409, merchant="coffee")
        self.assertNotIn("coupon", self.post("route", flight_code="RX101", coffee=True)["payload"])
        self.post("coupon", expected=409, merchant="coffee")

    def test_atomic_redemption_on_two_terminals(self):
        self.post("route", flight_code="RX101", coffee=True)
        code = self.post("coupon", merchant="coffee")["code"]

        def redeem(_):
            r = self.client.post("/v2/merchant/coupon/redeem", json={"code": code}, headers=self.merchant)
            return r.status_code

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(redeem, range(2))), [200, 409])

    def test_change_of_environment_stops_the_demo_transaction(self):
        self.post("route", flight_code="RX101", shop=True)
        code = self.post("coupon", merchant="shop")["code"]
        with patch.dict(os.environ, RIHLA_FIDS_URL="https://fids.example.invalid"):
            self.post("coupon", expected=409, merchant="shop")
            self.bill(code, "redeem", expected=409)
        self.lab.configure(Settings(agents={"commercial": False}))
        self.bill(code, "redeem", expected=409)
        self.lab.configure(Settings(alert="staff"))
        self.bill(code, "redeem", expected=409)
        self.assertFalse(self.lab.totals.get("coupon_redeemed"))

    def test_memo_uses_validated_path_without_passenger_details(self):
        self.post("route-qr", expected=409)
        self.post("route", flight_code="RX101", accessible=True)
        for lang in ("fr", "ar", "en", "es", "ma"):
            text = decode(self.post("route-qr", lang=lang)["image"])
            self.assertIn("A03", text)
            self.assertIn("36 دقيقة" if lang in {"ar", "ma"} else "36 min", text)
            self.assertNotIn("RX101", text)
            self.assertNotIn(self.sid, text)
        self.post("route", flight_code="UNKNOWN")
        self.post("route-qr", expected=409)
        self.post("route", poi="node.checkin")
        self.assertIn("Formalités", decode(self.post("route-qr")["image"]))
        self.lab.configure(Settings(alert="paused"))
        self.post("route-qr", expected=409)

    def test_arabic_minutes_in_every_part_of_the_qr(self):
        for lang, two, plural in (("ar", "دقيقتان", "دقائق"), ("ma", "جوج دقايق", "دقايق")):
            for count, expected in ((1, "دقيقة"), (2, two), (3, f"3 {plural}"),
                                    (10, f"10 {plural}"), (11, "11 دقيقة"), (105, f"105 {plural}")):
                self.assertEqual(commerce.route_minutes(count, lang), expected)
            self.post("route", poi="poi.prayer")
            text = decode(self.post("route-qr", lang=lang)["image"])
            self.assertEqual(text.count(f"5 {plural}"), 2)  # Total et première étape.
            self.post("route", flight_code="RX101", coffee=True)
            text = decode(self.post("route-qr", lang=lang)["image"])
            self.assertIn(f"Atlas · 10 {plural}", text)
            self.assertNotRegex(text, r"\d+\s+(?:د|min)\b")

    def test_phone_route_is_anonymous_and_survives_return_to_home(self):
        self.post("route", flight_code="RX101", accessible=True)
        with patch.dict(os.environ, RENDER_EXTERNAL_HOSTNAME="nouria-test.onrender.com"):
            result = self.post("route-qr", lang="ar")
        url = decode(result["image"])
        self.assertEqual(url, result["url"])
        self.assertRegex(url, r"^https://nouria-test\.onrender\.com/v2/itinerary/[\w-]{24}$")
        path = urlsplit(url).path
        self.post("end")
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("camera=(), microphone=()", response.headers["permissions-policy"])
        self.assertIn('lang="ar" dir="rtl"', response.text)
        self.assertIn("A03", response.text)
        self.assertIn("36 دقيقة", response.text)
        self.assertNotRegex(response.text, r"\d+\s+(?:د|min)\b")
        self.assertNotIn("RX101", response.text)
        self.assertNotIn(self.sid, response.text + url)
        self.assertNotIn("<script", response.text)
        self.assertEqual(self.client.get(path + "x").status_code, 410)
        with patch.object(time, "monotonic", return_value=time.monotonic() + 901):
            self.lab.clean()
        self.assertFalse(self.lab.route_links)
        self.assertEqual(self.client.get(path).status_code, 410)

    def test_phone_route_unavailable_without_trusted_host_or_after_change(self):
        self.post("route", poi="node.checkin")
        with patch.dict(os.environ, NOURIA_ROUTE_HOST="nouria.test/other?"):
            result = self.post("route-qr")
        self.assertNotIn("url", result)
        self.assertIn("Formalités", decode(result["image"]))
        with patch.dict(os.environ, NOURIA_ROUTE_HOST="nouria.test"):
            path = urlsplit(self.post("route-qr")["url"]).path
        self.assertEqual(self.client.get(path).status_code, 200)
        self.lab.configure(Settings(alert="paused"))
        self.assertEqual(self.client.get(path).status_code, 410)

    def test_fids_change_revokes_the_qr_before_expiration(self):
        data = deepcopy(api.DEMO)
        with patch.object(api, "feed", return_value=("fids", data)):
            for change in ({"gate_id": "gate.B04"}, {"state": "CANCELLED"}, {"id": "later"}):
                flight = next(f for f in data["flights"] if f["code"] == "RX101")
                self.post("route", flight_code="RX101")
                self.post("route-qr")
                with patch.dict(flight, change):
                    self.post("route-qr", expected=409)
                self.post("route-qr", expected=409)
            self.post("route", flight_code="RX101")
            with patch.object(api, "feed", return_value=("unavailable", {**data, "flights": []})):
                self.post("route-qr", expected=409)

    def test_compass_matches_the_physical_kiosk(self):
        self.assertEqual([commerce.first_turn("straight", turn) for turn in (0, 90, 180, 270)],
                         ["straight", "left", "back", "right"])
        self.assertEqual(commerce.first_turn("left", 90), "back")
        self.lab.configure(Settings(orientation={"B01": 90}))
        self.post("route", flight_code="RX101")
        lines = decode(self.post("route-qr")["image"]).splitlines()
        self.assertIn("Gauche", lines[2])
        self.assertIn("Tout droit", lines[3])
