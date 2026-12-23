"""Essai local, ponctuel et volontaire de tranche apparente, hors borne."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from urllib.request import urlopen

import cv2 as cv
import numpy as np

from services.vision.attention import Attention

MODEL = Path(__file__).resolve().parent / "local" / "modeles" / "age_googlenet.onnx"
URL = "https://huggingface.co/onnxmodelzoo/age_googlenet/resolve/0965ebb/age_googlenet.onnx"
SIZE = 23_960_165
DIGEST = "fa2a3228e425056aa2b080b3afd3cf607327c86616e952602ed67b5fc16ab356"
BANDS = ("0–2", "4–6", "8–12", "15–20", "25–32", "38–43", "48–53", "60–100")


def _verified(stream):
    data = stream.read(SIZE + 1)
    if len(data) != SIZE or sha256(data).hexdigest() != DIGEST:
        raise ValueError("Modèle d’âge incorrect. Vérifiez sa taille et son SHA-256.")
    return data


def prepare_age():
    if MODEL.exists():
        with MODEL.open("rb") as stream:
            _verified(stream)
        return
    with urlopen(URL, timeout=45) as stream:
        data = _verified(stream)
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=MODEL.parent, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.close()
            path.replace(MODEL)
        finally:
            path.unlink(missing_ok=True)


def _load():
    if not MODEL.is_file():
        raise RuntimeError("Modèles absents. Lancez d’abord essai_age.py --preparer.")
    with MODEL.open("rb") as stream:
        data = _verified(stream)
    return cv.dnn.readNetFromONNX(np.frombuffer(data, np.uint8))


def _estimate(net, frame, box):
    x, y, w, h = map(int, box)
    if (
        min(w, h) < 64
        or min(x, y) < 0
        or x + w > frame.shape[1]
        or y + h > frame.shape[0]
    ):
        return None
    # Ordre RGB du script ageClassifier de référence. Voir docs/age.md.
    blob = cv.dnn.blobFromImage(
        frame[y : y + h, x : x + w], size=(224, 224), mean=(104, 117, 123), swapRB=True
    )
    try:
        net.setInput(blob)
        scores = net.forward()
        try:
            if (
                scores.shape != (1, 8)
                or not np.isfinite(scores).all()
                or np.min(scores) < 0
                or not np.isclose(scores.sum(), 1.0, atol=1e-4)
                or scores.max() < 0.60
            ):
                return None
            return BANDS[int(scores.argmax())]
        finally:
            scores.fill(0)
    finally:
        blob.fill(0)


def suggest_comfort(frame, box):
    """Essai volontaire. Ne renvoyer ni tranche ni score au navigateur."""
    try:
        return _estimate(_load(), frame, box) == BANDS[-1]
    except (ValueError, OSError, RuntimeError, cv.error):
        return False


def run(index):
    cv.ocl.setUseOpenCL(False)
    net = _load()
    attention = Attention()
    camera = cv.VideoCapture(index)
    try:
        if not camera.isOpened():
            raise RuntimeError(
                "Caméra indisponible. Vérifiez les autorisations et son index."
            )
        print(
            "Restez seul, immobile et face à la caméra pendant 4 secondes. Ctrl+C pour arrêter.",
            flush=True,
        )
        deadline = monotonic() + 30
        while monotonic() < deadline:
            ok, frame = camera.read()
            if not ok or frame is None:
                raise RuntimeError("Lecture de la caméra impossible.")
            try:
                if monotonic() >= deadline:
                    break
                state = attention.observe(frame)
                if (
                    state["ready"]
                    and state["elapsed_ms"] >= 4000
                    and attention.face_box is not None
                ):
                    return _estimate(net, frame, attention.face_box)
            finally:
                frame.fill(0)
        raise RuntimeError(
            "Délai écoulé. Aucun visage unique et stable pendant 4 secondes."
        )
    finally:
        camera.release()
        del attention, net


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--preparer",
        action="store_true",
        help="Préparer les deux modèles avant l’essai.",
    )
    mode.add_argument(
        "--camera", type=int, metavar="N", help="Index local de votre webcam."
    )
    parser.add_argument(
        "--volontaire",
        action="store_true",
        help="Je suis adulte, seul et volontaire pour cet essai sur moi-même.",
    )
    args = parser.parse_args(argv)
    if args.preparer and args.volontaire:
        parser.error("--volontaire concerne uniquement l’essai caméra.")
    if args.camera is not None and (not 0 <= args.camera <= 99 or not args.volontaire):
        parser.error(
            "Utilisez un index de 0 à 99 et confirmez avec --volontaire si vous êtes adulte et seul."
        )
    try:
        if args.preparer:
            from preparer_visage import prepare

            prepare()
            prepare_age()
            print("Modèles vérifiés. L’essai peut se faire hors ligne.")
            return 0
        band = run(args.camera)
        if band is None:
            print("Estimation indéterminée.")
        else:
            print(f"Tranche apparente expérimentale et incertaine : {band} ans.")
        return 0
    except KeyboardInterrupt:
        print("Essai interrompu.")
        return 130
    except (cv.error, OSError, RuntimeError, ValueError) as exc:
        print(f"Essai impossible : {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
