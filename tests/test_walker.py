"""Vérifier les poses de marche servies, et leur calage sur les films du catalogue."""
import json
from pathlib import Path
import subprocess
import unittest

from PIL import Image
from tools.guidage.build import entries, legs

ROOT = Path(__file__).resolve().parents[1]


class WalkingGuide(unittest.TestCase):
    def test_poses(self):
        with Image.open(ROOT / "apps/terminal/guide-walk.webp") as sheet:
            self.assertEqual(sheet.size, (192 * 10, 248 * 16))
            alpha = sheet.getchannel("A")
            for y in range(0, sheet.height, 248):
                for x in range(0, sheet.width, 192):
                    pose = alpha.crop((x, y, x + 192, y + 248))
                    self.assertEqual(pose.getextrema(), (0, 255))
                    left, top, right, bottom = pose.getbbox()
                    self.assertTrue(0 < left < right < 192 and 0 < top < bottom < 248)
                    self.assertGreater(bottom, 224)

    def test_film_sync(self):
        routes = [legs(row) for row in entries()]
        subprocess.run(["node", "tests/walker.test.mjs"], cwd=ROOT, check=True,
                       input=json.dumps(routes), text=True, timeout=20)
