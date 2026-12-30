"""Tests de la boucle audio, sans périphérique ni téléchargement des modèles."""
import os
from pathlib import Path
import shutil
import subprocess
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from services.terminal import speech


def capture(seconds):
    # Tampon de test avec une amorce silencieuse comme sur la borne.
    data = np.array([0, 4000], "<i2").tobytes() * int(8000 * seconds)
    gap = len(data) // 8 * 2
    return bytes(gap) + data[gap:]


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(speech, "_pending", None))

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_final_preempts_preview(self, model, _):
        entered, cancelled = Event(), Event()
        results = []

        def decode(samples, *, abort_callback, **options):
            if abort_callback:
                entered.set()
                for _ in range(100):
                    if abort_callback():
                        cancelled.set()
                        break
                    cancelled.wait(.005)
            return [SimpleNamespace(text="Les toilettes", probability=.91)]

        model.return_value.transcribe.side_effect = decode
        raw = capture(2)
        preview = Thread(target=lambda: results.append(speech.recognize(raw, "fr", partial=True)))
        preview.start()
        self.addCleanup(preview.join)
        self.assertTrue(entered.wait(2))
        self.assertEqual(speech.recognize(raw, "fr"), "Les toilettes")
        preview.join(2)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(results, [""])

    @patch.object(speech, "_decode", return_value="Oui")
    def test_short_auto_preview_cannot_delay_final(self, decoder):
        raw = capture(.8)
        self.assertEqual(speech.recognize(raw, "auto", partial=True), "")
        decoder.assert_not_called()
        self.assertEqual(speech.recognize(raw, "auto"), "Oui")
        self.assertEqual(speech.recognize(raw, "fr", partial=True), "Oui")
        self.assertEqual(speech.recognize(capture(1.2), "auto", partial=True), "Oui")
        self.assertEqual(decoder.call_count, 3)

    def test_silent(self):
        with patch.object(speech, "_model") as model:
            for value in (0, 230, -230):
                self.assertEqual(speech.recognize(np.full(16000, value, "<i2").tobytes(), "fr"), "")
            flat = np.array([0, 4000], "<i2").tobytes() * 12000
            self.assertEqual(speech.recognize(flat, "fr"), "")
            model.assert_not_called()

    def test_isolated_noise_is_not_speech(self):
        samples = np.full((64, 320), .008, dtype=np.float32)
        self.assertTrue(speech._steady_background(samples.ravel()))
        samples[18] *= 4
        self.assertTrue(speech._steady_background(samples.ravel()))
        samples[18:38:2] *= 2.8
        self.assertFalse(speech._steady_background(samples.ravel()))

    def test_short_repetitions_preserve_corrections(self):
        for text in ("Non. Pas les toilettes.", "Les toilettes ? Les toilettes accessibles.",
                     "Oui. Non, pardon.", "Non, non", "Porte B04. Porte B01."):
            self.assertEqual(speech._short_text(text), text)
        self.assertEqual(speech._short_text("Oui, c’est ça ? Oui, c’est ça"), "Oui, c’est ça ?")
        self.assertEqual(speech._short_text("Les toilettes. Les toilettes."), "Les toilettes.")

    def test_noise_annotations_and_decoder_loops(self):
        for text in ["(musique) (musique)", "[bruit de foule]", "(étalier) (étalier) (étal",
                     "bla " * 20, "abc" * 40, "Je vous remercie, je vous remercie, je vous remercie, je vous remercie"]:
            self.assertEqual(speech._clean(text), "")
        self.assertEqual(speech._clean("Non, pas les toilettes"), "Non, pas les toilettes")
        emergency = "Je ne respire plus, je ne respire plus, je ne respire plus"
        self.assertEqual(speech._clean(emergency), emergency)

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_no_vocabulary_carryover(self, model, _):
        run = model.return_value.transcribe
        run.return_value = []
        for lang in ("fr", "es", "ma"):
            speech.recognize(capture(1.5), lang)
            prompt = run.call_args.kwargs["initial_prompt"]
            if lang == "fr":
                self.assertIn("toilettes", prompt.lower())
                self.assertNotIn("oui", prompt.lower())
            else:
                self.assertEqual(prompt, "")
        run.return_value = [SimpleNamespace(text="Le terminal, l'aéroport, la porte, les escaliers,", probability=.68)]
        self.assertEqual(speech.recognize(capture(1.5), "fr"), "")

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_auto_language_uses_supported_candidates_only(self, model, _):
        engine = model.return_value
        engine.auto_detect_language.return_value = (("lv", .35), {"lv": .35, "ar": .32, "en": .09})
        engine.transcribe.return_value = [SimpleNamespace(text="فين كاينة الصيدلية", probability=.7)]
        text = speech.recognize(capture(2), "auto")
        self.assertEqual(text, "فين كاينة الصيدلية")
        self.assertIsInstance(text, speech.UncertainTranscript)
        self.assertEqual(engine.transcribe.call_args.kwargs["language"], "ar")
        speech.recognize(capture(2), "es")
        engine.auto_detect_language.assert_called_once()
        self.assertEqual(engine.transcribe.call_args.kwargs["language"], "es")

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_uncertain_words_cannot_validate_a_route(self, model, _):
        raw = capture(2)
        parts = [SimpleNamespace(text="la pharmacie", probability=.48)]
        model.return_value.transcribe.return_value = parts
        self.assertIsInstance(speech.recognize(raw, "fr"), speech.UncertainTranscript)
        self.assertEqual(speech.recognize(raw, "fr", partial=True), "")
        parts.insert(0, SimpleNamespace(text="pas", probability=.18))
        self.assertEqual(speech.recognize(raw, "fr"), "")

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_window_is_adjusted_for_each_turn(self, model, _):
        run = model.return_value.transcribe
        run.return_value = [
            SimpleNamespace(text=" Non ", probability=0.90),
            SimpleNamespace(text="texte incertain", probability=0.19),
        ]
        for seconds in (0.4, 4, 10):
            raw = capture(seconds)
            self.assertEqual(speech.recognize(raw, "ma"), "Non")
            samples = run.call_args.args[0]
            options = run.call_args.kwargs
            self.assertEqual(options["language"], "ar")
            self.assertEqual(options["temperature_inc"], 0)
            self.assertGreater(options["audio_ctx"] * 320, len(samples))
            if seconds == 0.4:
                self.assertGreater(len(samples), len(raw) // 2)
                self.assertFalse(np.any(samples[len(raw) // 2:]))
                self.assertTrue(options["no_timestamps"])
                self.assertGreater(options["max_tokens"], 0)
            else:
                self.assertFalse(options["no_timestamps"])
                self.assertEqual(options["max_tokens"], 0)
                self.assertEqual(len(samples), len(raw) // 2)
                if seconds == 4:
                    self.assertLess(options["audio_ctx"], 512)

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_prewarm_in_parallel(self, model, _):
        entered, finish = Event(), Event()

        def load(path):
            entered.set()
            if not finish.wait(3):
                raise AssertionError("Le démarrage de la session attend le modèle")
            return model.return_value

        model.side_effect = load
        model.return_value.transcribe.return_value = [SimpleNamespace(text="Bonjour", probability=.9)]
        speech.prewarm()
        self.assertTrue(entered.wait(2))
        speech.prewarm()
        self.assertFalse(speech._pending[1].done())
        model.return_value.transcribe.assert_not_called()
        finish.set()
        raw = capture(1)
        self.assertEqual(speech.recognize(raw, "fr"), "Bonjour")
        speech.prewarm()
        model.assert_called_once_with("/demo.bin")
        model.return_value.transcribe.assert_called_once()

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "_model")
    def test_prewarm_absent_or_unavailable(self, model):
        with patch.object(speech, "available", return_value=False):
            speech.prewarm()
            self.assertIsNone(speech._pending)
        with patch.object(speech, "available", return_value=True):
            model.side_effect = [OSError(), model.return_value]
            speech.prewarm()
            with self.assertRaises(OSError):
                speech._pending[1].result(timeout=2)
            speech.prewarm()
            self.assertIs(speech._pending[1].result(timeout=2), model.return_value)
            self.assertEqual(model.call_count, 2)

    @unittest.skipUnless(shutil.which("node"), "Node.js nécessaire pour la capture simulée")
    def test_microphone(self):
        subprocess.run(["node", str(Path(__file__).with_name("microphone.test.mjs"))],
                       check=True, timeout=20)

    @unittest.skipUnless(shutil.which("node"), "Node.js nécessaire pour la synchronisation simulée")
    def test_speaker_sync(self):
        subprocess.run(["node", str(Path(__file__).with_name("echo.test.mjs"))],
                       check=True, capture_output=True, text=True)
        subprocess.run(["node", str(Path(__file__).with_name("waiting.test.mjs"))],
                       check=True, capture_output=True, text=True)
        subprocess.run(["node", str(Path(__file__).with_name("speaker-sync.test.mjs"))],
                       check=True, timeout=20)
        subprocess.run(["node", str(Path(__file__).with_name("background-voice.test.mjs"))],
                       check=True, timeout=20)

    @unittest.skipUnless(shutil.which("node"), "Node.js nécessaire pour les animations simulées")
    def test_avatar_voice(self):
        subprocess.run(["node", str(Path(__file__).with_name("avatar-voice.test.mjs"))],
                       check=True, timeout=20)
        subprocess.run(["node", str(Path(__file__).with_name("portrait-live.test.mjs"))],
                       check=True, timeout=20)
