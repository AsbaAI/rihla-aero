"""Vérifier la démo de vision locale sans lancer la borne ni contacter ses API."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from functools import partial
from importlib import metadata
from pathlib import Path
from threading import Event

ROOT = Path(__file__).resolve().parent
CLIPS = ROOT / "fixtures" / "videos"


def dependencies():
    """Lire uniquement les versions installées dans l'interpréteur courant."""
    missing = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        pin = line.split("#", 1)[0].strip()
        if not pin:
            continue
        name, expected = pin.split("==")
        try:
            if metadata.version(name) == expected:
                continue
        except metadata.PackageNotFoundError:
            pass
        missing.append(name)
    return missing


def replay(number):
    """Décoder les huit secondes fictives et soumettre deux images par seconde."""
    import cv2 as cv

    from services.vision import Engine

    path = CLIPS / f"{number}.mp4"
    if not path.is_file():
        return False
    video = cv.VideoCapture(str(path))
    try:
        if not video.isOpened() or abs(video.get(cv.CAP_PROP_FPS) - 24) > 0.1:
            return False
        engine = Engine("corridor" if number == "03" else "kiosk")
        samples = []
        for i in range(192):
            if not video.grab():
                return False
            if i % 12:
                continue
            ok, frame = video.retrieve()
            if not ok:
                return False
            ok, jpeg = cv.imencode(".jpg", cv.resize(frame, (640, 360)))
            if not ok:
                return False
            scan = number == "02" and 72 <= i <= 120
            samples.append(engine.jpeg(jpeg.tobytes(), scan=scan))
    finally:
        video.release()
    if number == "02":
        return {s["flight_code"] for s in samples} == {None, "RX102"}
    flag = "busy" if number == "03" else "present"
    return (
        not samples[0][flag]
        and any(s[flag] for s in samples)
        and not samples[-1][flag]
        and all(s["flight_code"] is None for s in samples)
    )


def ocr():
    import cv2 as cv
    import numpy as np

    from services.vision.ticket import read_ticket

    if not shutil.which("tesseract"):
        return False
    image = np.full((220, 720), 255, np.uint8)
    cv.putText(
        image, "VOL RX103", (40, 132), cv.FONT_HERSHEY_SIMPLEX, 3, 0, 5, cv.LINE_AA
    )
    return read_ticket(image, ocr=True) == ("RX103", "ocr")


def yolo_inference():
    """Rejeter un repli silencieux et vérifier les scènes positives du laboratoire."""
    import cv2 as cv
    import numpy as np

    from services.vision import Engine

    engine = Engine(role="corridor", model="yolo")
    empty = engine.process(np.zeros((360, 640, 3), np.uint8))
    if empty["model"] != "yolo" or empty["count"]:
        return False
    for number, minimum in (("01", 1), ("03", 3)):
        video = cv.VideoCapture(str(CLIPS / f"{number}.mp4"))
        try:
            if not video.set(cv.CAP_PROP_POS_FRAMES, 96):
                return False
            ok, frame = video.read()
            if not ok:
                return False
            event = engine.process(frame)
            if event["model"] != "yolo" or event["count"] < minimum:
                return False
        finally:
            video.release()
    return True


def yolo():
    # Isoler le pilote natif, son délai et ses traces. Aucun chemin affiché.
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from verifier_demo import yolo_inference; raise SystemExit(0 if yolo_inference() else 1)",
        ],
        cwd=ROOT,
        check=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    return proc.returncode == 0


def camera(source):
    """La source est un type de périphérique. Le pilote lit sa configuration locale."""
    from services.vision import Capture, Engine

    received = Event()
    capture = Capture(source, Engine(), lambda _: received.set())
    try:
        capture.start()
        return received.wait(timeout=8)
    finally:
        capture.stop()


