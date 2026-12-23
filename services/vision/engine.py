"""Traitement d'une source à la fois, en mémoire locale."""
from io import BytesIO
from time import monotonic
from threading import Lock

import cv2 as cv
import numpy as np
from PIL import Image

from .detection import Line, Motion, Yolo
from .ticket import read_ticket

MAX_JPEG = 2 * 1024 * 1024


def decode_jpeg(data):
    if not isinstance(data, bytes) or not 4 <= len(data) <= MAX_JPEG:
        raise ValueError("Taille JPEG invalide")
    try:
        with Image.open(BytesIO(data), formats=["JPEG"]) as image:
            w, h = image.size
            if min(w, h) < 32 or max(w, h) > 1920 or w * h > 1920 * 1080:
                raise ValueError("Dimensions JPEG invalides")
            return cv.cvtColor(np.asarray(image.convert("RGB")), cv.COLOR_RGB2BGR)
    except (Image.DecompressionBombError, OSError, SyntaxError, cv.error) as exc:
        raise ValueError("Image JPEG invalide") from exc


class Engine:
    """Une instance par caméra et par session. Sortie exclusivement agrégée."""

    def __init__(self, role="kiosk", model="motion", threshold=3):
        if role not in ("kiosk", "corridor") or model not in ("motion", "yolo"):
            raise ValueError("Rôle ou moteur inconnu")
        if type(threshold) is not int or threshold < 1:
            raise ValueError("Seuil invalide")
        self.role, self.threshold = role, threshold
        self.lock = Lock()
        self.detector = Motion()
        if model == "yolo":
            try:
                self.detector = Yolo()
            except (cv.error, ValueError, OSError):
                pass
        self.reset()

    @property
    def model(self):
        return "yolo" if isinstance(self.detector, Yolo) else "motion"

    def reset(self):
        with self.lock:
            if self.model == "motion":
                self.detector = Motion()
            self.line = Line()
            self.next_ocr = 0
            self.streak = 0
            self.last = 0

    def jpeg(self, data: bytes, scan=False):
        return self.process(decode_jpeg(data), scan)

    def process(self, frame_bgr, scan=False):
        if (not isinstance(frame_bgr, np.ndarray) or frame_bgr.dtype != np.uint8
                or frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3
                or min(frame_bgr.shape[:2]) < 32):
            raise ValueError("Image BGR invalide")
        with self.lock:
            now = monotonic()
            if now - self.last > 2.5:
                self.line = Line()
                self.streak = 0
            self.last = now
            try:
                centers, count = self.detector.detect(frame_bgr)
            except (cv.error, ValueError, RuntimeError):
                if self.model != "yolo":
                    raise
                self.detector = Motion()
                centers, count = self.detector.detect(frame_bgr)
            entries, exits = self.line.update(centers)
            if self.role == "kiosk" and self.model == "motion":
                count = len(centers)
            self.streak = self.streak + 1 if count else 0
            code = None
            if scan is True and self.role == "kiosk":
                gray = cv.cvtColor(frame_bgr, cv.COLOR_BGR2GRAY)
                enable_ocr = now >= self.next_ocr
                if enable_ocr:
                    self.next_ocr = now + 1
                code, _ = read_ticket(gray, ocr=enable_ocr)
            return {
                "present": self.streak >= 2, "busy": self.role == "corridor" and count >= self.threshold,
                "count": count, "entries": entries, "exits": exits,
                "flight_code": code, "model": self.model,
            }
