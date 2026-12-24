"""Téléchargement explicite du modèle de démonstration, indépendant du serveur."""

from hashlib import sha256
from pathlib import Path
import os
import tempfile
from urllib.request import urlopen

URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.onnx"
DIGEST = "634279b40c07c6391472c51ad45b81ebc48706a9a1fe72dd3396322acd0c053b"
SIZE = 10_930_182
DEFAULT = Path(__file__).resolve().parent / "local" / "modeles" / "yolo11n.onnx"


def prepare(dest=DEFAULT):
    return prepare_verified(dest, URL, SIZE, DIGEST, "YOLO11n ONNX · Ultralytics AGPL-3.0")


def prepare_verified(dest, url, size, digest, label):
    """Vérifier aussi le cache de compilation, avant toute utilisation du modèle."""
    if dest.exists():
        if (
            dest.stat().st_size != size
            or sha256(dest.read_bytes()).hexdigest() != digest
        ):
            raise ValueError(
                "Modèle local différent du modèle de référence. Fichier conservé."
            )
        return dest
    print(f"Téléchargement unique de {label}", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(url, timeout=120) as stream:
        data = stream.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError("Le fichier reçu ne correspond pas au modèle attendu.")
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        name = Path(tmp.name)
        tmp.write(data)
    try:
        os.replace(name, dest)
    finally:
        name.unlink(missing_ok=True)
    return dest


if __name__ == "__main__":
    print(prepare())
