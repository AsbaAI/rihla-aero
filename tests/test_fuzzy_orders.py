"""Transcriptions approximatives rapprochées d'un lieu connu (≥ 60 % de ressemblance)."""
import unittest

from services.agents import fuzzy
from services.agents.router import answer
from services.terminal.api import DEMO

CONTEXT = {**DEMO, "flights": [], "kiosk": "kiosk.b01", "agents": {}, "conversation": True}


def route(text):
    result = answer(text, "fr", CONTEXT)
    return result["intent"], result.get("approximate")


class FuzzyOrders(unittest.TestCase):
    def test_close_words_are_understood(self):
        cases = {
            "toilé": "toilet", "où sont les toilé": "toilet", "twalette": "toilet",
            "toillettes svp": "toilet", "the bathrum": "toilet", "les vécés": "toilet", "donde esta el banio": "toilet",
            "farmassi": "pharmacy", "where is the farmacy": "pharmacy", "la pharmasi": "pharmacy",
            "un caffé": "coffee", "restorant": "coffee", "la cafeteriya": "coffee",
            "la garre": "rail", "je veux un taksi": "transport", "le parkin": "transport",
            "la navete": "transport", "la priaire": "prayer", "mosquet": "prayer",
            "les bagaj": "baggage", "l'enregistremen": "checkin",
            "الصيدليه": "pharmacy", "مرحاد": "toilet", "توالت": "toilet", "القطر": "rail",
        }
        for text, intent in cases.items():
            with self.subTest(text=text):
                got, approximate = route(text)
                self.assertEqual(got, intent)
                self.assertIsNotNone(approximate)
                self.assertGreaterEqual(approximate["score"], fuzzy.THRESHOLD)

    def test_unrelated_words_are_not_guessed(self):
        for text in ("le soleil", "ma femme", "un livre", "voiture rouge", "mon chat",
                     "la boulangerie", "le métro", "banane", "la plage", "un docteur",
                     "la première", "encore une autre", "la suivante", "la musique"):
            with self.subTest(text=text):
                self.assertIsNone(route(text)[1])

    def test_background_conversation_is_not_a_request(self):
        for text in ("On se retrouve ce soir à la maison",
                     "Bonsoir à tous et bienvenue dans cette édition du journal",
                     "Le gouvernement a présenté ce matin son nouveau budget",
                     "Les marchés ont terminé la journée en légère hausse",
                     "Good evening here are the main headlines tonight"):
            with self.subTest(text=text):
                self.assertIsNone(route(text)[1])
        self.assertEqual(route("bonjour madame je voudrais aller aux toilé s'il vous plaît")[0], "toilet")

    def test_exact_requests_skip_the_approximation(self):
        for text in ("les toilettes", "la pharmacie", "la gare", "el baño", "wc"):
            with self.subTest(text=text):
                self.assertIsNone(route(text)[1])

    def test_alerts_are_never_guessed(self):
        # « Polisse » ou « urjence » ne déclenchent pas d'alerte au personnel.
        for text in ("la polisse", "urjence", "ambulanse", "un agan"):
            with self.subTest(text=text):
                result = answer(text, "fr", CONTEXT)
                if result.get("approximate"):
                    self.assertNotEqual(result["agent"], "assistance")

    def test_ambiguous_word_is_not_guessed(self):
        # Deux services aussi proches l'un que l'autre : ne pas choisir au hasard.
        vocabulary = [("parking", "a"), ("parkings", "b")]
        self.assertIsNone(fuzzy.closest("parkin", vocabulary))


if __name__ == "__main__":
    unittest.main()
