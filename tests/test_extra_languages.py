"""Parcours espagnol et darija de la borne. Aucun appel réseau ni modèle."""

from string import Formatter
from typing import get_args
import unittest

from services.agents import answer
from services.agents.catalog import COPY, LANGUAGES
from services.core.app import DEMO
from services.terminal.navigation import POIS, ZONE_ONE
from services.terminal.schemas import Ask, Lang, Open, Transfer


class ExtraLanguages(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(get_args(Lang), LANGUAGES)
        for key, messages in COPY.items():
            self.assertEqual(len(messages), len(LANGUAGES), key)
            fields = [{token for _, token, _, _ in Formatter().parse(message) if token} for message in messages]
            self.assertTrue(all(message.strip() for message in messages), key)
            self.assertTrue(all(tokens == fields[0] for tokens in fields), key)
        for lang in ("es", "ma"):
            for poi in [ZONE_ONE, *POIS]:
                self.assertTrue(poi[lang].strip())
            self.assertEqual(Open(lang=lang, kiosk="B01").lang, lang)
            self.assertEqual(Ask(lang=lang, session_id="1" * 16, text="RX101").lang, lang)
            self.assertEqual(Transfer(lang=lang, session_id="1" * 16).lang, lang)

    def test_dialog(self):
        for lang, questions in {
            "es": {
                "Hola": "welcome",
                "¿Dónde está la puerta de mi vuelo?": "identified",
                "¿Mi vuelo va con retraso?": "status",
                "¿Voy tarde?": "timing",
                "¿He llegado muy temprano?": "timing",
                "Escanear mi tarjeta de embarque": "scan_ticket",
                "Un café, por favor": "coffee_flight",
                "Quiero ir de compras": "shop_flight",
                "El descuento del 10 % para toda la familia": "shop_flight",
                "Prefiero esperar aquí": "stay_flight",
                "¿Dónde está la estación de autobuses?": "transport",
                "¿Dónde se recoge el equipaje?": "baggage_claim",
                "Mi hijo perdió su maleta": "baggage",
                "¿Dónde está la sala de oración?": "prayer",
                "¿Qué partido hay hoy?": "no_match",
            },
            "ma": {
                "سلام": "welcome",
                "فين كاينة البوابة ديالي؟": "identified",
                "شحال باقي ليا؟": "status",
                "واش تعطّلت؟": "timing",
                "واش جيت بكري بزاف؟": "timing",
                "بغيت نسكاني البوردينغ": "scan_ticket",
                "عافاك بغيت نشرب شي قهيوة": "coffee_flight",
                "بغيت نتسوّق": "shop_flight",
                "بغيت ندي تخفيض للعائلة كاملة": "shop_flight",
                "بغيت نتسنى هنا": "stay_flight",
                "فين الطواليط": "toilet",
                "فين كاينة المحطة ديال الطوبيسات؟": "transport",
                "فين غادي يتلعب الماتش؟": "no_match",
                "bghit chi 9ahwa": "coffee_flight",
            },
        }.items():
            for question, expected in questions.items():
                with self.subTest(question=question):
                    result = answer(question, lang, DEMO, "RX101")
                    self.assertEqual((result["intent"], result["lang"]), (expected, lang))
                    if expected.endswith("_flight") or expected in ("identified", "status", "timing"):
                        self.assertEqual(result["flight_code"], "RX101")

    def test_access_and_safety(self):
        for lang, text, intent in [
            ("es", "No encuentro a mi hija en la cafetería", "lost_child"),
            ("ma", "ما لقيتش ولدي فالطواليط", "lost_child"),
            ("es", "Necesito una ambulancia junto a la tienda", "medical"),
            ("ma", "بغيت شي طبيب", "medical"),
            ("es", "Necesito una silla de ruedas", "accessibility"),
            ("ma", "بغيت كرسي متحرك", "accessibility"),
            ("es", "Mi pasaporte", "privacy"),
            ("ma", "الباسبور ديالي", "privacy"),
            ("es", "Vuelo a Madrid", "unknown"),
            ("ma", "رحلة إلى مدريد", "unknown"),
            ("es", "¿Dónde está la puerta A03 sin escaleras?", "gate_only"),
            ("es", "¿Cómo llego a la puerta de embarque A03 sin escalones?", "gate_only"),
            ("ma", "عافاك فين كاينة البوابة A03 بلا الدروج؟", "gate_only"),
        ]:
            with self.subTest(text=text):
                result = answer(text, lang, DEMO, "RX101", llm=True)
                self.assertEqual((result["lang"], result["intent"]), (lang, intent))
                self.assertIsNone(result["flight_code"])
                if intent == "gate_only":
                    self.assertTrue(result["accessible"])
                    self.assertEqual(result["poi"], "gate.A03")
        self.assertEqual(answer("Vuelo a Seúl", "fr", DEMO)["flight_code"], "RX101")
        self.assertNotEqual(answer("No quiero escanear mi tarjeta", "es", DEMO)["intent"], "scan_ticket")
        self.assertNotEqual(answer("ما بغيتش نسكاني البوردينغ", "ma", DEMO)["intent"], "scan_ticket")
