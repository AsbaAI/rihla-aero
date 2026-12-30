"""Estimation instantanée de la zone de conversation, sans identité ni suivi."""

from functools import lru_cache
from math import isfinite
from threading import Lock
import os

import cv2 as cv
import numpy as np

from preparer_visage import verify
from .engine import decode_jpeg
from .kits import colours

_lock = Lock()

# Portée de la parole estimée à partir du réglage à 1 m (+10 % de marge).
_SPEECH_RANGE = 1.10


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


def _foreground(faces, width, height, scale):
    """Repérer un interlocuteur ou une scène ambiguë, sans identifier les personnes."""
    if faces is None:
        return "away", None, []
    frontal = []
    nearby = []
    for face in faces:
        # YuNet fournit une boîte, cinq points et une confiance. Une scène
        # mal formée ne doit pas autoriser le micro, même avec un autre visage.
        if len(face) not in (8, 15) or not all(isfinite(float(n)) for n in face):
            return "away", None, []
        x, y, w, h, lx, ly, rx, ry = map(float, face[:8])
        cx, cy = (x + w / 2) / width, (y + h / 2) / height
        # À 30 cm le visage déborde du cadre. Garder une boîte coupée par le
        # bord tant que les yeux et la bouche, vérifiés plus bas, restent visibles.
        if not (0 < w <= 1.35 * width and 0 < h <= 1.6 * height and .10 <= cy <= .90):
            continue
        # Une seconde personne proche compte même de profil ou en bord de cadre.
        if w >= scale / 1.75 and .04 <= cx <= .96:
            nearby.append((cx, w))
        inside = 0 <= x <= width - w and 0 <= y <= height - h
        if not (.50 <= w/h <= 1.40 and (inside or (
                w * _SPEECH_RANGE >= scale and len(face) == 15 and
                all(0 <= float(face[i]) <= width for i in (4, 6, 10, 12)) and
                all(0 <= float(face[i]) <= height for i in (5, 7, 11, 13))))):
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
        # Le navigateur peut comparer plusieurs bouches au même instant.
        # Le tri spatial évite de changer leur ordre avec le score de YuNet.
        close = [face for w, _, face in frontal if w * _SPEECH_RANGE >= scale]
        close.sort(key=lambda f: abs(f[0] + f[2]/2 - width/2))
        candidates = sorted(close[:3], key=lambda f: f[0] + f[2]/2)
        # Une seule cible frontale au centre. Les personnes latérales doivent
        # être bien séparées et ne pas occuper le premier plan à sa place.
        central = [(w, face) for w, centre, face in frontal if w >= scale / 1.5
                   and abs(centre - .5) <= .11]
        lateral = [w for cx, w in nearby if abs(cx - .5) >= .24]
        if (len(central) == 1 and len(lateral) == len(nearby) - 1
                and max(lateral) <= 1.10 * central[0][0]):
            return "focus", central[0][1], candidates
        return "group", None, candidates
    if not frontal:
        return "away", None, []
    closest, _, face = max(frontal, key=lambda candidate: candidate[0])
    if nearby and closest < scale / 1.75:
        # Le seul visage proche est de profil ou hors de l'axe.
        return "away", None, []
    distance = scale / closest
    if distance <= 1.5:
        return "near", face, []
    if distance <= 2:
        return "middle", None, []
    return ("far" if distance <= 3 else "away"), None, []


def _zone(faces, width, height):
    return _foreground(faces, width, height, _reference() * max(width, height))[0]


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