def diagnose(require_yolo=False, source=None):
    checks = []

    def add(name, status, message):
        checks.append({"id": name, "status": status, "message": message})

    def probe(name, fn, success, failure, *, optional=False):
        try:
            ok = fn()
        except (
            ImportError,
            OSError,
            RuntimeError,
            ValueError,
            cv.error,
            subprocess.SubprocessError,
        ):
            # Une erreur de pilote peut contenir l'adresse d'un flux privé.
            ok = False
        add(
            name,
            "ok" if ok else ("warning" if optional else "error"),
            success if ok else failure,
        )

    python = sys.version_info >= (3, 12)
    add(
        "python",
        "ok" if python else "error",
        f"Python {sys.version.split()[0]} (3.12 ou supérieur requis)",
    )
    try:
        missing = dependencies()
    except (OSError, ValueError):
        missing = ["requirements.txt"]
    if missing:
        add(
            "dependencies",
            "error",
            "Dépendances à vérifier dans cet environnement • " + ", ".join(missing),
        )
    else:
        add("dependencies", "ok", "Versions conformes à requirements.txt")
    try:
        import cv2 as cv

        from services.vision import Engine

        Engine()
    except (ImportError, OSError, RuntimeError, AttributeError):
        add("opencv", "error", "Impossible de charger OpenCV ou le module de vision.")
        return {"ready": False, "checks": checks}
    add("opencv", "ok", f"OpenCV {cv.__version__} • moteur de mouvement local")
    from preparer_visage import DEFAULT as face_model

    if face_model.is_file():

        def blank_face():
            import numpy as np

            from services.vision.attention import Attention

            return (
                Attention().observe(np.zeros((360, 640, 3), np.uint8))["state"]
                == "absent"
            )

        probe(
            "attention",
            blank_face,
            "YuNet • modèle vérifié et image vide sans déclenchement.",
            "YuNet • chargement ou inférence impossible.",
        )
    else:
        add("attention", "skipped", "Pour préparer YuNet, relancez avec --accueil.")
    try:
        from services.terminal.guidance import inventory

        films = inventory()
        ready_films = sum(bool(f["video"]) for f in films)
        add(
            "guidance",
            "ok" if films and ready_films == len(films) else "warning",
            f"Guidage • {ready_films}/{len(films)} films disponibles. Plan en cas d’indisponibilité.",
        )
    except (ImportError, OSError, RuntimeError, ValueError, cv.error):
        add("guidance", "warning", "Vérifier les fichiers du catalogue de guidage.")
    for number, target in (
        ("01", "présence puis départ"),
        ("02", "billet fictif RX102"),
        ("03", "affluence puis retour au calme"),
    ):
        probe(
            "clip_" + number,
            partial(replay, number),
            f"Clip {number} • {target}",
            f"Clip {number} illisible ou résultat inattendu ({target}).",
        )
    probe(
        "ocr",
        ocr,
        "Tesseract • lecture du texte fictif RX103",
        "OCR facultatif indisponible. Vérifier Tesseract et la langue eng.",
        optional=True,
    )
    if os.getenv("RIHLA_YOLO_ONNX"):
        probe(
            "yolo",
            yolo,
            "YOLO • inférences ONNX sur mire et images des clips 01 et 03 sans repli. Précision non évaluée.",
            "YOLO • repli, erreur ou détection insuffisante sur les clips. Vérifier le modèle ONNX.",
        )
    else:
        add(
            "yolo",
            "error" if require_yolo else "skipped",
            "YOLO non testé. Définir RIHLA_YOLO_ONNX pour tester un modèle local.",
        )
    if source:
        probe(
            "camera",
            partial(camera, source),
            f"Caméra {source.upper()} • image reçue, capture arrêtée.",
            f"Caméra {source.upper()} indisponible. Vérifier la configuration et l’accès.",
        )
    else:
        add("camera", "skipped", "Aucun accès caméra demandé.")
    return {
        "ready": not any(item["status"] == "error" for item in checks),
        "checks": checks,
    }


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(
            2,
            "Arguments invalides. Consultez --help. Pour la caméra, fournir seulement usb ou rtsp.\n",
        )


def main(argv=None):
    parser = Parser(description=__doc__, add_help=False, allow_abbrev=False)
    parser.add_argument("-h", "--help", action="help", help="Afficher cette aide.")
    parser.add_argument("--json", action="store_true", help="Produire un bilan JSON.")
    parser.add_argument(
        "--exiger-yolo",
        action="store_true",
        help="Échouer si le modèle ONNX est absent.",
    )
    parser.add_argument(
        "--camera",
        choices=("usb", "rtsp"),
        help="Tester brièvement la caméra configurée. Aucun accès par défaut.",
    )
    args = parser.parse_args(argv)
    result = diagnose(args.exiger_yolo, args.camera)
    if args.json:
        print(json.dumps(result))
    else:
        labels = {
            "ok": "OK",
            "error": "ÉCHEC",
            "skipped": "NON TESTÉ",
            "warning": "OPTION",
        }
        for check in result["checks"]:
            print(f"[{labels[check['status']]}] {check['message']}")
        print(
            "Contrôles de vision demandés réussis."
            if result["ready"]
            else "Contrôles de vision incomplets ou en échec."
        )
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
