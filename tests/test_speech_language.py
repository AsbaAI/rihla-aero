"""L'indice de langue du décodeur ne doit vivre que le temps d'un aperçu."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from services import main, web_demo
from services.terminal import api, speech
from services.terminal.runtime import Lab


class SpeechLanguage(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"RIHLA_WHISPER_MODEL": "/demo.bin"}, clear=True))
        self.enterContext(patch.object(speech, "_pending", None))
        self.enterContext(patch.object(speech, "available", return_value=True))
        self.model = self.enterContext(patch.object(speech, "_model")).return_value
        self.model.transcribe.return_value = [SimpleNamespace(text="I need a taxi", probability=.87)]
        self.raw = bytes(16000) + b"\x00\x10\x00\xf0" * 12000

    def test_strong_final_only(self):
        for lang in ("fr", "en", "ar", "es"):
            self.model.auto_detect_language.return_value = ((lang, .92), {lang: .92, "de": .04})
            final = speech.recognize(self.raw, "auto")
            self.assertEqual(final.speech_language, lang)
            self.assertEqual(final, "I need a taxi")
            options = self.model.transcribe.call_args.kwargs
            self.assertEqual(options["language"], lang)
            self.assertFalse(options["translate"])
            self.assertNotIsInstance(speech.recognize(self.raw, "auto", partial=True), speech.DetectedTranscript)
        self.model.auto_detect_language.reset_mock()
        self.assertNotIsInstance(speech.recognize(self.raw, "ma"), speech.DetectedTranscript)
        self.assertEqual(self.model.transcribe.call_args.kwargs["language"], "ar")
        self.model.auto_detect_language.assert_not_called()

    def test_weak_signal_or_uncertain_words_do_not_set_language(self):
        self.model.auto_detect_language.return_value = (("es", .54), {"es": .54, "en": .26})
        self.assertNotIsInstance(speech.recognize(self.raw, "auto"), speech.DetectedTranscript)
        self.model.auto_detect_language.return_value = (("es", .95), {"es": .95})
        self.model.transcribe.return_value = [SimpleNamespace(text="un café", probability=.48)]
        self.assertIsInstance(speech.recognize(self.raw, "auto"), speech.UncertainTranscript)

    def test_internal_hint_is_not_a_session_or_client_option(self):
        lab = Lab()
        web_demo.configure(lab, interactive=True)
        for module in (main, api):
            self.enterContext(patch.object(module, "lab", lab))
        for attr in ("interactive", "web_demo"):
            self.enterContext(patch.object(main.app.state, attr, True))
        client = self.enterContext(TestClient(main.app, headers={"X-Rihla": "1"}))
        sid = client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]

        def preview(text, mode, language, score):
            self.model.transcribe.return_value = [SimpleNamespace(text=text, probability=.87)]
            self.model.auto_detect_language.return_value = ((language, score), {language: score})
            response = client.post("/v2/transcribe?lang=es&preview=1&language_mode=" + mode,
                                   content=self.raw, headers={"Content-Type": "application/octet-stream",
                                                              "X-Session-ID": sid})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("speech_language", response.text)
            self.assertEqual(lab.get(sid).lang, "fr")
            return response.json()["preview"]

        # Mêmes mots en français et anglais. Le texte seul ne décide pas.
        for mode, score, expected in (("auto", .92, "en"), ("auto", .42, None), ("fixed", .92, None)):
            result = preview("Taxi terminal international", mode, "en", score)
            self.assertEqual(result.get("detected_language"), expected)
            self.assertEqual(result["lang"], expected or "es")
            self.assertEqual(result["intent"], "transport")
        # L'indice ar ne doit pas écraser la darija, ni changer la langue sur un code seul.
        self.assertEqual(preview("عافاك فين كاينة الصيدلية", "auto", "ar", .95)["lang"], "ma")
        self.assertEqual(preview("RX101", "auto", "en", .99)["lang"], "es")
        invalid = client.post("/v2/ask", json={"session_id": sid, "lang": "es", "language_mode": "auto",
                                                "speech_language": "en", "text": "taxi"})
        self.assertEqual(invalid.status_code, 422)
