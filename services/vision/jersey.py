"""Couleurs du buste, sans reconnaissance d'identité ni enregistrement d'image."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from threading import Thread

import cv2 as cv
import numpy as np

from .attention import Attention
from .outfit import fabric_bands


def _colour(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return None
    return tuple(bytes.fromhex(value[1:])[::-1])


def _chroma(bgr):
    """Normaliser l'éclairage. Les gris et les zones surexposées restent inconnus."""
    values = np.asarray(bgr, dtype=np.float32)
    low = values.min(axis=-1)
    high = values.max(axis=-1)
    span = high - low
    ratios = (values - low[..., None]) / np.maximum(span[..., None], 1)
    valid = (high >= 62) & (span >= 38) & (span >= .28 * high)
    return ratios, valid


def _balance(samples):
    """Référence blanche mesurée sur une caméra fixe, jamais estimée sur un visiteur."""
    white = os.getenv("RIHLA_KIT_WHITE_RGB", "").strip()
    if not white:
        return samples
    if not re.fullmatch(r"[0-9]{3},[0-9]{3},[0-9]{3}", white):
        return None
    bgr = np.array([int(n) for n in white.split(",")][::-1], dtype=np.float32)
    if bgr.min() < 140 or bgr.max() > 250 or bgr.max() > 1.5 * bgr.min():
        return None
    return np.clip(samples * (230 / bgr), 0, 255).astype(np.uint8)


def _mask(pixels, ref):
    # Distinguer les blancs et les noirs sans les confondre avec les ombres colorées.
    rgb, saturated = _chroma(pixels)
    target, chromatic = _chroma(ref)
    top = pixels.max(axis=-1)
    span = top - pixels.min(axis=-1)
    if chromatic:
        # Une bande beige ou pastel n’est pas un motif jaune vif.
        contrast = (max(ref) - min(ref)) / max(ref)
        return saturated & (span >= top * contrast * .57) & (np.linalg.norm(rgb - target, axis=-1) < .29)
    if max(ref) > 190 and max(ref) - min(ref) < 42:
        return (top >= 168) & (span < 38)
    if max(ref) < 59:
        return (top < 59) & (top > 10) & (span < 22)
    return np.zeros(top.shape, dtype=bool)


def _compare_kits(samples, colours, accents):
    """Deux bandes cohérentes et un détail de tissu, sans jamais départager une égalité."""
    primary = [_mask(samples, ref) for ref in colours]
    candidates = []
    for i, side in enumerate(("team", "opponent")):
        main = primary[i]
        if not accents[i]:
            # Une tenue unie ne départage pas deux dominantes semblables.
            if main.mean(axis=(1, 2)).min() >= .72 and primary[1-i].mean() < .25:
                candidates.append(side)
            continue
        ref = _colour(accents[i])
        if ref is None:
            return None
        detail = _mask(samples, ref) & ~main
        if (main.mean(axis=(1, 2)).min() < .32 or main.mean() < .47
                or (main | detail).mean(axis=(1, 2)).min() < .78 or detail.mean() < .035):
            continue
        # Ignorer les pixels isolés produits par le bruit JPEG.
        if not any(cv.connectedComponentsWithStats(mask.astype("uint8"))[2][1:, cv.CC_STAT_AREA].max(
                initial=0) >= 18 for mask in detail):
            continue
        candidates.append(side)
    return candidates[0] if len(candidates) == 1 else None


