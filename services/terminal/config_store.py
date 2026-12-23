"""Sauvegarde locale atomique des seuls réglages opérateur."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from services.agents.llm import policy

from .schemas import Settings


class ConfigStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self):
        if not self.path.exists():
            return Settings()
        return Settings.model_validate_json(self.path.read_bytes())

    def write(self, settings: Settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = NamedTemporaryFile(dir=self.path.parent, delete=False)
        name = Path(stream.name)
        try:
            with stream:
                stream.write(settings.model_dump_json(indent=2).encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            name.unlink(missing_ok=True)


def restore(lab, root: Path):
    """Le lanceur de démo utilise un profil distinct du poste normal."""
    mode = "demo" if os.getenv("RIHLA_DEMO") == "1" else "site"
    path = os.environ.get("RIHLA_SETTINGS_PATH", str(root / "local" / (mode + ".json")))
    if path == ":memory:":
        lab.store = None
        lab.configure(Settings())
        return
    store = ConfigStore(Path(path))
    settings = store.load()
    # Ne pas activer un moteur externe dont la configuration a disparu.
    available = policy(settings.model_dump())
    if not available.configured:
        settings.llm = False
    if settings.llm_model not in available.models:
        settings.llm_model = None
    if not os.getenv("RIHLA_YOLO_ONNX"):
        settings.model = "motion"
    lab.store = None
    lab.configure(settings)
    lab.store = store
