"""Choix du voyageur avant l'embarquement, sans engager le calcul du trajet."""

import unittest
from copy import deepcopy

from services.agents import answer
from services.core.app import DEMO


class LeisureDialogue(unittest.TestCase):
    def check_choice(self, text, lang, choice, selected="RX101", expected="RX101"):
        response = answer(text, "fr", DEMO, selected)
        self.assertEqual(response["lang"], lang, text)
        self.assertEqual(response["intent"], choice + "_flight", text)
        self.assertEqual(response["agent"], "flight")
        self.assertEqual(response["flight_code"], expected)
        self.assertIsNone(response["poi"])
        self.assertEqual([k for k in ("coffee", "shop", "stay") if response.get(k)], [choice])
        self.assertNotRegex(response["message"], r"[%٪]|\b\d+\s*(?:min|minutes?|دقائق)")

    def test_visit_shop_or_family_offer(self):
        for text, lang in (
            ("La boutique", "fr"),
            ("Visiter la boutique Atlas", "fr"),
            ("Profiter des 10 % en famille", "fr"),
            ("Je peux profiter des dix pour cent de réduction avec toute ma famille ?", "fr"),
            ("Le shop", "fr"),
            ("Visit the Atlas shop", "en"),
            ("I'd like the 10% family discount", "en"),
            ("I want to use the 10% discount with my family", "en"),
            ("أريد زيارة متجر أطلس", "ar"),
            ("أريد الاستفادة من خصم ١٠٪ مع العائلة", "ar"),
            ("هل يمكنني الحصول على خصم 10% لعائلتي؟", "ar"),
        ):
            with self.subTest(text=text):
                self.check_choice(text, lang, "shop")

    def test_wait_or_decline(self):
        for text, lang in (
            ("Je préfère rester ici", "fr"),
            ("Attendre ici", "fr"),
            ("Non merci", "fr"),
            ("I'll wait here", "en"),
            ("I prefer to stay here", "en"),
            ("No thank you", "en"),
            ("No thanks", "en"),
            ("أفضل البقاء هنا", "ar"),
            ("أريد الانتظار هنا", "ar"),
            ("أود الانتظار هنا", "ar"),
            ("لا، شكرا", "ar"),
        ):
            with self.subTest(text=text):
                self.check_choice(text, lang, "stay")
        for text in ("Merci", "Thank you", "شكرا"):
            self.assertEqual(answer(text, "fr", DEMO, "RX101")["intent"], "thanks")
        self.assertEqual(answer("Non merci", "fr", DEMO)["intent"], "thanks")

    def test_accept_coffee(self):
        for text, lang in (
            ("Un petit café", "fr"),
            ("Oui pour le café 🎉", "fr"),
            ("Un café, merci beaucoup", "fr"),
            ("Yes, a small coffee please", "en"),
            ("نعم للقهوة", "ar"),
            ("قهوة صغيرة", "ar"),
        ):
            with self.subTest(text=text):
                self.check_choice(text, lang, "coffee")
        self.assertEqual(answer("Un petit café", "fr", DEMO)["poi"], "poi.cafe")

    def test_explicit_flight_wins_over_context(self):
        for text, choice in (
            ("La boutique pour RX 103", "shop"),
            ("Je veux attendre ici avant le vol RX103", "stay"),
            ("Un petit café pour RX103", "coffee"),
        ):
            for selected in (None, "RX102"):
                with self.subTest(text=text, selected=selected):
                    self.check_choice(text, "fr", choice, selected, "RX103")

    def test_ambiguous_missing_or_unavailable_flight(self):
        for text, selected, expected in (
            ("Boutique Atlas", None, "flight"),
            ("Visiter la boutique avant RX999", "RX101", "unknown"),
            ("La boutique avant mon vol vers Madrid", "RX101", "unknown"),
            ("Un café avant le vol 10", "RX101", "flight"),
            ("Un café avant RX101 ou RX102", "RX101", "ambiguous"),
            ("Attendre ici pour RX101 vers Paris", "RX101", "ambiguous"),
            ("Café ou boutique ?", "RX101", "leisure_choice"),
            ("No coffee", "RX101", "leisure_choice"),
            ("لا أريد القهوة", "RX101", "leisure_choice"),
        ):
            with self.subTest(text=text):
                result = answer(text, "fr", DEMO, selected)
                self.assertEqual(result["intent"], expected)
                self.assertIsNone(result["flight_code"])
                self.assertIsNone(result["poi"])
        data = deepcopy(DEMO)
        data["flights"][0]["state"] = "CANCELLED"
        for text in ("Le shop", "Non merci", "Un café"):
            self.assertEqual(answer(text, "fr", data, "RX101")["intent"], "cancelled")

    def test_passenger_timing_is_distinct_from_flight_status(self):
        for question, lang in (("Est-ce que je suis très en avance ?", "fr"),
                               ("Suis-je en retard ?", "fr"),
                               ("Am I running late?", "en"),
                               ("هل أنا متأخر؟", "ar")):
            with self.subTest(question=question):
                result = answer(question, "fr", DEMO, "RX101")
                self.assertEqual((result["intent"], result["flight_code"], result["lang"]),
                                 ("timing", "RX101", lang))
        self.assertEqual(answer("Mon vol est-il en retard ?", "fr", DEMO, "RX101")["intent"], "status")
        self.assertEqual(answer("Suis-je en retard ?", "fr", DEMO)["intent"], "flight")
        self.assertEqual(answer("Am I late for RX999?", "en", DEMO, "RX101")["intent"], "unknown")

    def test_assistance_takes_precedence(self):
        for text, expected in (
            ("J’ai perdu mon enfant près de la boutique", "lost_child"),
            ("Wait here, I need a doctor", "medical"),
            ("أحتاج إلى مساعدة في متجر أطلس", "staff"),
        ):
            result = answer(text, "fr", DEMO, "RX101")
            self.assertEqual(result["assist"], expected)
            self.assertIsNone(result["flight_code"])