def jersey_side(frame_bgr, face_box, match):
    """Après validation par Attention, renvoyer team, opponent ou None."""
    if not isinstance(match, dict):
        if match is None:
            return None
        match = {key: getattr(match, key, None) for key in (
            "jersey", "team_color", "opponent_color", "team_accent", "opponent_accent"
        )}
    if match.get("jersey") is not True:
        return None
    colours = [_colour(match.get(k)) for k in ("team_color", "opponent_color")]
    if None in colours:
        return None
    accents = [match.get(k) for k in ("team_accent", "opponent_accent")]
    if any(accents):
        bands = fabric_bands(frame_bgr, face_box)
        if bands is None:
            return None
        samples = np.stack([cv.resize(b, (40, 12), interpolation=cv.INTER_AREA) for b in bands])
        balanced = _balance(samples)
        return _compare_kits(balanced, colours, accents) if balanced is not None else None
    refs, usable = _chroma(colours)
    if not usable.any() or np.linalg.norm(refs[0] - refs[1]) < .50:
        return None
    bands = fabric_bands(frame_bgr, face_box)
    if bands is None:
        return None
    # Les deux bandes doivent indépendamment désigner le même camp.
    results = []
    for band in bands:
        sample = cv.resize(band, (24, 12), interpolation=cv.INTER_NEAREST)
        ratios, valid = _chroma(sample)
        a, b = [np.linalg.norm(ratios - ref, axis=-1) for ref in refs]
        if usable[0] and np.mean(valid & (a < .32) & (a + .25 < b)) >= .72:
            results.append("team")
        elif usable[1] and np.mean(valid & (b < .32) & (b + .25 < a)) >= .72:
            results.append("opponent")
        else:
            return None
    return results[0] if results[0] == results[1] else None


class JerseyObservation:
    """Durée de vie limitée à une présence et une version du match."""

    def __init__(self, colours):
        self.colours = colours
        self.tracker = None
        self.side = None
        self.count = 0
        self.since = 0.

    def observe(self, frame, at):
        if self.tracker is None:
            self.tracker = Attention()
        observation = self.tracker.observe(frame, now=at)
        return self.compare(frame, self.tracker.face_box, observation, at)

    def compare(self, frame, box, observation, at):
        """Réutiliser la frontalité déjà mesurée dans le mode navigateur."""
        if observation["state"] not in ("waiting", "ready"):
            self.side = None
            self.count = 0
            return None
        side = jersey_side(frame, box, self.colours)
        if not side or self.side != side:
            self.side = side
            self.since = at
            self.count = 0
        if not side:
            return None
        self.count += 1
        if observation["ready"] and self.count >= 3 and at >= self.since + .6:
            return side
        return None


class JerseyWorker:
    """Pilote dédié. Une seule image en traitement et aucune file en attente."""

    def __init__(self):
        self.request = self.active = self.failed = None
        self.observation = self.pending = self.last = None
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="RIHLA-maillot")
        self.next_frame = 0.

    def listen(self, fd=0):
        # Lire les couleurs et la génération sur un canal privé du processus.
        # Aucune caméra de navigateur ou de couloir ne reçoit ces paramètres.
        def receive():
            try:
                with os.fdopen(os.dup(fd), "rb") as commands:
                    for message in commands:
                        self.request = json.loads(message)
            except (OSError, ValueError):
                pass
            finally:
                self.request = None
        listener = Thread(target=receive, name="RIHLA-match", daemon=True)
        listener.start()
        return listener

    def sample(self, frame, present, at):
        request = self.request if present else None
        if request != self.active:
            self.active = request
            self.last = self.observation = None
            self.next_frame = 0.
        # Ne jamais attendre la fin d'une inférence sur la boucle caméra.
        if self.pending and self.pending.done():
            if self.owner is self.observation:
                try:
                    side = self.pending.result()
                except Exception:
                    # YuNet absent ou en erreur. Désactiver jusqu'au prochain match.
                    self.failed = request
                    self.last = self.pending = self.owner = self.observation = None
                    return None
                self.last = (self.sent, side) if side else None
            self.pending = self.owner = None
        if not request or request == self.failed:
            return None

        if self.pending is None and at >= self.next_frame:
            if self.observation is None:
                self.observation = JerseyObservation(request)
            self.owner = self.observation
            self.sent = at
            self.next_frame = at + .15
            self.pending = self.pool.submit(self.observation.observe, frame, at)
        if self.last and 0 <= at - self.last[0] < Attention.MAX_GAP:
            return {"generation": request["generation"], "side": self.last[1],
                    "observed": self.last[0]}
        return None

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
