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


def allowed(method, path, interactive=False):
    if interactive:
        if method == "POST" and path in {
            "/v2/vision/frame", "/v2/vision/reset", "/v2/transcribe",
        }:
            return True
        if method in {"GET", "HEAD"} and re.fullmatch(r"/v2/ticket/RX10[123]\.png", path):
            return True
    if method == "POST":
        return path in _WRITE
    if method not in {"GET", "HEAD"}:
        return False
    if path.startswith("/v2/films/"):
        return path.removeprefix("/v2/films/") in BY_NAME
    return path in _READ or bool(_ASSET.fullmatch(path))


def configure(lab, interactive=False):
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
    if interactive:
        # Le proxy privé valide son hôte et transmet la requête à localhost.
        if host:
            raise RuntimeError("Démo interactive réservée au serveur privé")
    elif not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", host):
        raise RuntimeError("Démo web : nom d’hôte Render absent ou invalide")
    for key in (
        "RIHLA_ADMIN_TOKEN", "RIHLA_MERCHANT_TOKEN", "RIHLA_USB_KIOSK", "RIHLA_RTSP_URL",
        "RIHLA_FIDS_URL", "RIHLA_FIDS_TOKEN", "RIHLA_LLM_URL", "RIHLA_LLM_TOKEN",
    ):
        if os.getenv(key):
            raise RuntimeError(f"Démo web : retirer la variable {key}")
    lab.store = None
    lab.configure(Settings(
        vision=interactive, scan=interactive, gestures=False, llm=False,
        model="yolo" if interactive and os.getenv("RIHLA_YOLO_ONNX") else "motion",
        active_fps=2 if interactive else 8,
    ))
    return ([host] if host else []) + ["127.0.0.1", "localhost"]
