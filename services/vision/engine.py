"""Traitement d'une source à la fois, en mémoire locale."""
from io import BytesIO
import os
from time import monotonic
from threading import Lock

import cv2 as cv
import numpy as np
from PIL import Image

from .detection import Line, Motion, Yolo
from .ticket import read_ticket

MAX_JPEG = 2 * 1024 * 1024
_render_detector = None
_render_lock = Lock()


def _load_yolo():
    # Render Free dispose de 512 Mo. Partager uniquement le réseau, jamais
    # l'historique de présence, les compteurs ou le suivi des passages.
    if os.getenv("RIHLA_RENDER_PRIVATE") != "1":
        return Yolo()
    global _render_detector
    with _render_lock:
        if _render_detector is None:
            _render_detector = Yolo()
        return _render_detector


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
        # Ne charger le réseau qu'à la première demande de comptage.
        self._detector = None if model == "yolo" else Motion()
        self.reset()

    @property
    def detector(self):
        if self._detector is None:
            try:
                self._detector = _load_yolo()
            except (cv.error, ValueError, OSError):
                self._detector = Motion()
        return self._detector

    @property
    def model(self):
        return "yolo" if isinstance(self.detector, Yolo) else "motion"

    def reset(self):
        with self.lock:
            if isinstance(self._detector, Motion):
                self._detector = Motion()
            self.line = Line()
            self.next_ocr = 0
            self.ocr_candidate = None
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
            if scan is True and self.role == "kiosk":
                # Les images du billet ne participent ni au comptage ni à la
                # calibration de la scène. Rompre aussi le suivi précédent.
                self.line = Line()
                self.streak = 0
                gray = cv.cvtColor(frame_bgr, cv.COLOR_BGR2GRAY)
                enable_ocr = now >= self.next_ocr
                if enable_ocr:
                    self.next_ocr = now + 1
                code, method = read_ticket(gray, ocr=enable_ocr)
                # Une trame de transition peut ressembler à un numéro de vol.
                # Deux lectures OCR concordantes sont requises. Un vrai code
                # optique reste immédiatement prioritaire, y compris un ticket.
                if method == "ocr" and code:
                    prior = self.ocr_candidate
                    self.ocr_candidate = (code, now)
                    if not prior or prior[0] != code or now - prior[1] > 3:
                        code = None
                elif enable_ocr or method:
                    self.ocr_candidate = None
                return {
                    "present": False, "busy": False, "count": 0, "entries": 0,
                    "exits": 0, "model": "ticket",
                    "flight_code": None if method == "match" else code,
                    **({"match_id": code} if method == "match" else {}),
                }
            self.ocr_candidate = None
            if now - self.last > 2.5:
                self.line = Line()
                self.streak = 0
            self.last = now
            try:
                centers, count = self.detector.detect(frame_bgr)
            except (cv.error, ValueError, RuntimeError):
                if self.model != "yolo":
                    raise
                self._detector = Motion()
                centers, count = self.detector.detect(frame_bgr)
            entries, exits = self.line.update(centers)
            if self.role == "kiosk" and self.model == "motion":
                count = len(centers)
            self.streak = self.streak + 1 if count else 0
            return {
                "present": self.streak >= 2, "busy": self.role == "corridor" and count >= self.threshold,
                "count": count, "entries": entries, "exits": exits,
                "flight_code": None, "model": self.model,
            }
