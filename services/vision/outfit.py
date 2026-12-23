"""Indice vestimentaire volontaire et approximatif pour une démo.

Le visiteur doit être seul, face à la borne et cadré jusqu'au buste. La boîte
sert uniquement à positionner deux bandes de tissu présumées. Les pixels du
visage ne sont pas lus. Le résultat, partagé par de nombreux visiteurs, ne
permet ni de choisir une session à leur place ni de confirmer une identité.
"""

from collections import deque
from collections.abc import Iterable

import cv2 as cv
import numpy as np

Colors = tuple[str, str]
_PALETTE = (
    "red",
    "orange",
    "yellow",
    "green",
    "cyan",
    "blue",
    "purple",
    "pink",
    "black",
    "gray",
    "white",
)
# Angle de teinte OpenCV de 0 à 179, le rouge chevauche la limite.
_HUES = np.asarray([8, 20, 36, 82, 100, 130, 155, 170])


def _dominant(band: np.ndarray) -> str | None:
    # Échantillonnage borné, sans moyenner les couleurs d'un motif bicolore.
    sample = cv.resize(band, (24, 12), interpolation=cv.INTER_NEAREST)
    hue, saturation, value = cv.split(cv.cvtColor(sample, cv.COLOR_BGR2HSV))
    labels = np.searchsorted(_HUES, hue, side="right") % len(_HUES)
    labels[saturation < 65] = len(_PALETTE)  # couleur incertaine
    neutral = saturation <= 40
    labels[neutral & (value >= 195)] = 10
    labels[neutral & (value < 195)] = 9
    labels[value < 48] = 8
    counts = np.bincount(labels.ravel(), minlength=len(_PALETTE))[: len(_PALETTE)]
    winner = int(counts.argmax())
    # Les pixels incertains restent compris dans le dénominateur.
    return _PALETTE[winner] if counts[winner] >= 0.72 * labels.size else None


def fabric_bands(frame_bgr, face_box):
    """Deux vues temporaires du buste sous une boîte frontale valide."""
    if (
        not isinstance(frame_bgr, np.ndarray)
        or frame_bgr.dtype != np.uint8
        or frame_bgr.ndim != 3
        or frame_bgr.shape[2] != 3
    ):
        return None
    try:
        box = tuple(face_box)
    except TypeError:
        return None
    if len(box) != 4 or not all(isinstance(v, (int, np.integer)) for v in box):
        return None
    x, y, w, h = map(int, box)
    height, width = frame_bgr.shape[:2]
    if (
        min(w, h) < 24
        or x < 0
        or y < 0
        or x + w > width
        or y + h > height
        or not 0.65 <= w / h <= 1.5
    ):
        return None

    # Marge sous le menton. Les deux fenêtres sont entièrement sous la boîte.
    left, right = x - w // 8, x + w + w // 8
    first, mid, second, end = (y + h + round(h * f) for f in (0.50, 0.80, 0.95, 1.25))
    if left < 0 or right > width or end > height:
        return None
    return frame_bgr[first:mid, left:right], frame_bgr[second:end, left:right]


def signature(frame_bgr: np.ndarray, face_box) -> Colors | None:
    """Deux couleurs du buste (haut, bas) ou None si le cadrage est insuffisant.

    Appeler après accord, avec une seule boîte frontale (x, y, largeur,
    hauteur) en pixels de cette image. Aucune image ni empreinte conservée.
    """
    bands = fabric_bands(frame_bgr, face_box)
    if bands is None:
        return None
    upper, lower = map(_dominant, bands)
    return (upper, lower) if upper and lower else None


def consensus(samples: Iterable[Colors | None]) -> Colors | None:
    """Exiger trois observations successives valides et identiques, None inclus dans la fenêtre."""
    recent = deque(samples, maxlen=3)
    if len(recent) != 3:
        return None
    for pair in recent:
        if (
            not isinstance(pair, tuple)
            or len(pair) != 2
            or any(not isinstance(c, str) or c not in _PALETTE for c in pair)
        ):
            return None
    return recent[0] if recent[0] == recent[1] == recent[2] else None
