"""Une borne saturée ou un code mal saisi ne doivent pas bloquer les autres bornes."""

import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from services.terminal import realtime

from services.terminal.runtime import lab
from services.terminal.schemas import Resume


class Capacity(unittest.TestCase):
    def setUp(self):
        lab.sessions.clear()
        lab.errors.clear()
        lab.all_errors.clear()
        self.addCleanup(lab.sessions.clear)
        self.addCleanup(lab.errors.clear)
        self.addCleanup(lab.all_errors.clear)

    def test_typos_at_one_kiosk_do_not_lock_another(self):
        for _ in range(8):
            with self.assertRaises(HTTPException) as caught:
                lab.resume(Resume(kiosk="B02", code="000000"))
            self.assertEqual(caught.exception.status_code, 404)
        with self.assertRaises(HTTPException) as caught:
            lab.resume(Resume(kiosk="B02", code="000000"))
        self.assertEqual(caught.exception.status_code, 429)
        with self.assertRaises(HTTPException) as caught:
            lab.resume(Resume(kiosk="B03", code="000000"))
        self.assertEqual(caught.exception.status_code, 404)

    def test_global_guess_budget_still_applies(self):
        for kiosk in ("B02", "B03") * 8:
            with self.assertRaises(HTTPException) as caught:
                lab.resume(Resume(kiosk=kiosk, code="000000"))
            self.assertEqual(caught.exception.status_code, 404)
        # B01 n'a commis aucune erreur, mais le budget global est épuisé.
        with self.assertRaises(HTTPException) as caught:
            lab.resume(Resume(kiosk="B01", code="000000"))
        self.assertEqual(caught.exception.status_code, 429)

    def test_one_kiosk_cannot_take_every_session(self):
        # Même plafond qu'avant pour une borne seule, sans bloquer les voisines.
        for _ in range(32):
            lab.new("B01", "fr")
        with self.assertRaises(HTTPException) as caught:
            lab.new("B01", "fr")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertTrue(lab.new("B02", "fr"))

    def test_realtime_daily_budget(self):
        realtime._budget.update(day=None, used=0)
        self.addCleanup(realtime._budget.update, day=None, used=0)
        with patch.dict(os.environ, RIHLA_REALTIME_DAILY="2"):
            self.assertTrue(realtime.within_daily_budget())
            self.assertTrue(realtime.within_daily_budget())
            self.assertFalse(realtime.within_daily_budget())
        with patch.dict(os.environ, RIHLA_REALTIME_DAILY="abc"):
            self.assertFalse(realtime.within_daily_budget())


if __name__ == "__main__":
    unittest.main()
