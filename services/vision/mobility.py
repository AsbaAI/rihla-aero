"""Signal de confort optionnel du pilote local. Aucune image dans l'état du suivi."""
from math import hypot
import os
from pathlib import Path

import cv2 as cv
import numpy as np

from .detection import square_blob


def candidate(output, width, height, dx, dy):
    """Export brut [1, N, 7] ou [1, 7, N] d'un modèle métier à trois classes."""
    if (not isinstance(output, np.ndarray) or output.ndim != 3 or output.shape[0] != 1
            or output.shape[1:].count(7) != 1 or max(output.shape) > 65536):
        raise ValueError("Format du modèle incompatible")
    rows = output[0] if output.shape[2] == 7 else output[0].T
    scores = rows[:, 4:]
    if not np.isfinite(rows).all() or np.any((scores < 0) | (scores > 1)):
        raise ValueError("Sortie du modèle invalide")

    # Les boîtes qui se chevauchent autour du même objet sont courantes avant NMS.
    # En cas de propositions éloignées ou contradictoires, rester neutre.
    selected = None
    indexes = np.flatnonzero(scores.max(axis=1) >= .85)
    if len(indexes) > 512:
        return None
    for i in indexes:
        x, y, w, h = map(float, rows[i, :4])
        x, y = (x - dx) / width, (y - dy) / height
        if not (.1 <= x <= .9 and .2 <= y <= .95 and
                .01 <= w / width <= 1 and .12 <= h / height <= 1):
            continue
        confidence = np.sort(scores[i])
        if confidence[-1] - confidence[-2] < .2:
            return None
        hit = (int(scores[i].argmax()), x, y)
        if selected is not None and not consistent(selected, hit):
            return None
        selected = hit
    return selected


def consistent(a, b):
    return a[0] == b[0] and hypot(a[1] - b[1], a[2] - b[2]) <= .1


class Mobility:
    """Une instance par connexion du pilote USB ou RTSP de la borne."""

    def __init__(self, net):
        self.net = net
        self.reset()

    @classmethod
    def configured(cls):
        # Aucune activation implicite à partir du modèle qui compte les personnes.
        try:
            name = os.environ.get("RIHLA_MOBILITY_ONNX", "")
            if not name or name.replace("\\", "/").startswith("//"):
                return None
            path = Path(name)
            if path.is_absolute() and path.suffix.lower() == ".onnx" and path.is_file():
                return cls(cv.dnn.readNetFromONNX(str(path)))
        except Exception:
            # Un mauvais fichier ne doit pas couper le capteur de présence.
            return None
        return None

    def reset(self):
        self.anchor = None
        self.since = self.last = None
        self.frames = 0

    def observe(self, frame, present, at):
        if not present or self.net is None:
            self.reset()
            return False
        if self.last is not None:
            if at <= self.last:
                return False
            if at > self.last + 1.25:
                self.reset()
        try:
            blob, scale, dx, dy = square_blob(frame)
            self.net.setInput(blob)
            h, w = frame.shape[:2]
            hit = candidate(self.net.forward(), w * scale, h * scale, dx, dy)
        except Exception:
            # Toute erreur du module facultatif coupe ce module jusqu'à la
            # prochaine connexion, sans interrompre la mesure de présence.
            self.net = None
            self.reset()
            return False
        if hit is None:
            self.reset()
            return False
        if self.anchor is None or not consistent(self.anchor, hit):
            self.anchor = hit
            self.since = at
            self.frames = 0
        self.last = at
        self.frames += 1
        return self.frames >= 3 and at >= self.since + .6
