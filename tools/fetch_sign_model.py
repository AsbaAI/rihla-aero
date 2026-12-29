"""Reproduire les fichiers du moteur local. Aucun téléchargement au démarrage."""
from base64 import b64encode
from hashlib import sha256, sha512
import gzip
from io import BytesIO
from pathlib import Path
import tarfile
from urllib.request import urlopen


VERSION = "0.10.35"
SOURCE = f"https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-{VERSION}.tgz"
INTEGRITY = "HOvadwVRE6JC+45nyYhmnywnr5h/J8KZvOeUNVOG9q/0875pZgItznFB9bRTvLc264YSJqiZ1NsIpCStJw/egg=="
LICENSE = f"https://raw.githubusercontent.com/google-ai-edge/mediapipe/v{VERSION}/LICENSE"
LICENSE_HASH = "8707eef0533987efc5b155d64761eeb6e20793f50b9bd1a68dad1cf4719d0ed8"
MODEL = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
         "gesture_recognizer/float16/1/gesture_recognizer.task")
MODEL_HASH = "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482"
OUT = Path(__file__).resolve().parents[1] / "apps/terminal/vendor/signs"


def load(url, expected, *, npm=False):
    with urlopen(url, timeout=60) as response:
        data = response.read(32 * 1024 * 1024)
    check = b64encode(sha512(data).digest()).decode() if npm else sha256(data).hexdigest()
    if check != expected:
        raise ValueError(f"Empreinte invalide pour {url}")
    return data


def javascript(data):
    # Le navigateur charge les deux modules ES sans source maps.
    data = data.replace(
        b"globalThis.ModuleFactory = ModuleFactory; globalThis.custom_dbg =",
        "// NOURIA: module ES sans écriture de symboles de débogage globaux.\nconst custom_dbg =".encode(),
    )
    return b"\n".join(line.rstrip() for line in data.splitlines()
                      if not line.startswith(b"//# sourceMappingURL")).rstrip() + b"\n"


def main():
    archive = load(SOURCE, INTEGRITY, npm=True)
    with tarfile.open(fileobj=BytesIO(archive), mode="r:gz") as tgz:
        def entry(name):
            return tgz.extractfile(f"package/{name}").read()
        wasm = entry("wasm/vision_wasm_module_internal.wasm")
        assets = {
            "vision.js": javascript(entry("vision_bundle.mjs")),
            "loader.js": javascript(entry("wasm/vision_wasm_module_internal.js")),
            "vision.wasm.gz": gzip.compress(wasm, mtime=0),
            "gesture.task.gz": gzip.compress(load(MODEL, MODEL_HASH), mtime=0),
            "LICENSE": load(LICENSE, LICENSE_HASH),
        }
    OUT.mkdir(exist_ok=True, parents=True)
    for name, data in assets.items():
        (OUT / name).write_bytes(data)
        print(name, len(data), sha256(data).hexdigest())


if __name__ == "__main__":
    main()
