"""Contrôles d'intégration reproductibles sans navigateur ni GPU."""
from pathlib import Path
import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import main


class Avatar(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(main.app))

    def test_gallery(self):
        self.assertIn('id="host-photo"',self.client.get('/').text)
        for url in ['/avatar.js','/avatar.css','/avatar/','/avatar/RIHLA_20_poses.pdf','/budget/']:
            self.assertEqual(self.client.get(url).status_code,200,url)
        seen = set()
        for i in range(1,21):
            file, = (main.AVATAR / 'PNG').glob(f'{i:02d}_*.png')
            data=self.client.get('/avatar/PNG/'+file.name).content
            self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertEqual(hashlib.sha256(data).digest(),hashlib.sha256(file.read_bytes()).digest())
            seen.add(hashlib.sha256(data).digest())
        self.assertEqual(len(seen),20)

    def test_media_optional(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(main, 'AVATAR', Path(tmp)):
            self.assertEqual(self.client.get('/v1/avatar/media').json(),{'accueil':None})
            folder=Path(tmp)/'media'
            folder.mkdir()
            (folder/'accueil.mp4').touch()
            self.assertEqual(self.client.get('/v1/avatar/media').json(),{'accueil':'/avatar/media/accueil.mp4'})

    def test_no_source_files_served(self):
        for url in ['/services/main.py','/local/accueil.wav','/AGENTS.md','/references/RIHLA_Demo_0.3.mp4']:
            self.assertEqual(self.client.get(url).status_code,404)

if __name__ == '__main__':
    unittest.main()
