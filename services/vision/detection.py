"""Détection et passages. Aucun stockage des images de caméra."""
from pathlib import Path
from math import hypot
import os
from threading import Lock

import cv2 as cv
import numpy as np


class Motion:
    """Fond fixe calibré au démarrage. Une composante peut être un groupe."""

    def __init__(self):
        self.background = None

    def detect(self, frame):
        # Une grille de fond locale pour cette source seulement.
        small = cv.resize(frame, (160, 90), interpolation=cv.INTER_AREA).astype(np.int16)
        if self.background is None:
            self.background = small
            return [], 0
        delta = small - self.background
        delta -= np.median(delta, axis=(0, 1)).astype(np.int16)
        mask = (np.abs(delta).sum(axis=2) >= 88).astype(np.uint8)
        mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        _, _, stats, points = cv.connectedComponentsWithStats(mask)
        # Ignore les petits changements. Agrège les zones fusionnées en estimation
        # par surface, sans créer de fausses trajectoires pour la ligne.
        centers, count = [], 0
        for (_, _, _, h, area), (x, y) in zip(stats[1:], points[1:]):
            if area < 120 or h < 12:
                continue
            centers.append((x / 160, y / 90))
            count += max(1, round(area / 1850))
        return centers[:64], count


def square_blob(frame):
    """RGB normalisé, avec marges. Les deux réseaux ont des sorties distinctes."""
    h, w = frame.shape[:2]
    scale = min(640 / w, 640 / h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    dx, dy = (640 - nw) // 2, (640 - nh) // 2
    square = np.full((640, 640, 3), 114, np.uint8)
    square[dy:dy + nh, dx:dx + nw] = cv.resize(frame, (nw, nh))
    return cv.dnn.blobFromImage(square, 1 / 255, swapRB=True), scale, dx, dy


class Yolo:
    """Export ONNX YOLO brut, entrée carrée et classe 0 = personne."""

    def __init__(self):
        path = Path(os.getenv("RIHLA_YOLO_ONNX", ""))
        if not path.is_file() or path.suffix.lower() != ".onnx":
            raise ValueError("Modèle ONNX local manquant")
        self.net = cv.dnn.readNetFromONNX(str(path))
        self.lock = Lock()

    @staticmethod
    def centers(output, width, height, scale, dx, dy):
        # Formats bruts [1,N,4+classes] et [1,N,5+classes], dont versions transposées.
        if output.ndim != 3 or output.shape[0] != 1:
            raise ValueError("Format YOLO inattendu")
        rows = output[0]
        if rows.shape[0] in (5, 84, 85):
            rows = rows.T
        if rows.shape[1] not in (5, 84, 85):
            raise ValueError("Export YOLO incompatible")
        offset = 5 if rows.shape[1] == 85 else 4
        scores = rows[:, offset].copy()
        if offset == 5:
            scores *= rows[:, 4]
        indexes = np.flatnonzero((scores >= 0.45) & (scores <= 1)
                                 & (rows[:, offset:].argmax(axis=1) == 0))
        boxes, confidences, points = [], [], []
        for idx in indexes[np.argsort(scores[indexes])[::-1][:512]]:
            x, y, w, h = map(float, rows[idx, :4])
            if not (dx <= x < width * scale + dx and dy <= y < height * scale + dy
                    and 0 < w <= 1280 and 0 < h <= 1280):
                continue
            points.append(((x - dx) / (width * scale), (y - dy) / (height * scale)))
            boxes.append([int(x - w / 2), int(y - h / 2), int(w), int(h)])
            confidences.append(float(scores[idx]))
        if not boxes:
            return []
        keep = cv.dnn.NMSBoxes(boxes, confidences, 0.44, 0.45)
        return [points[i] for i in np.asarray(keep).flatten()[:64]]

    def detect(self, frame):
        h, w = frame.shape[:2]
        blob, scale, dx, dy = square_blob(frame)
        with self.lock:
            self.net.setInput(blob)
            centers = self.centers(self.net.forward(), w, h, scale, dx, dy)
        return centers, len(centers)


class Line:
    """Appariement géométrique entre images voisines sans identifiant."""

    def __init__(self):
        self.previous = []

    def update(self, centers):
        current = [(x, y, -1 if x < 0.45 else 1 if x > 0.55 else 0) for x, y in centers]
        # Priorité aux paires les plus proches, quel que soit l'ordre des boîtes
        # du détecteur. Les coordonnées départagent les distances identiques.
        pairs = []
        for i, point in enumerate(current):
            for j, before in enumerate(self.previous):
                distance = hypot(point[0] - before[0], point[1] - before[1])
                if distance <= 0.30:
                    pairs.append((distance, point, before, i, j))
        used_now, used_before = set(), set()
        entries = exits = 0
        for _, (x, y, side), (_, _, last_side), i, j in sorted(pairs):
            if i in used_now or j in used_before:
                continue
            used_now.add(i)
            used_before.add(j)
            entries += int(last_side == -1 and side == 1)
            exits += int(last_side == 1 and side == -1)
            current[i] = (x, y, side or last_side)
        self.previous = current
        return entries, exits
