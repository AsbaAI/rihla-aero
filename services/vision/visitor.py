"""Retrouver, d'une borne à la suivante, un voyageur qui l'a demandé.

Trois contrôles, du moins coûteux au plus sûr :
1. la tenue (tête ou couvre-chef, col, haut, bas) ;
2. la carrure et les proportions du visage ;
3. le visage, avec un seuil souple parce que les deux premiers concordent.
Si la tenue ou la carrure ne concordent plus (veste retirée, contre-jour), le
visage est comparé seul, avec un seuil plus strict.

Aucune image n'est conservée et rien n'est écrit sur disque. Une tenue ne
suffit jamais : elle ne sert qu'à choisir le seuil appliqué au visage.
"""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import Lock

import cv2 as cv
import numpy as np

from preparer_visage import FACE_ID, verify

from .engine import decode_jpeg

_lock = Lock()
LIGHT, STRICT = .44, .52  # Similarité du visage, avec puis sans tenue concordante.
MARGIN = .06  # Écart exigé avec le deuxième profil le plus proche.
CLOTHES, SHAPE = .70, .085
SMALLEST = 44  # Largeur minimale du visage, en pixels.

# Bandes sous et sur le visage : haut, bas, demi-largeur, en tailles de visage.
_BANDS = ((-.30, .08, .45), (1.02, 1.28, .30), (1.45, 2.30, .70), (4.0, 5.0, .55))
_WEIGHTS = np.array([.20, .10, .45, .25])


@dataclass(frozen=True, slots=True, eq=False)
class Profile:
    colours: tuple
    shoulders: float | None
    shape: np.ndarray
    face: np.ndarray


@lru_cache(maxsize=1)
def _models():
    path = Path(FACE_ID.path)
    if (not path.is_file() or path.stat().st_size != FACE_ID.size
            or sha256(path.read_bytes()).hexdigest() != FACE_ID.digest):
        raise RuntimeError("Modèle de visage absent. Lancer python preparer_visage.py --reconnaissance.")
    try:
        return (cv.FaceDetectorYN.create(str(verify()), "", (640, 360), .80, .30, 50),
                cv.FaceRecognizerSF.create(str(path), ""))
    except (OSError, ValueError, cv.error) as exc:
        raise RuntimeError("Reconnaissance indisponible") from exc


def available():
    path = Path(FACE_ID.path)
    return path.is_file() and path.stat().st_size == FACE_ID.size


def _histogram(region):
    """Teintes et gris d'un tissu, lissés pour tolérer deux caméras différentes."""
    sample = cv.resize(region, (32, 24), interpolation=cv.INTER_AREA)
    hue, saturation, value = (c.astype(np.float32) for c in cv.split(cv.cvtColor(sample, cv.COLOR_BGR2HSV)))
    # Un tissu très sombre n'a pas de teinte fiable, même saturé.
    colour = np.clip((saturation - 45) / 50, 0, 1) * np.clip((value - 35) / 40, 0, 1)
    bins = np.zeros(16, np.float32)
    position = hue / 15
    low = np.floor(position).astype(int)
    part = position - low
    np.add.at(bins, low.ravel() % 12, (colour * (1 - part)).ravel())
    np.add.at(bins, (low.ravel() + 1) % 12, (colour * part).ravel())
    level = np.clip(value / 255 * 3, 0, 2.999)
    low = np.floor(level).astype(int)
    part = level - low
    np.add.at(bins, 12 + low.ravel(), ((1 - colour) * (1 - part)).ravel())
    np.add.at(bins, 13 + low.ravel(), ((1 - colour) * part).ravel())
    return bins / max(1e-6, float(bins.sum()))


def _colours(frame, box):
    x, y, w, h = box
    height, width = frame.shape[:2]
    result = []
    for top, bottom, half in _BANDS:
        t, b = y + top * h, y + bottom * h
        left, right = x + w * (.5 - half), x + w * (.5 + half)
        clear = (max(0, min(b, height) - max(t, 0)) * max(0, min(right, width) - max(left, 0))
                 / ((b - t) * (right - left)))
        # Une bande coupée par le bord n'est pas comparée, au lieu d'être fausse.
        # De près, un tiers du haut suffit : le tissu y est le même.
        if clear < (.33 if half == .70 else .75):
            result.append(None)
            continue
        result.append(_histogram(frame[max(0, round(t)):round(b), max(0, round(left)):round(right)]))
    return tuple(result)


def _shoulders(frame, box):
    """Largeur d'épaules en largeurs de visage, mesurée sur la couleur du haut."""
    x, y, w, h = box
    height, width = frame.shape[:2]
    top, bottom = round(y + 1.55 * h), round(y + 1.85 * h)
    left, right = round(x - 1.3 * w), round(x + 2.3 * w)
    if left < 0 or right > width or bottom > height or bottom - top < 4:
        return None
    strip = cv.resize(frame[top:bottom, left:right], (144, 6), interpolation=cv.INTER_AREA)
    lab = cv.cvtColor(strip, cv.COLOR_BGR2LAB).astype(np.float32).mean(axis=0)
    # Bras et torse ont la même couleur : partir du torse vers chaque bord.
    fabric = np.median(lab[56:88], axis=0)
    same = np.linalg.norm((lab - fabric) * (.6, 1, 1), axis=1) < 22
    smooth = np.convolve(same, np.ones(5) / 5, "same") >= .5
    start = end = 72
    while start > 0 and smooth[start - 1]:
        start -= 1
    while end < 143 and smooth[end + 1]:
        end += 1
    # Un fond de la même couleur que le vêtement rend la mesure inutilisable.
    if start <= 2 or end >= 141 or end - start < 44:
        return None
    return (end - start) / 40


