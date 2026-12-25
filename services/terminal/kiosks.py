"""Origines physiques des bornes et restriction d’un poste dédié."""

import os
from typing import Literal

from fastapi import HTTPException

Kiosk = Literal["B01", "B02", "B03"]
ORIGINS: dict[Kiosk, str] = {"B01": "node.b01", "B02": "node.checkin", "B03": "node.hallB"}


def check_kiosk(kiosk: Kiosk = "B01"):
    fixed = os.getenv("NOURIA_KIOSK_ID")
    if fixed and kiosk != fixed:
        raise HTTPException(403, "WRONG_KIOSK")
