"""Les places d'une borne restent disponibles si une autre atteint son plafond."""
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from services.terminal.runtime import Lab


class KioskCapacity(unittest.TestCase):
    @patch.dict(os.environ, NOURIA_HANDOFF_DB="")
    def test_session_limit_and_expiry_by_kiosk(self):
        site = Lab()
        for kiosk in ("B01", "B02", "B03"):
            for _ in range(32):
                site.new(kiosk, "fr")
            with self.assertRaises(HTTPException) as refused:
                site.new(kiosk, "fr")
            self.assertEqual((refused.exception.status_code, refused.exception.detail), (429, "CAPACITY"))
        self.assertEqual(len(site.sessions), 96)
        # Une expiration ne libère de place que sur la borne concernée.
        next(iter(site.sessions.values())).last -= 121
        self.assertTrue(site.new("B01", "fr"))
        with self.assertRaises(HTTPException):
            site.new("B02", "fr")
        self.assertEqual(len(site.sessions), 96)
