"""Tests sans inférence, réseau, production de son ni poids de modèles."""
import argparse
import subprocess
import tempfile
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import render_portrait as rp


class RenderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ditto = self.root / "Ditto local"
        self.wav = self.root / "nom avec espaces.wav"
        for file in (self.wav, self.ditto / "inference.py",
                     self.ditto / "checkpoints/ditto_pytorch/models/test",
                     self.ditto / "checkpoints/ditto_cfg/v0.4_hubert_cfg_pytorch.pkl",
                     self.root / "avatar/PNG/01_RIHLA_face.png"):
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"placeholder")
        self.target = self.root / "avatar/media/accueil.mp4"
        self.args = argparse.Namespace(ditto=self.ditto, wav=self.wav, clip="accueil",
                                       data_root=None, cfg=None, replace=False, dry_run=False)
        for mocker in (patch.object(rp, "ROOT", self.root), patch.object(rp.shutil, "which", return_value="fake")):
            mocker.start()
            self.addCleanup(mocker.stop)

    def test_invalid_wav(self):
        with self.assertRaisesRegex(ValueError, "WAV"):
            rp.render(self.args)

    def test_invalid_name(self):
        self.args.clip = "../invalid"
        with self.assertRaisesRegex(ValueError, "Nom de clip"):
            rp.render(self.args)

    @patch.object(rp, "wav_duration", return_value=3)
    @patch.object(subprocess, "run")
    def test_dry_run(self, run, _):
        self.args.dry_run = True
        rp.render(self.args)
        run.assert_not_called()
        self.assertFalse(self.target.exists())

    def fake_job(self, cmd, **kwargs):
        if cmd[0] == "ffprobe":
            return subprocess.CompletedProcess(cmd, 0, stdout=self.probe)
        self.assertEqual(kwargs["cwd"], self.ditto)
        self.assertEqual(cmd[1], "inference.py")
        self.assertNotIn(str(self.wav), cmd)
        wav = cmd[cmd.index("--audio_path") + 1]
        self.assertTrue((self.ditto / wav).is_file())
        (self.ditto / cmd[cmd.index("--output_path") + 1]).write_bytes(b"simulated")

    @patch.object(rp, "wav_duration", return_value=3)
    def test_publish_and_no_overwrite(self, _):
        self.probe = '{"streams":[{"codec_type":"audio","duration":"3.0"},{"codec_type":"video","duration":"3.0"}]}'
        with patch.object(subprocess, "run", side_effect=self.fake_job):
            rp.render(self.args)
            self.assertEqual(self.target.read_bytes(), b"simulated")
            with self.assertRaisesRegex(ValueError, "existe"):
                rp.render(self.args)
        self.assertEqual(list(self.ditto.glob("rihla_*")), [])

    @patch.object(rp, "wav_duration", return_value=3)
    def test_reject_missing_audio(self, _):
        self.probe = '{"streams":[{"codec_type":"video","duration":"3.0"}]}'
        self.args.replace = True
        self.target.parent.mkdir()
        self.target.write_bytes(b"old")
        with patch.object(subprocess, "run", side_effect=self.fake_job):
            with self.assertRaisesRegex(ValueError, "Piste audio"):
                rp.render(self.args)
        self.assertEqual(self.target.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
