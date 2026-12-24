"""Estimation instantanée de la zone de conversation, sans identité ni suivi."""

from functools import lru_cache
from threading import Lock
import os

import cv2 as cv

from preparer_visage import verify
from .engine import decode_jpeg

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


def _zone(faces, width, height):
    if faces is None:
        return "away"
    # Le premier plan au centre a priorité sur les passants en arrière-plan.
    # Un visage aperçu de profil ou coupé au bord ne suffit pas pour ouvrir le micro.
    closest = 0
    for face in faces:
        x, y, w, h, left_x, left_y, right_x, right_y = map(float, face[:8])
        cx, cy = x + w / 2, y + h / 2
        if (
            0.20 <= cx / width <= 0.80
            and 0.10 <= cy / height <= 0.90
            and 0.26 * w <= right_x - left_x <= 0.70 * w
            and abs(right_y - left_y) <= 0.25 * w
            and 0 <= x <= width - w and 0 < h
        ):
            closest = max(closest, w)
    if not closest:
        return "away"
    # Le grand côté est invariant lors d'un passage paysage ↔ portrait.
    distance = _reference() * max(width, height) / closest
    if distance <= 1.5:
        return "near"
    if distance <= 2:
        return "middle"
    if distance <= 3:
        return "far"
    return "away"


def detect_zone(raw):
    """Retourne uniquement une zone. Refuse la mise en file d'anciennes images."""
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
        return _zone(faces, width, height)
    except cv.error as exc:
        raise RuntimeError("Détection indisponible") from exc
    finally:
        _lock.release()
