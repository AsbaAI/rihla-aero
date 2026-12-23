"""Estimation locale de frontalité et d'immobilité, sans identification."""

from math import hypot, isfinite
from time import monotonic

import cv2 as cv
import numpy as np

from preparer_visage import verify


class Attention:
    """Une instance par caméra, appelée en série. Aucune trame n'est conservée.

    ready reste vrai tant que la condition est maintenue. L'interface déclenche
    le salut à la transition. La pose ne prouve ni le regard ni la présence
    d'une personne réelle (une photographie peut aussi être détectée).
    """

    HOLD_SECONDS = 4.0
    MAX_GAP = 0.85

    def __init__(self):
        self._detector = cv.FaceDetectorYN.create(
            str(verify()), "", (640, 360), 0.82, 0.30, 500
        )
        self.reset()

    def reset(self):
        self.face_box = None
        self._anchor = None
        self._start = self._last = None

    @staticmethod
    def _frontal(face):
        """Évaluer les cinq repères YuNet sans conserver leurs coordonnées."""
        x, y, w, h, lx, ly, rx, ry, nx, ny, mx1, my1, mx2, my2 = map(float, face[:14])
        span = rx - lx
        mid_x, mid_y = (lx + rx) / 2, (ly + ry) / 2
        mouth_y = (my1 + my2) / 2
        return (
            0.32 * w <= span <= 0.65 * w
            and abs(ly - ry) <= 0.25 * span
            and abs(mid_x - (x + w / 2)) <= 0.13 * w
            and y + 0.18 * h <= mid_y <= y + 0.54 * h
            and abs(nx - mid_x) <= 0.20 * span
            and mid_y + 0.07 * h <= ny <= mouth_y - 0.04 * h
            and 0.20 * h <= mouth_y - mid_y <= 0.55 * h
            and abs((mx1 + mx2) / 2 - mid_x) <= 0.22 * span
        )

    def _detect(self, frame):
        h, w = frame.shape[:2]
        scale = min(1, 640 / max(h, w))
        if scale < 1:
            frame = cv.resize(
                frame, (round(w * scale), round(h * scale)), interpolation=cv.INTER_AREA
            )
        self._detector.setInputSize((frame.shape[1], frame.shape[0]))
        _, faces = self._detector.detect(frame)
        if faces is None:
            return []
        result = []
        for face in faces:
            box = tuple(round(float(v) / scale) for v in face[:4])
            result.append((box, len(faces) == 1 and self._frontal(face)))
        return result

    def observe(self, frame_bgr, now=None):
        """Horloge en secondes monotones. face_box locale au format x, y, w, h."""
        now = monotonic() if now is None else now
        if (
            not isinstance(frame_bgr, np.ndarray)
            or frame_bgr.dtype != np.uint8
            or frame_bgr.ndim != 3
            or frame_bgr.shape[2] != 3
            or min(frame_bgr.shape[:2]) < 32
            or not isfinite(now)
        ):
            self.reset()
            raise ValueError("Image BGR ou horodatage invalide")
        try:
            faces = self._detect(frame_bgr)
        except (cv.error, ValueError, OverflowError):
            self.reset()
            raise

        if len(faces) != 1:
            self.reset()
            state = "multiple" if faces else "absent"
            return {"state": state, "elapsed_ms": 0, "ready": False}

        box, frontal = faces[0]
        height, width = frame_bgr.shape[:2]
        x, y, w, h = box
        cx, cy = x + w / 2, y + h / 2
        if not (
            frontal
            and 0.28 <= cx / width <= 0.72
            and 0.20 <= cy / height <= 0.75
            and h >= 0.18 * height
            and 0 <= x <= width - w
            and 0 <= y <= height - h
        ):
            self.reset()
            return {"state": "turn", "elapsed_ms": 0, "ready": False}

        self.face_box = box
        current = (cx, cy, w, h)
        if self._anchor is None:
            self._anchor, self._start = current, now
        else:
            # L'ancre reste fixe. Une dérive lente ne doit pas passer pour un arrêt.
            ax, ay, aw, ah = self._anchor
            if (
                now <= self._last
                or now > self._last + self.MAX_GAP
                or hypot(cx - ax, cy - ay) > 0.16 * aw
                or abs(w - aw) > 0.18 * aw
                or abs(h - ah) > 0.18 * ah
            ):
                self._anchor, self._start, self._last = current, now, now
                return {"state": "moving", "elapsed_ms": 0, "ready": False}
        self._last = now
        ready = now - self._start >= self.HOLD_SECONDS
        return {
            "state": "ready" if ready else "waiting",
            "elapsed_ms": int(1000 * min(now - self._start, self.HOLD_SECONDS)),
            "ready": ready,
        }
