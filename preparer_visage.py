"""Installer explicitement YuNet. Le serveur se limite à verify(), hors ligne."""

import os
import sys
import tempfile
from collections import namedtuple
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
NAME = "face_detection_yunet_2023mar.onnx"
URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
    f"{REVISION}/models/face_detection_yunet/{NAME}"
)
DIGEST = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
SIZE = 232_589
DEFAULT = Path(__file__).resolve().parent / "local" / "modeles" / NAME

# Reconnaissance facultative d'une borne à l'autre. Version INT8 de SFace,
# 10 Mo au lieu de 39, pour tenir sur une petite machine.
Model = namedtuple("Model", "path url size digest")
FACE_ID = Model(
    DEFAULT.with_name("face_recognition_sface_2021dec_int8.onnx"),
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
    f"{REVISION}/models/face_recognition_sface/face_recognition_sface_2021dec_int8.onnx",
    9_896_933,
    "2b0e941e6f16cc048c20aee0c8e31f569118f65d702914540f7bfdc14048d78a",
)


def verify(dest=DEFAULT):
    """Contrôler la copie locale, sans jamais appeler le réseau."""
    dest = Path(dest)
    if not dest.is_file():
        raise ValueError("YuNet absent. Lancer python preparer_visage.py.")
    if dest.stat().st_size != SIZE or sha256(dest.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("YuNet local non conforme. Fichier conservé.")
    return dest


def prepare(dest=DEFAULT):
    dest = Path(dest)
    if dest.exists():
        return verify(dest)
    print("Téléchargement de YuNet 2023mar · 233 ko · Shiqi Yu, MIT", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(URL, timeout=45) as stream:
        data = stream.read(SIZE + 1)
    if len(data) != SIZE or sha256(data).hexdigest() != DIGEST:
        raise ValueError("Le fichier reçu ne correspond pas au modèle YuNet attendu.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as directory:
        candidate = Path(directory) / NAME
        candidate.write_bytes(data)
        os.replace(candidate, dest)
    return dest


def prepare_recognition():
    from preparer_yolo import prepare_verified

    prepare()
    return prepare_verified(FACE_ID.path, FACE_ID.url, FACE_ID.size, FACE_ID.digest,
                            "SFace INT8 · Yaoyao Zhong, Apache 2.0")


if __name__ == "__main__":
    print(prepare_recognition() if "--reconnaissance" in sys.argv[1:] else prepare())
