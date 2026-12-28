"""Profils de démonstration isolés des interfaces du laboratoire."""

from base64 import b64encode
import os
import re
import secrets

from fastapi.responses import JSONResponse

from .agents import dialogue, live
from .agents.llm import policy
from .terminal import speech
from .terminal.guidance import BY_NAME
from .terminal.schemas import Settings


_READ = {"/", "/index.html", "/health", "/v2/status", "/tour/tour.js", "/tour/avatar.svg",
         "/demo", "/demo/", "/demo/index.html", "/demo/presentation.css", "/demo/presentation.js", "/demo/pass.svg",
         "/vendor/three.js", "/guide-walk.webp"}
_WRITE = {"/v2/" + name for name in ("session", "end", "ask", "route", "route-qr", "coupon")}
SENSOR_ASSETS = {"/vendor/audio/" + name for name in ("rnnoise.wasm", "COPYING", "LICENSE")}
_ASSET = re.compile(
    r"/(?:tour/cmn/(?:0[1-9]|1[0-2])-[a-z-]+\.webp|"
    r"[a-z0-9-]+\.(?:js|css|svg)|fonts/[a-z-]+\.woff2|portrait/(?:0[1-9]|1[0-3]|1[7-9]|20)\.webp|voice/original/greet-(?:fr|en|ar)\.mp3|voice/[a-zA-Z-]+\.mp3)"
)


def allowed(method, path, interactive=False, protected=False):
    if interactive:
        if method in {"GET", "HEAD"} and path in SENSOR_ASSETS:
            return True
        if protected and method == "POST" and path in {
            "/v2/transfer", "/v2/resume", "/v2/resume-qr", "/v2/forget",
        }:
            return True
        if method == "POST" and path in {
            "/v2/vision/frame", "/v2/vision/reset", "/v2/vision/proximity", "/v2/transcribe", "/v2/realtime",
        }:
            return True
        if method in {"GET", "HEAD"} and re.fullmatch(r"/v2/ticket/RX10[123]\.png", path):
            return True
    if method == "POST":
        return path in _WRITE
    if method not in {"GET", "HEAD"}:
        return False
    if path.startswith("/v2/itinerary/"):
        return method == "GET" and bool(re.fullmatch(r"/v2/itinerary/[A-Za-z0-9_-]{24}", path))
    if path.startswith("/v2/films/"):
        return path.removeprefix("/v2/films/") in BY_NAME
    return path in _READ or bool(_ASSET.fullmatch(path))


def render_auth(interactive):
    """Un déploiement privé incomplet doit échouer avant l'ouverture du port."""
    flag = os.getenv("RIHLA_RENDER_PRIVATE")
    password = os.getenv("RIHLA_ACCESS_PASSWORD", "")
    if flag is None and "RIHLA_ACCESS_PASSWORD" not in os.environ:
        return None
    if flag != "1" or not interactive or not re.fullmatch(r"[!-~]{24,128}", password):
        raise RuntimeError("Démo Render privée : profil interactif ou mot de passe invalide")
    return b64encode(("rihla:" + password).encode("ascii"))


def authorize(request, expected):
    """Render termine TLS. Seule la sonde anonyme est accessible sans identifiants."""
    if request.method in ("GET", "HEAD") and request.scope["path"] == "/health":
        headers = {"Cache-Control": "no-store"}
        revision = os.getenv("RENDER_GIT_COMMIT", "")
        if re.fullmatch("[0-9a-f]{40}", revision):
            headers["X-Rihla-Release"] = revision[:12]
        return JSONResponse({"status": "ok", "mode": "simulation"}, headers=headers)
    if request.headers.get("x-forwarded-proto", request.url.scheme) != "https":
        return JSONResponse({"detail": "HTTPS_REQUIRED"}, status_code=403)
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "basic" or not secrets.compare_digest(value.encode(), expected):
        return JSONResponse(
            {"detail": "AUTH_REQUIRED"}, status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="NourIA"', "Cache-Control": "no-store"},
        )
    return None


def configure(lab, interactive=False, *, protected=False):
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
    if interactive and not protected:
        # Le proxy privé valide son hôte et transmet la requête à localhost.
        if host or os.getenv("RENDER") == "true":
            raise RuntimeError("Démo interactive réservée au serveur privé")
    elif not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", host):
        raise RuntimeError("Démo web : nom d’hôte Render absent ou invalide")
    use_live = interactive and protected and live.enabled()
    if use_live and not policy({"llm": True}).configured:
        raise RuntimeError("Démo privée : vérifier la configuration du modèle")
    for key in (
        "RIHLA_ADMIN_TOKEN", "RIHLA_MERCHANT_TOKEN", "RIHLA_USB_KIOSK", "RIHLA_RTSP_URL",
        "RIHLA_FIDS_URL", "RIHLA_FIDS_TOKEN",
        *(() if use_live else ("RIHLA_LLM_URL", "RIHLA_LLM_TOKEN", "RIHLA_LLM_LIVE")),
    ):
        if os.getenv(key):
            raise RuntimeError(f"Démo web : retirer la variable {key}")
    if protected:
        import cv2
        from preparer_render import WHISPER, YOLO

        cv2.setNumThreads(1)
        os.environ["RIHLA_YOLO_ONNX"] = str(YOLO)
        os.environ["RIHLA_WHISPER_MODEL"] = str(WHISPER)
        # Realtime peut démarrer sans le modèle vocal local. La vision reste
        # requise et le profil public n'acquiert aucun droit supplémentaire.
        remote_voice = os.getenv("RIHLA_REALTIME", "1") == "1" and dialogue.enabled()
        if not YOLO.is_file() or not (speech.available() or remote_voice):
            raise RuntimeError("Démo Render privée : exécuter le build des modèles")
    lab.store = None
    lab.configure(Settings(
        vision=interactive, scan=interactive, gestures=False, llm=use_live,
        model="yolo" if interactive and os.getenv("RIHLA_YOLO_ONNX") else "motion",
        active_fps=2 if interactive else 8,
    ))
    return ([host] if host else []) + ["127.0.0.1", "localhost"]
