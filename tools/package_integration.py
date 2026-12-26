"""Créer un kit de recette limité aux ressources nécessaires, puis le tester hors du dépôt."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.integration import PUBLIC

FILES = [
    "services/__init__.py", "services/integration.py",
    "services/core/__init__.py", "services/core/routing.py",
    "services/terminal/__init__.py", "services/terminal/site.py",
    *(f"services/agents/{name}.py" for name in (
        "__init__", "catalog", "airport_faq", "live", "router", "service_phrases", "scope", "courtesy", "network", "llm", "feed"
    )),
    "requirements-integration.txt", "examples/site-integration.json", "docs/integration.md",
    "apps/terminal/fonts/manrope.LICENSE", "apps/terminal/fonts/noto-kufi-arabic.LICENSE",
    *(path.relative_to(ROOT).as_posix() for path in PUBLIC.values()),
]


def build(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        archive = Path(folder) / "kit.zip"
        with ZipFile(archive, "w") as package:
            for name in sorted(FILES):
                file = ROOT / name
                if file.resolve() != file:
                    raise ValueError(f"Lien symbolique refusé pour {name}")
                info = ZipInfo(name)
                info.external_attr = 0o100644 << 16
                package.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED)
        unpacked = Path(folder) / "kit"
        with ZipFile(archive) as package:
            package.extractall(unpacked)
        env = {key: os.environ[key] for key in ("PATH","SYSTEMROOT","LANG") if key in os.environ}
        env.update(NOURIA_MODE="integration", NOURIA_KIOSK_ID="B01",
                   NOURIA_SITE_FILE=str(unpacked.resolve() / "examples/site-integration.json"))
        for option in ("--check", "--probe"):
            subprocess.run([sys.executable,"-B","-m","services.integration",option], cwd=unpacked,
                           env=env, check=True, timeout=30)
        archive.replace(destination)
    print(f"Kit contrôlé · {destination} · {destination.stat().st_size} octets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", default=Path("dist/NOURIA-integration.zip"))
    args = parser.parse_args()
    if args.destination.suffix != ".zip":
        parser.error("Un fichier .zip est attendu")
    build(args.destination)
