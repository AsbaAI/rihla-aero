"""Catalogue local de films. Un film décrit une seule suite ordonnée de tronçons."""

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import NamedTuple

from services.core.app import ROOT, DEMO
from .navigation import ORIGINS, EXTRA, GALLERY

BUNDLED = ROOT / "fixtures" / "guidage"
LOCAL = ROOT / "local" / "guidage"
GRAPH = {e["id"]: e for e in DEMO["edges"] + EXTRA + GALLERY}
VERSION = "terminal-demo-v2"


class Film(NamedTuple):
    name: str
    kiosk: str
    destination: str
    edges: tuple[str, ...]


def read_catalog(file: Path):
    data = json.loads(file.read_text(encoding="utf-8"))
    if data["graph_version"] != VERSION:
        raise ValueError("Version du plan incompatible")
    index = {}
    names = set()
    for row in data["routes"]:
        name = row["filename"]
        key = row["kiosk"], row["destination"], tuple(row["edge_ids"])
        kiosk, dest, edges = key
        if (
            not re.fullmatch(r"b0[123]-[a-z0-9-]+\.mp4", name)
            or not name.startswith(kiosk.lower() + "-")
            or name in names
            or key in index
        ):
            raise ValueError("Nom de film ou parcours ambigu")
        node = ORIGINS[kiosk]
        for edge in edges:
            if GRAPH[edge]["origin"] != node:
                raise ValueError("Parcours discontinu")
            node = GRAPH[edge]["destination"]
        if not edges or node != dest:
            raise ValueError("Arrivée incorrecte")
        names.add(name)
        index[key] = Film(name, *key)
    return index


def catalog():
    try:
        return read_catalog(BUNDLED / "catalogue.json")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}  # Un catalogue en erreur ne doit pas bloquer la carte.


FILMS = catalog()
BY_NAME = {film.name: film for film in FILMS.values()}


@lru_cache(maxsize=100)
def probe(path: Path, size: int, modified_ns: int):
    # Taille et date font partie de la clé pour tenir compte d’un remplacement local.
    if size < 32 or size > 40 * 1024 * 1024:
        return None
    import cv2 as cv
    import math

    try:
        cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG)
        try:
            fps = cap.get(cv.CAP_PROP_FPS)
            seconds = cap.get(cv.CAP_PROP_FRAME_COUNT) / fps if fps > 0 else 0
            codec = int(cap.get(cv.CAP_PROP_FOURCC)).to_bytes(4, "little").lower()
            if not (
                math.isfinite(seconds)
                and 7 <= seconds <= 45
                and codec in (b"avc1", b"h264")
            ):
                return None
            ok, frame = cap.read()
            if ok and frame.shape[1] > frame.shape[0]:
                return round(seconds, 2)
        finally:
            cap.release()
    except (cv.error, ValueError, OverflowError, OSError):
        pass
    return None


def media(film, *, bundled_only=False):
    if film is None:
        return None
    try:
        override = LOCAL / film.name
        path = override if not bundled_only and override.exists() else BUNDLED / film.name
        if path.is_symlink() or not path.is_file():
            return None
        info = path.stat()
        seconds = probe(path, info.st_size, info.st_mtime_ns)
        if seconds:
            return path, {
                "url": "/v2/films/" + film.name,
                "duration_s": seconds,
                "source": "local" if path == override else "simulation",
            }
    except OSError:
        pass
    return None


def select_film(kiosk, result, *, bundled_only=False):
    if result.get("decision") != "GUIDE" or result.get("graph_version") != VERSION:
        return None
    p = result["payload"]
    key = kiosk, p["gate_id"], tuple(p["edge_ids"])
    selected = media(FILMS.get(key), bundled_only=bundled_only)
    return selected[1] if selected else None


def inventory():
    rows = []
    for film in FILMS.values():
        item = media(film)
        rows.append(
            dict(
                filename=film.name,
                kiosk=film.kiosk,
                destination=film.destination,
                edges=film.edges,
                video=item[1] if item else None,
            )
        )
    return rows
