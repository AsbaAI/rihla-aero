"""Langue du tour et réponse associée, sans appel au réseau ni au microphone."""
import json
from pathlib import Path
import unittest

from services.agents import answer
from services.agents.catalog import phrase
from services.core.app import DEMO


AUTO = dict(DEMO, conversation=True, language_mode="auto")


class AutomaticLanguage(unittest.TestCase):
    def test_explicit_introductions_are_answered_in_the_requested_language(self):
        for text, target in (
            ("I speak English", "en"), ("Good night", "en"), ("Hablo español", "es"),
            ("Je parle français", "fr"), ("أتحدث العربية", "ar"), ("كنهضر بالدارجة", "ma"),
        ):
            with self.subTest(text=text):
                result = answer(text, "es" if target == "fr" else "fr", AUTO)
                self.assertEqual(result.get("detected_language"), target)
                self.assertEqual(result["message"], phrase("welcome", target))
                manual = answer(text, "es", dict(AUTO, language_mode="fixed"))
                self.assertEqual(manual["lang"], "es")
                self.assertNotIn("detected_language", manual)

    def test_passenger_scenarios_without_a_language_selection(self):
        # Le jeu métier contient aussi les urgences, les ordres multiples et
        # les vols inconnus. Partir systématiquement d'une autre langue.
        cases = Path(__file__).parent / "fixtures" / "parcours.json"
        for case in json.loads(cases.read_text(encoding="utf-8")):
            question, target = case["question"], case["lang"]
            with self.subTest(question=question):
                fixed = answer(question, target, dict(AUTO, language_mode="fixed"))
                for prior in ("fr", "en", "ar", "es", "ma"):
                    result = answer(question, prior, AUTO)
                    self.assertEqual((result["lang"], result.get("detected_language")), (target, target))
                    self.assertEqual((result["intent"], result["message"]), (fixed["intent"], fixed["message"]))

    def test_switches_match_the_request_before_loanwords_and_salutations(self):
        current = "fr"
        for question, target, topic in (
            ("Bonjour, could you show me the cafeteria?", "en", "coffee"),
            ("Hello, ¿dónde queda el check-in?", "es", "checkin"),
            ("Salam, où se trouvent les toilettes ?", "fr", "toilet"),
            ("عافاك فين les toilettes ؟", "ma", "toilet"),
            ("كيف الحال؟", "ar", "how_are_you"),
            ("كيف داير؟", "ma", "how_are_you"),
            ("أَيْنَ دَوْرَةُ المِيَاهِ؟", "ar", "toilet"),
            ("Fin n9der nsalli ?", "ma", "prayer"),
            ("Where is the prayer room?", "en", "prayer"),
            ("Bonjour, ¿dónde está la farmacia?", "es", "pharmacy"),
            ("La gare", "fr", "rail"),
            ("Washroom", "en", "toilet"),
            ("Aseos", "es", "toilet"),
            ("Enregistrement", "fr", "checkin"),
            ("الطواليت", "ma", "toilet"),
        ):
            with self.subTest(question=question):
                result = answer(question, current, dict(AUTO, speech_language=current))
                self.assertEqual(result["intent"], topic)
                self.assertEqual(result.get("detected_language"), target)
                self.assertEqual(result["message"], phrase(topic, target))
                current = result["lang"]

    def test_only_use_audio_for_meaningful_ambiguous_requests(self):
        data = dict(AUTO, speech_language="en")
        for text in ("un café", "Taxi", "RX101", "R X cent un", "A03", "A 0 3", "Paris", "الدار البيضاء",
                     "OK", "Sí", "Yes", "No", "واخا", "نعم", "نعم نعم نعم", "نعم لا نعم"):
            with self.subTest(text=text):
                result = answer(text, "es", data)
                self.assertEqual(result["lang"], "es")
                self.assertNotIn("detected_language", result)
        ambiguous = "Taxi terminal international"
        hinted = answer(ambiguous, "es", data)
        self.assertEqual(hinted.get("detected_language"), "en")
        self.assertEqual(hinted["message"], phrase("transport", "en"))
        for options in (dict(data, language_mode="fixed"), AUTO, dict(AUTO, speech_language="zz")):
            stable = answer(ambiguous, "es", options)
            self.assertNotIn("detected_language", stable)
            self.assertEqual(stable["message"], phrase("transport", "es"))
        darija = answer(ambiguous, "ma", dict(AUTO, speech_language="ar"))
        self.assertEqual(darija["lang"], "ma")

    def test_localize_clarification_without_adopting_unrecognized_speech(self):
        for question, target, topic in (
            ("I don't want coffee", "en", "rephrase"),
            ("No quiero la farmacia", "es", "rephrase"),
            ("ما بغيتش القهوة", "ma", "rephrase"),
            ("لا أريد القهوة", "ar", "rephrase"),
            ("What is the weather in Paris?", "en", "blocked"),
            ("¿Qué tiempo hace hoy?", "es", "blocked"),
            ("bruit sans contenu", "fr", "blocked"),
        ):
            with self.subTest(question=question):
                result = answer(question, "fr", dict(AUTO, speech_language="es"))
                self.assertEqual(result["lang"], target)
                self.assertEqual(result["message"], phrase(topic, target))
                self.assertNotIn("detected_language", result)