def _shape(face):
    """Longueur et largeur du visage, position des yeux, du nez et de la bouche."""
    points = np.asarray(face[4:14], np.float32).reshape(5, 2)
    eyes, mouth = (points[0] + points[1]) / 2, (points[3] + points[4]) / 2
    span, drop = np.linalg.norm(points[1] - points[0]), np.linalg.norm(mouth - eyes)
    nose = float(np.dot(points[2] - eyes, mouth - eyes)) / max(1e-6, drop * drop)
    return np.log(np.maximum(1e-3, [face[3] / face[2], drop / span,
                                    np.linalg.norm(points[4] - points[3]) / span, nose])).astype(np.float32)


def _turned(face):
    points = np.asarray(face[4:14], np.float32).reshape(5, 2)
    span = points[1] - points[0]
    length = max(1e-6, float(np.linalg.norm(span)))
    return abs(float(np.dot(points[2] - (points[0] + points[1]) / 2, span))) / length ** 2 > .38


def _faces(frame):
    """Visages exploitables du premier plan, du plus central au plus latéral."""
    detector, _ = _models()
    height, width = frame.shape[:2]
    detector.setInputSize((width, height))
    _, faces = detector.detect(frame)
    if faces is None:
        return []
    usable = [f for f in faces if np.isfinite(f).all() and f[2] >= SMALLEST and f[3] >= SMALLEST and not _turned(f)]
    if not usable:
        return []
    front = max(f[2] for f in usable)
    usable = [f for f in usable if f[2] >= .7 * front]
    return sorted(usable, key=lambda f: abs(f[0] + f[2] / 2 - width / 2))[:3]


def _embed(frame, face):
    _, recognizer = _models()
    vector = recognizer.feature(recognizer.alignCrop(frame, face)).ravel().astype(np.float32)
    return vector / max(1e-6, float(np.linalg.norm(vector)))


def _open(raw):
    frame = decode_jpeg(raw)
    scale = 640 / max(frame.shape[:2])
    return cv.resize(frame, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA) if scale < 1 else frame


def enrol(raw):
    """Profil de la personne placée au centre, ou None si elle est mal cadrée."""
    from .proximity import _covered

    with _lock:
        try:
            frame = _open(raw)
            faces = _faces(frame)
            if not faces or _covered(frame, faces[0]):
                return None
            face = faces[0]
            box = [float(v) for v in face[:4]]
            return Profile(_colours(frame, box), _shoulders(frame, box), _shape(face), _embed(frame, face))
        except cv.error as exc:
            raise RuntimeError("Reconnaissance indisponible") from exc


def clothing(first, second):
    """Ressemblance de 0 à 1 des bandes visibles sur les deux vues. None sans le haut."""
    if first[2] is None or second[2] is None:
        return None
    scores = np.array([-1 if a is None or b is None else float(np.sqrt(a * b).sum())
                       for a, b in zip(first, second)])
    seen = scores >= 0
    return float((scores[seen] * _WEIGHTS[seen]).sum() / _WEIGHTS[seen].sum())


def same_face(first, second):
    return float(first.face @ second.face) >= STRICT


def _build(profile, shoulders, shape):
    if float(np.abs(profile.shape - shape).mean()) > SHAPE:
        return False
    return not (profile.shoulders and shoulders) or abs(np.log(profile.shoulders / shoulders)) < .22


def recognise(raw, profiles):
    """(clé, étape) du seul profil qui convient, sinon None. `profiles` : clé → Profile."""
    if not profiles:
        return None
    if not _lock.acquire(blocking=False):
        raise BlockingIOError
    try:
        frame = _open(raw)
        found = []
        for face in _faces(frame):
            box = [float(v) for v in face[:4]]
            colours, shape = _colours(frame, box), _shape(face)
            dressed = {key for key, p in profiles.items() if (clothing(p.colours, colours) or 0) >= CLOTHES}
            if dressed:
                shoulders = _shoulders(frame, box)
                dressed = {key for key in dressed if _build(profiles[key], shoulders, shape)}
            # Un seul calcul du visage, comparé ensuite en quelques microsecondes.
            vector = _embed(frame, face)
            scores = sorted(((float(p.face @ vector), key) for key, p in profiles.items()), reverse=True)
            score, key = scores[0]
            if len(scores) > 1 and score - scores[1][0] < MARGIN:
                continue
            if score >= (LIGHT if key in dressed else STRICT):
                found.append((score, key, "outfit" if key in dressed else "face"))
        return max(found)[1:] if found else None
    except cv.error as exc:
        raise RuntimeError("Reconnaissance indisponible") from exc
    finally:
        _lock.release()
