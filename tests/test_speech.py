"""Tests de la boucle audio, sans périphérique ni téléchargement des modèles."""
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from services.terminal import speech


class SpeechTests(unittest.TestCase):
    def test_silent(self):
        with patch.object(speech, "_model") as model:
            for value in (0, 230, -230):
                self.assertEqual(speech.recognize(np.full(16000, value, "<i2").tobytes(), "fr"), "")
            model.assert_not_called()

    @patch.dict(os.environ, RIHLA_WHISPER_MODEL="/demo.bin")
    @patch.object(speech, "available", return_value=True)
    @patch.object(speech, "_model")
    def test_window_is_adjusted_for_each_turn(self, model, _):
        run = model.return_value.transcribe
        run.return_value = [
            SimpleNamespace(text=" Non ", probability=0.90),
            SimpleNamespace(text="texte incertain", probability=0.19),
        ]
        for seconds in (0.4, 4, 14):
            raw = np.array([0, 4000], "<i2").tobytes() * int(8000 * seconds)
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

    @unittest.skipUnless(shutil.which("node"), "Node.js nécessaire pour la capture simulée")
    def test_microphone(self):
        subprocess.run(["node", str(Path(__file__).with_name("microphone.test.mjs"))],
                       check=True, timeout=20)
