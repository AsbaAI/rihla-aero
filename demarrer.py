"""Amorçage local reproductible. Aucune élévation de privilèges."""
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
MARK = ENV / ".rihla-dependencies"


def main():
    if sys.version_info < (3, 12):
        sys.exit("Installez Python 3.12 puis relancez ce fichier.")
    if not PYTHON.is_file():
        print("Création de l’environnement local .venv…", flush=True)
        venv.create(ENV, with_pip=True)
    if not MARK.exists() or MARK.read_bytes() != REQUIREMENTS.read_bytes():
        print("Installation des dépendances du projet dans .venv…", flush=True)
        subprocess.run([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(REQUIREMENTS)], check=True, cwd=ROOT)
        MARK.write_bytes(REQUIREMENTS.read_bytes())
    subprocess.run([str(PYTHON), "-c", "from services.main import app; import cv2, mcp, zxingcpp"],
                   check=True, cwd=ROOT)
    if "--check" in sys.argv[1:]:
        print("RIHLA • Dépendances chargées.")
        return
    try:
        sys.exit(subprocess.call([str(PYTHON), "-B", "start.py"], cwd=ROOT))
    except KeyboardInterrupt:
        print("Borne arrêtée.")


if __name__ == "__main__":
    main()
