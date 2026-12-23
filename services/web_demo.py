"""Profil public de démonstration, isolé des interfaces du laboratoire."""

import os
import re

from .terminal.guidance import BY_NAME
from .terminal.schemas import Settings


_READ = {"/", "/index.html", "/health", "/v2/status", "/tour/tour.js", "/tour/avatar.svg", "/vendor/three.js"}
_WRITE = {"/v2/" + name for name in ("session", "end", "ask", "route", "route-qr", "coupon")}
_ASSET = re.compile(
    r"/(?:[a-z0-9-]+\.(?:js|css|svg)|fonts/[a-z-]+\.woff2|voice/[a-zA-Z-]+\.mp3)"
)


def allowed(method, path):
    if method == "POST":
        return path in _WRITE
    if method not in {"GET", "HEAD"}:
        return False
    if path.startswith("/v2/films/"):
        return path.removeprefix("/v2/films/") in BY_NAME
    return path in _READ or bool(_ASSET.fullmatch(path))


def configure(lab):
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", host):
        raise RuntimeError("Démo web : nom d’hôte Render absent ou invalide")
    for key in (
        "RIHLA_ADMIN_TOKEN", "RIHLA_MERCHANT_TOKEN", "RIHLA_USB_KIOSK", "RIHLA_RTSP_URL",
        "RIHLA_FIDS_URL", "RIHLA_FIDS_TOKEN", "RIHLA_LLM_URL", "RIHLA_LLM_TOKEN",
    ):
        if os.getenv(key):
            raise RuntimeError(f"Démo web : retirer la variable {key}")
    lab.store = None
    lab.configure(Settings(vision=False, scan=False, gestures=False, llm=False))
    return [host, "127.0.0.1", "localhost"]
