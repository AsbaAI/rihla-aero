"""Estimation instantanée de la zone de conversation, sans identité ni suivi."""

from functools import lru_cache
from threading import Lock
import os

import cv2 as cv

from preparer_visage import verify
from .engine import decode_jpeg
from .kits import colours

_lock = Lock()


@lru_cache(maxsize=1)
def _detector():
    # Un seul réseau sur l'instance Free. Les observations restent dans l'appel.
    try:
        return cv.FaceDetectorYN.create(str(verify()), "", (448, 448), 0.80, 0.30, 100)
    except (OSError, ValueError, cv.error) as exc:
        raise RuntimeError("YuNet indisponible") from exc


def _reference():
    """Largeur apparente d'un visage à 1 m, rapportée au côté long de l'image."""
    try:
        reference = float(os.getenv("RIHLA_FACE_WIDTH_AT_1M", "0.20"))
        if 0.08 <= reference <= 0.50:
            return reference
    except ValueError:
        pass
    raise RuntimeError("Étalonnage de la caméra invalide")


def _foreground(faces, width, height):
    """Repérer un interlocuteur ou une scène ambiguë, sans identifier les personnes."""
    if faces is None:
        return "away", None
    frontal = []
    nearby = []
    scale = _reference() * max(width, height)
    for face in faces:
        x, y, w, h, lx, ly, rx, ry = map(float, face[:8])
        cx, cy = (x + w / 2) / width, (y + h / 2) / height
        if not (0 < w <= width and 0 < h <= height and 0 <= x <= width - w
                and 0 <= y <= height - h and .10 <= cy <= .90):
            continue
        if w >= scale / 1.75 and .08 <= cx <= .92:
            nearby.append(w)
        if not (.20 <= cx <= .80 and .26 * w <= rx - lx <= .70 * w
                and abs(ry - ly) <= .25 * w and abs((lx + rx - 2*x) / 2 - w/2) <= .18 * w):
            continue
        # Pour les détections YuNet, éliminer un profil dont le nez est décentré.
        if len(face) >= 14 and abs(float(face[8]) - (lx + rx) / 2) > .32 * (rx - lx):
            continue
        frontal.append((w, (round(x), round(y), round(w), round(h))))
    if len(nearby) > 1:
        return "group", None
    if not frontal:
        return "away", None
    closest, box = max(frontal)
    distance = scale / closest
    if distance <= 1.5:
        return "near", box if len(faces) == 1 else None
    if distance <= 2:
        return "middle", None
    return ("far" if distance <= 3 else "away"), None


def _zone(faces, width, height):
    return _foreground(faces, width, height)[0]


def detect_zone(raw, kits=None):
    """Refuser les anciennes images. Le mode maillot demande un accord distinct."""
    palette = colours(kits) if kits else None
    if not _lock.acquire(blocking=False):
        raise BlockingIOError
    try:
        frame = decode_jpeg(raw)
        height, width = frame.shape[:2]
        if max(height, width) > 448:
            raise ValueError("Vignette trop grande")
        detector = _detector()
        detector.setInputSize((width, height))
        _, faces = detector.detect(frame)
        zone, box = _foreground(faces, width, height)
        if not palette:
            return zone
        from .jersey import jersey_side
        side = jersey_side(frame, box, palette) if box else None
        return {"zone": zone, "side": side}
    except cv.error as exc:
        raise RuntimeError("Détection indisponible") from exc
    finally:
        _lock.release()
