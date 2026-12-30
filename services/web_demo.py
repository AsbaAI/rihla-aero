"""Profils de démonstration isolés des interfaces du laboratoire."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
import secrets
from urllib.parse import parse_qs, urlencode

from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from itsdangerous import BadSignature, TimestampSigner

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
SENSOR_ASSETS.update({"/vendor/vision/yunet-2023mar.bin", "/vendor/vision/LICENSE"})
SENSOR_ASSETS.update("/vendor/signs/" + name for name in (
    "vision.js", "loader.js", "vision.wasm.gz", "gesture.task.gz", "LICENSE", "NOTICE",
    "mosl.json", "lsf.json", "asl.json",
))
_ASSET = re.compile(
    r"/(?:tour/cmn/(?:0[1-9]|1[0-2])-[a-z-]+\.webp|"
    r"[a-z0-9-]+\.(?:js|css|svg)|fonts/[a-z-]+\.woff2|portrait/(?:0[1-9]|1[0-3]|1[7-9]|20)(?:-(?:0[23]|1[2389]|20)-[1-6])?\.webp|voice/original/greet-(?:fr|en|ar)\.mp3|voice/[a-zA-Z-]+\.mp3)"
)


def allowed(method, path, interactive=False, protected=False):
    if interactive:
        if method in {"GET", "HEAD"} and path in SENSOR_ASSETS:
            return True
        if protected and method == "POST" and path in {
            "/v2/transfer", "/v2/resume", "/v2/resume-qr", "/v2/forget",
            "/v2/visitor/save", "/v2/visitor/recognise", "/v2/visitor/answer", "/v2/visitor/forget",
        }:
            return True
        if protected and method == "GET" and path == "/v2/visitor/expected":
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


_COOKIE = "__Host-nouria"
_LIFETIME = 8 * 3600
_TERMINAL = Path(__file__).resolve().parents[1] / "apps" / "terminal"
_STYLESHEET = re.compile(r'<link (?=[^>]*rel="stylesheet")[^>]*href="/([a-z-]+\.css)"[^>]*>')


@lru_cache(maxsize=1)
def mobile_home():
    """Garder l’ordre des styles sans attendre douze requêtes réseau sur mobile."""
    def inline(match):
        sheet = (_TERMINAL / match[1]).read_text(encoding="utf-8")
        return f"<style>{sheet}</style>"

    return _STYLESHEET.sub(inline, (_TERMINAL / "index.html").read_text(encoding="utf-8"))


_LOGIN = Path(__file__).with_name("private_login.html").read_text(encoding="utf-8")
_PRIVATE_HEADERS = {
    "Cache-Control": "no-store",
    "Vary": "Accept, Cookie, Authorization, Sec-Fetch-Dest, Sec-Fetch-Mode",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                               "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
}


def _login(message="", status=200):
    return HTMLResponse(_LOGIN.replace("<!--notice-->", message), status, headers=_PRIVATE_HEADERS)


async def _sign_in(request, expected, signer, path):
    # Formulaire HTML natif. Aucun mot de passe dans l’URL ou dans le cookie.
    headers = request.headers
    if (headers.get("origin") != "https://" + headers["host"]
            or headers.get("sec-fetch-site", "same-origin") != "same-origin"):
        return _login("Rouvrez le lien dans Safari ou Chrome pour vous connecter.", 403)
    length = headers.get("content-length", "")
    if (headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded"
            or not re.fullmatch(r"[0-9]{1,4}", length) or int(length) > 1024):
        return _login("Formulaire invalide. Réessayez.", 400)
    try:
        fields = parse_qs((await request.body()).decode("ascii"), max_num_fields=2, strict_parsing=True)
    except ValueError:
        fields = {}
    username = fields.get("username", [""])[0]
    password = fields.get("password", [""])[0]
    if ":" in username or not secrets.compare_digest(b64encode(f"{username}:{password}".encode()), expected):
        return _login("Identifiant ou mot de passe incorrect. Réessayez.", 401)
    query = urlencode([(k, v) for k, v in request.query_params.multi_items()
                       if k in {"kiosk", "voiceDebug", "view", "reader"}])
    # Seul le chemin local déjà validé est réutilisé, jamais une URL fournie.
    response = RedirectResponse(path + ("?" + query if query else ""), 303, headers=_PRIVATE_HEADERS)
    token = signer.sign(secrets.token_urlsafe(24)).decode("ascii")
    response.set_cookie(_COOKIE, token, secure=True, httponly=True, samesite="lax", path="/")
    return response


async def authorize(request, expected):
    """Protéger les pages, leurs ressources et les API dès le premier octet."""
    if request.method in ("GET", "HEAD") and request.scope["path"] == "/health":
        headers = {"Cache-Control": "no-store"}
        revision = os.getenv("RENDER_GIT_COMMIT", "")
        if re.fullmatch("[0-9a-f]{40}", revision):
            headers["X-Rihla-Release"] = revision[:12]
        return JSONResponse({"status": "ok", "mode": "simulation"}, headers=headers)
    if request.headers.get("x-forwarded-proto", request.url.scheme) != "https":
        return JSONResponse({"detail": "HTTPS_REQUIRED"}, status_code=403)
    path = request.scope["path"]
    page = path in {"/", "/index.html", "/demo", "/demo/", "/demo/index.html"} or (
        path.startswith("/v2/itinerary/") and allowed("GET", path)
    )
    signer = TimestampSigner(expected, salt="nouria-private-v1", digest_method=sha256, key_derivation="hmac")
    if page and request.method == "POST":
        return await _sign_in(request, expected, signer, path)
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "basic" and secrets.compare_digest(value.encode(), expected):
        return None
    if token := request.cookies.get(_COOKIE):
        try:
            signer.unsign(token, max_age=_LIFETIME)
            return None
        except BadSignature:
            pass
    # L'écran de réveil Render vérifie l'adresse avec HEAD sans Accept HTML.
    # Répondre pour le formulaire seul, sans défi Basic dans la tâche de fond.
    browser = (request.headers.get("sec-fetch-dest") == "document"
               or request.headers.get("sec-fetch-mode") == "navigate"
               or "text/html" in request.headers.get("accept", "").lower()
               or ("AppleWebKit/" in request.headers.get("user-agent", "")
                   and request.headers.get("accept", "*/*") == "*/*"))
    if page and (request.method == "HEAD" or (request.method == "GET" and browser)):
        return _login("Votre session a expiré. Reconnectez-vous." if token else "")
    # Les requêtes de fond du navigateur ne doivent pas ouvrir une boîte
    # de dialogue par ressource lorsque l’accès expire.
    headers = {"Cache-Control": "no-store"}
    if "sec-fetch-dest" not in request.headers:
        headers["WWW-Authenticate"] = 'Basic realm="NourIA"'
    return JSONResponse({"detail": "AUTH_REQUIRED"}, status_code=401, headers=headers)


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
