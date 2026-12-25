"""Sauvegarde optionnelle des reprises consenties d'un seul serveur, hors répertoire Web."""

import hmac
import json
import os
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import HTTPException


class HandoffStore:
    def __init__(self, path):
        self.path = Path(path)
        self.secret = os.getenv("NOURIA_HANDOFF_KEY", "").encode()
        root = Path(__file__).resolve().parents[2]
        if (len(self.secret) < 32 or not self.path.is_absolute() or self.path.is_symlink()
                or any(self.path.resolve().is_relative_to(root / d) for d in ("apps", "docs", "fixtures"))):
            raise RuntimeError("Configurer une base de reprise privée et une clé de 32 octets au minimum")
        self.path.touch(mode=0o600, exist_ok=True)
        if self.path.stat().st_mode & 0o077:
            raise RuntimeError("La base de reprise doit être privée (0600)")
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS journeys (digest TEXT PRIMARY KEY, payload TEXT)")

    def digest(self, value):
        return hmac.digest(self.secret, value.encode(), "sha256").hex()

    @contextmanager
    def transaction(self):
        try:
            with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
                db.execute("PRAGMA secure_delete=ON")
                yield db
        except sqlite3.Error:
            raise HTTPException(503, "JOURNEY_STORE_UNAVAILABLE") from None

    def load(self, record):
        passes = {}
        with self.transaction() as db:
            for key, raw in db.execute("SELECT digest, payload FROM journeys").fetchall():
                data = json.loads(raw)
                remaining = data["until"] - time.time()
                if not 0 < remaining <= 3600:
                    db.execute("DELETE FROM journeys WHERE digest=?", (key,))
                    continue
                data["nodes"] = tuple(data["nodes"])
                passes[key] = (time.monotonic() + remaining, record(**data))
        return passes

    def replace(self, previous, key=None, saved=None):
        with self.transaction() as db:
            if previous:
                db.execute("DELETE FROM journeys WHERE digest=?", (previous,))
            if saved and saved.remember and saved.qr_key:
                # Un indice de tenue ne vit qu'en mémoire, même avec l'option activée.
                raw = json.dumps({**asdict(saved), "colors": None})
                db.execute("INSERT INTO journeys VALUES (?, ?)", (key, raw))

    def clear(self):
        with self.transaction() as db:
            db.execute("DELETE FROM journeys")
