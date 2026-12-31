"""Transcriptions réalistes, telles que les rendent Whisper ou la voix temps réel.

Ponctuation, hésitations, chiffres dictés, artefacts de sous-titres, darija en
lettres latines. Chaque phrase doit produire le bon ordre (lieu, porte ou vol).
"""

import unittest

from services.agents.router import answer
from services.core.app import DEMO

CASES = [
    # Chaque texte est associé à une langue et à une intention, un lieu ou un vol.
    ("Euh… où sont les toilettes ?", "fr", "poi.wc"),
    ("Où sont les toilettes, s'il vous plaît ?", "fr", "poi.wc"),
    ("Bonjour. Où sont les toilettes ?", "fr", "poi.wc"),
    ("C'est où les toilettes ?", "fr", "poi.wc"),
    ("Toilettes.", "fr", "poi.wc"),
    ("Les WC.", "fr", "poi.wc"),
    ("Où est-ce que je peux prier ?", "fr", "poi.prayer"),
    ("Je cherche la salle de prière.", "fr", "poi.prayer"),
    ("Un café, s'il vous plaît.", "fr", "poi.cafe"),
    ("C'est où le café ?", "fr", "poi.cafe"),
    ("Je voudrais aller à la gare.", "fr", "poi.train"),
    ("Le train pour Casa, c'est où ?", "fr", "poi.train"),
    ("Je cherche la porte A03.", "fr", "gate.A03"),
    ("Je cherche la porte A zéro trois.", "fr", "gate.A03"),
    ("Porte A3.", "fr", "gate.A03"),
    ("La porte B 4.", "fr", "gate.B04"),
    ("Mon vol, c'est RX101.", "fr", "RX101"),
    ("Mon vol c'est RX 101", "fr", "RX101"),
    ("R X cent un.", "fr", "RX101"),
    ("RX cent un", "fr", "RX101"),
    ("Rx101", "fr", "RX101"),
    ("Vol Erix 101", "fr", "RX101"),
    ("Vol Ericsson cent un", "fr", "RX101"),
    ("Vuelo RX ciento uno", "es", "RX101"),
    ("Flight RX one hundred and one", "en", "RX101"),
    ("Busco la puerta A tres", "es", "gate.A03"),
    ("Busco la puerta A03", "es", "gate.A03"),
    ("I'm looking for gate A3", "en", "gate.A03"),
    ("I am looking for gate A03.", "en", "gate.A03"),
    ("أبحث عن البوابة A03", "ar", "gate.A03"),
    ("بغيت نمشي لبوابة A3", "ma", "gate.A03"),
    ("Mon vol pour Séoul.", "fr", "RX101"),
    ("Je prends l'avion pour Dakar.", "fr", "RX103"),
    ("Mon vol pour Paris, il est à quelle heure ?", "fr", "RX102"),
    ("Comment aller à la zone 1 ?", "fr", "node.checkin"),
    ("Où sont les toilettes ? Sous-titres réalisés par la communauté d'Amara.org", "fr", "poi.wc"),
    ("Toilettes, toilettes.", "fr", "poi.wc"),
    ("Where's the bathroom?", "en", "poi.wc"),
    ("Where is the restroom, please?", "en", "poi.wc"),
    ("I need a coffee.", "en", "poi.cafe"),
    ("Where can I pray?", "en", "poi.prayer"),
    ("Gate A3, please.", "en", "gate.A03"),
    ("My flight is RX one zero one.", "en", "RX101"),
    ("My flight to Seoul.", "en", "RX101"),
    ("Where's the train station?", "en", "poi.train"),
    ("¿Dónde están los baños?", "es", "poi.wc"),
    ("Quiero un café.", "es", "poi.cafe"),
    ("fin kayn twalit?", "ma", "poi.wc"),
    ("فين كاين الطواليط؟", "ma", "poi.wc"),
    ("بغيت نمشي للمصلى", "ma", "poi.prayer"),
    ("أين المرحاض؟", "ar", "poi.wc"),
    ("أين بوابة A03؟", "ar", "gate.A03"),
    ("Salam, fin kayna la porte A03 ?", "ma", "gate.A03"),
    ("رحلتي إلى باريس", "ar", "RX102"),
    ("Bonjour.", "fr", "welcome"),
    ("Merci beaucoup.", "fr", "thanks"),
    ("Mon mari a très mal à la poitrine.", "fr", "medical"),
    ("Au secours !", "fr", "medical|staff"),
    ("J'ai perdu mon fils.", "fr", "lost_child"),
]


class VoiceOrders(unittest.TestCase):
    def test_spoken_flights_and_prepositions(self):
        data = {**DEMO, "language_mode": "auto", "flights": [
            {**flight, "id": flight["id"].replace("RX", "AT"), "code": flight["code"].replace("RX", "AT")}
            for flight in DEMO["flights"]
        ]}
        for text in ("Mon vol AT cent trois", "Mon vol AT un zéro trois", "AT103", "A T un zéro trois",
                     "My flight is AT one oh three", "Mi vuelo es AT uno cero tres",
                     "Où est la porte de AT un zéro trois ?", "Where is the gate for AT one zero three?"):
            self.assertEqual(answer(text, "fr", data)["flight_code"], "AT103", text)
        for text in ("I arrive at one zero three", "is one two", "go to one two", "AT nine nine nine"):
            self.assertIsNone(answer(text, "en", data, "AT101")["flight_code"], text)
        self.assertEqual(answer("Mi vuelo es RX uno cero uno", "es", DEMO)["flight_code"], "RX101")

    def test_transcripts_become_the_right_order(self):
        wrong = []
        for text, lang, expected in CASES:
            result = answer(text, lang, {**DEMO, "kiosk": "kiosk.b01", "language_mode": "auto"})
            got = result.get("flight_code") or result.get("poi") or result["intent"]
            if got not in expected.split("|") and result["intent"] not in expected.split("|"):
                wrong.append(f"{text!r} -> {result['agent']}/{result['intent']} ({got})")
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
