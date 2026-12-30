import gzip
import unittest

from fastapi.testclient import TestClient

from services.core.app import ROOT
from services.main import app


class AssetsTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="http://localhost")

    def raw(self, path, **headers):
        with self.client.stream("GET", path, headers=headers) as response:
            return response, b"".join(response.iter_raw())

    def test_code_is_compressed_and_revalidated(self):
        source = (ROOT / "apps/terminal/terminal.js").read_bytes()
        response, body = self.raw("/terminal.js", **{"accept-encoding": "gzip"})
        self.assertEqual(response.headers["content-encoding"], "gzip")
        self.assertEqual(response.headers["cache-control"], "private, no-cache")
        self.assertIn("javascript", response.headers["content-type"])
        self.assertLess(len(body), len(source) / 2)
        self.assertEqual(gzip.decompress(body), source)
        again, empty = self.raw("/terminal.js", **{
            "accept-encoding": "gzip", "if-none-match": response.headers["etag"]})
        self.assertEqual((again.status_code, empty), (304, b""))
        plain, body = self.raw("/terminal.js", **{"accept-encoding": "identity"})
        self.assertNotIn("content-encoding", plain.headers)
        self.assertEqual(body, source)

    def test_media_stay_one_day_and_answers_never(self):
        for path in ("/portrait/01.webp", "/fonts/manrope.woff2"):
            response, _ = self.raw(path, **{"accept-encoding": "gzip"})
            self.assertNotIn("content-encoding", response.headers)
            self.assertEqual(response.headers["cache-control"], "private, max-age=86400")
        for path in ("/", "/v2/status", "/v2/nothing.js", "/absent.js"):
            self.assertEqual(self.client.get(path).headers["cache-control"], "no-store", path)


if __name__ == "__main__":
    unittest.main()
