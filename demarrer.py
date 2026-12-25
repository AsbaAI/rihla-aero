"""Amorçage local reproductible. Aucune élévation de privilèges."""

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
MARK = ENV / ".rihla-dependencies"


def main():
    parser = argparse.ArgumentParser(description="NourIA Aéro · démarrage local")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Utiliser les vols fictifs et ignorer les connecteurs externes de la borne.",
    )
    parser.add_argument(
        "--yolo",
        action="store_true",
        help="Charger le fichier ONNX fourni ou télécharger YOLO11n (10,9 Mo) au premier lancement.",
    )
    parser.add_argument(
        "--check", action="store_true", help="Installer puis vérifier les dépendances."
    )
    parser.add_argument(
        "--diagnostic",
        action="store_true",
        help="Vérifier les clips et la vision sans démarrer la borne.",
    )
    parser.add_argument(
        "--accueil", action="store_true",
        help="Préparer la détection frontale locale. Activation par bouton dans le navigateur.",
    )
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        sys.exit("Installez Python 3.12 puis relancez ce fichier.")
    if not PYTHON.is_file():
        print("Création de l’environnement local .venv…", flush=True)
        venv.create(ENV, with_pip=True)
    if not MARK.exists() or MARK.read_bytes() != REQUIREMENTS.read_bytes():
        print("Installation des dépendances du projet dans .venv…", flush=True)
        subprocess.run(
            [
                str(PYTHON),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(REQUIREMENTS),
            ],
            check=True,
            cwd=ROOT,
        )
        MARK.write_bytes(REQUIREMENTS.read_bytes())
    subprocess.run(
        [str(PYTHON), "-c", "from services.main import app; import cv2, zxingcpp"],
        check=True,
        cwd=ROOT,
    )
    if args.check:
        print("NourIA • Dépendances chargées.")
        return
    env = os.environ.copy()
    if args.demo:
        for key in (
            "FIDS_URL",
            "FIDS_TOKEN",
            "LLM_URL",
            "LLM_TOKEN",
            "LLM_MODEL",
            "LLM_MODELS",
            "RTSP_URL",
        ):
            env.pop("RIHLA_" + key, None)
        env["RIHLA_DEMO"] = "1"
        print(
            "Simulation locale • Programme fictif. Aucun système aéroportuaire connecté.",
            flush=True,
        )
    if args.accueil:
        from preparer_visage import prepare as prepare_face

        try:
            prepare_face()
        except (OSError, ValueError) as exc:
            sys.exit(f"Modèle de frontalité indisponible ({type(exc).__name__}).")
    if args.yolo:
        from preparer_yolo import prepare

        try:
            path = (
                Path(env["RIHLA_YOLO_ONNX"]).expanduser().resolve()
                if env.get("RIHLA_YOLO_ONNX")
                else prepare()
            )
            if not path.is_file():
                sys.exit("RIHLA_YOLO_ONNX ne pointe pas vers un fichier.")
        except (ValueError, OSError) as exc:
            sys.exit(
                f"YOLO indisponible ({type(exc).__name__}). Vérifier le modèle local ou relancer sans --yolo."
            )
        env["RIHLA_YOLO_ONNX"] = str(path)
        env["RIHLA_START_YOLO"] = "1"
    if args.diagnostic or args.yolo:
        command = [str(PYTHON), "-B", "verifier_demo.py"]
        if args.yolo:
            command.append("--exiger-yolo")
        status = subprocess.call(command, cwd=ROOT, env=env)
        if status or args.diagnostic:
            sys.exit(status)
    try:
        sys.exit(subprocess.call([str(PYTHON), "-B", "start.py"], cwd=ROOT, env=env))
    except KeyboardInterrupt:
        print("Borne arrêtée.")


if __name__ == "__main__":
    main()