def _covered(frame, face):
    """Indice d'occultation du nez et de la bouche, à confirmer sur plusieurs vues.

    YuNet fournit des repères même sur un masque. Leur absence ou le simple
    manque de mouvement ne suffisent donc jamais à autoriser l'écoute audio.
    """
    if len(face) != 15:
        return False
    x, y, w, h = map(round, face[:4])
    if min(w, h) < 40:
        return False
    eyes = round(((float(face[5]) + float(face[7])) / 2 - y) * 48 / h)
    nose = round((float(face[9]) - y) * 48 / h)
    lips = round(((float(face[11]) + float(face[13])) / 2 - y) * 48 / h)
    if not (12 <= eyes <= 24 and eyes + 4 <= nose <= lips - 3 and 29 <= lips <= 41):
        return False
    # Comparaison relative au même visage, sans référence de couleur de peau.
    roi = cv.resize(frame[y:y+h, x:x+w], (48, 48), interpolation=cv.INTER_AREA)
    color = cv.cvtColor(cv.GaussianBlur(roi, (3, 3), 0), cv.COLOR_BGR2YCrCb).astype(np.float32)
    color[:, :, 1:] *= 2  # Donner moins de poids aux ombres et à l'éclairage.
    mouth = color[lips-4:lips+5, 10:38]
    reference = np.median(mouth, axis=(0, 1))
    # Un simple changement d'éclairage conserve approximativement la teinte.
    # La référence haute évite aussi de prendre des lunettes pour un masque.
    brow = color[eyes-10:eyes-6, 14:34].mean(axis=(0, 1))

    def chroma(pixel):
        return (pixel[1:] - 256) * 80 / max(60, pixel[0])

    if np.linalg.norm(chroma(brow) - chroma(reference)) < 14:
        return False
    # Rejeter une zone présentant le contraste typique des lèvres ou une
    # texture trop complexe pour décider (moustache, plis marqués, flou).
    if (np.linalg.norm(mouth - reference, axis=2) > 29).mean() > .15:
        return False
    # Chercher un bord large entre les yeux et le nez. Les deux joues et
    # l'arête du nez doivent toutes rejoindre la même surface en dessous.
    strips = np.stack([color[:, i:i+6].mean(axis=1) for i in (9, 21, 33)], axis=1)
    distance = np.linalg.norm(strips - reference, axis=2)
    if distance[nose, 1] > 28:
        return False  # Une barbe ou une écharpe sous le nez ne suffit pas.
    start, end = eyes + 1, min(nose, lips - 7)
    before, after = distance[start:end], distance[start+5:end+5]
    edges = np.where(after < 25, before - after, 0).max(axis=0, initial=0)
    return bool(edges.min() > 39 and np.median(edges) > 55)


def _framing(frame, face, scale):
    """Informations minimales nécessaires au filtre, relatives à la vignette."""
    distance = scale / float(face[2])
    height, width = frame.shape[:2]
    close = float(face[2]) * _SPEECH_RANGE >= scale
    # Rester dans la vignette, y compris si le front ou le menton dépassent.
    left, top = max(0., float(face[0])), max(0., float(face[1]))
    right, bottom = min(width, float(face[0] + face[2])), min(height, float(face[1] + face[3]))
    face = np.array([left, top, right - left, bottom - top, *face[4:]], dtype=np.float32)
    info = {
        "frame": [round(float(n) / dim, 4) for n, dim in zip(face[:4], (width, height, width, height))],
        "close": close,
        # Repère arrondi en mètres. Sert à éteindre le micro au-delà de 1 m.
        "distance": round(min(9.95, distance) * 20) / 20,
        "covered": close and _covered(frame, face),
    }
    if mouth := _mouth_window(face):
        info["mouth"] = mouth
    return info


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
        scale = _reference() * max(width, height)
        zone, face, candidates = _foreground(faces, width, height, scale)
        box = tuple(round(float(n)) for n in face[:4]) if face is not None else None
        extra = {}
        if palette or zone == "focus":
            extra["side"] = None
            if zone == "near" and box and len(faces) == 1 and min(box[:2]) >= 0:
                from .jersey import jersey_side
                extra["side"] = jersey_side(frame, box, palette)
        if framing:
            principal = _framing(frame, face, scale) if box else {}
            extra.update(principal)
            if zone in ("focus", "group"):
                extra["candidates"] = [
                    principal if candidate is face else _framing(frame, candidate, scale)
                    for candidate in candidates
                ]
        elif zone == "focus":
            # Coordonnées normalisées de cadrage, jamais d'image de retour,
            # de points de visage ou d'identifiant.
            x, y, w, h = box
            extra["frame"] = [round(n / dim, 4) for n, dim in
                              ((x, width), (y, height), (w, width), (h, height))]
        return {"zone": zone, **extra} if extra else zone
    except cv.error as exc:
        raise RuntimeError("Détection indisponible") from exc
    finally:
        _lock.release()
