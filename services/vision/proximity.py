"""Estimation instantanée de la zone de conversation, sans identité ni suivi."""

from functools import lru_cache
from math import isfinite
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
        # YuNet fournit une boîte, cinq points et une confiance. Une scène
        # mal formée ne doit pas autoriser le micro, même avec un autre visage.
        if len(face) not in (8, 15) or not all(isfinite(float(n)) for n in face):
            return "away", None
        x, y, w, h, lx, ly, rx, ry = map(float, face[:8])
        cx, cy = (x + w / 2) / width, (y + h / 2) / height
        if not (0 < w <= width and 0 < h <= height and .10 <= cy <= .90):
            continue
        # Une seconde personne proche compte même de profil ou en bord de cadre.
        if w >= scale / 1.75 and .04 <= cx <= .96:
            nearby.append((cx, w))
        if not (0 <= x <= width - w and 0 <= y <= height - h and .50 <= w/h <= 1.40):
            continue
        if not (.27 <= cx <= .73 and .26 * w <= rx - lx <= .70 * w
                and abs(ry - ly) <= .25 * w and abs((lx + rx - 2*x) / 2 - w/2) <= .18 * w):
            continue
        if len(face) == 15:
            nx, ny, left, bottom_l, right, bottom_r, confidence = map(float, face[8:])
            eyes = (ly + ry) / 2
            mouth = (bottom_l + bottom_r) / 2
            if not (.85 <= confidence <= 1 and x <= lx < rx <= x+w and
                    y < eyes < ny < mouth < y+h and x <= left < right <= x+w and
                    abs(nx - (lx + rx) / 2) <= .32 * (rx - lx)):
                continue
        frontal.append((w, (round(x) + round(w) / 2) / width, face))
    if len(nearby) > 1:
        # Une seule cible frontale au centre. Les personnes latérales doivent
        # être bien séparées et ne pas occuper le premier plan à sa place.
        central = [(w, face) for w, centre, face in frontal if w >= scale / 1.5
                   and abs(centre - .5) <= .11]
        lateral = [w for cx, w in nearby if abs(cx - .5) >= .24]
        if (len(central) == 1 and len(lateral) == len(nearby) - 1
                and max(lateral) <= 1.10 * central[0][0]):
            return "focus", central[0][1]
        return "group", None
    if not frontal:
        return "away", None
    closest, _, face = max(frontal, key=lambda candidate: candidate[0])
    if nearby and closest < scale / 1.75:
        # Le seul visage proche est de profil ou hors de l'axe.
        return "away", None
    distance = scale / closest
    if distance <= 1.5:
        return "near", face if len(faces) == 1 else None
    if distance <= 2:
        return "middle", None
    return ("far" if distance <= 3 else "away"), None


def _zone(faces, width, height):
    return _foreground(faces, width, height)[0]


def _mouth_window(face):
    """Fenêtre relative au visage, sans transmettre les points YuNet."""
    if len(face) != 15:
        return None
    x, y, w, h = map(float, face[:4])
    left, top_l, right, top_r, confidence = map(float, face[10:])
    span = right - left
    cx, cy = ((left + right) / 2 - x) / w, ((top_l + top_r) / 2 - y) / h
    # Une détection du visage ne suffit pas à localiser une bouche inclinée,
    # trop petite ou décentrée. Dans ce cas, omettre la fenêtre facultative.
    if not (confidence >= .90 and span >= 10 and .20 <= span / w <= .52
            and abs(top_l - top_r) <= .35 * span and .35 <= cx <= .65 and .62 <= cy <= .86):
        return None
    # Centre et largeur par pas de 5 % du visage, environ 6 % de marge de
    # chaque côté. Hauteur fixe de 25 %, même quand les lèvres bougent.
    col, row = round(20 * cx), round(20 * cy)
    columns = max(8, min(12, round(20 * (span / w + .12))))
    return [(2 * col - columns) / 40, (2 * row - 5) / 40, columns / 20, .25]


def detect_zone(raw, kits=None, *, framing=False):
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
        zone, face = _foreground(faces, width, height)
        box = tuple(round(float(n)) for n in face[:4]) if face is not None else None
        extra = {}
        if palette or zone == "focus":
            extra["side"] = None
            if zone == "near" and box:
                from .jersey import jersey_side
                extra["side"] = jersey_side(frame, box, palette)
        if box and (framing or zone == "focus"):
            # Coordonnées normalisées de cadrage, jamais d'image de retour,
            # de points de visage ou d'identifiant.
            x, y, w, h = box
            extra["frame"] = [round(n / dim, 4) for n, dim in
                              ((x, width), (y, height), (w, width), (h, height))]
            if framing and (mouth := _mouth_window(face)):
                extra["mouth"] = mouth
        return {"zone": zone, **extra} if extra else zone
    except cv.error as exc:
        raise RuntimeError("Détection indisponible") from exc
    finally:
        _lock.release()
