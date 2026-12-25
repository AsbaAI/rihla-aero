"""Essai synthétique reproductible. Aucun visage réel ni accès réseau."""

from collections import Counter
import os
from pathlib import Path
import sys
from unittest.mock import patch

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.vision.jersey import jersey_side
from services.vision.kits import KITS, colours
from test_jersey import BOX, shirt


def bgr(colour):
    return list(bytes.fromhex(colour[1:])[::-1])


def run(light, kind, calibrated):
    white = ",".join(str(round(230 * gain)) for gain in light[::-1]) if calibrated else ""
    totals = Counter()
    with patch.dict(os.environ, RIHLA_KIT_WHITE_RGB=white):
        for team, (_, base, accent) in KITS.items():
            frame = shirt(bgr(base))
            if kind != "uni":
                frame[245:330, 295:314] = bgr(accent) if kind == "motif" else (142, 179, 217)
            frame = np.clip(frame.astype(float) * light, 0, 255).astype(np.uint8)
            ok, data = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 76])
            if not ok:
                raise RuntimeError("Encodage JPEG impossible")
            image = cv.imdecode(data, cv.IMREAD_COLOR)
            for opponent in KITS:
                if opponent != team:
                    side = jersey_side(image, BOX, colours(f"{team},{opponent}"))
                    totals[side] += 1
    errors = totals["opponent"] + (totals["team"] if kind != "motif" else 0)
    return totals.total() - errors - totals[None], totals[None], errors


if __name__ == "__main__":
    print("Lumière | tissu | balance | bons saluts | abstentions | erreurs", flush=True)
    for name, light in (("neutre", (1, 1, 1)), ("chaude", (.75, .89, 1.04)),
                        ("froide", (1, .90, .74)), ("faible", (.64, .65, .62))):
        for kind, calibrated in (("motif", False), ("motif", True), ("uni", True), ("beige", True)):
            result = run(light, kind, calibrated)
            print(name, kind, "oui" if calibrated else "non", *result, sep=" | ", flush=True)
