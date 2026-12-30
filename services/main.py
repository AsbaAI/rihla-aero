"""Point d'entrée de la borne de laboratoire, un processus par site de test."""

from contextlib import asynccontextmanager, suppress
import asyncio
import os
import posixpath

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from services import web_demo
from services.agents import dialogue, live
from services.assets import Assets, cache_policy
from services.core.app import ROOT, app
from services.terminal.api import router
from services.terminal.kiosks import ORIGINS
from services.terminal import presence
from services.terminal.runtime import lab


@asynccontextmanager
async def lifespan(app):
    async def clean():
        while True:
            await asyncio.sleep(5)
            lab.clean()

    async def keep_connected():
        # Garder le même client HTTP pour la borne, sans rejouer une inférence.
        retry = 2
        while True:
            if await asyncio.to_thread(live.connect):
                retry = 2
                await asyncio.sleep(30)
            else:
                await asyncio.sleep(retry)
                retry = min(30, retry * 2)

    app.state.presence = presence.Presence()
    if not app.state.web_demo:
        await asyncio.to_thread(presence.start_usb)
    tasks = [asyncio.create_task(clean())]
    if app.state.protected and dialogue.enabled():
        tasks.append(asyncio.create_task(dialogue.warm()))
    if app.state.interactive and lab.settings.llm and live.enabled():
        tasks.append(asyncio.create_task(keep_connected()))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        for role in list(lab.captures):
            lab.stop(role)
        live.close()
        await dialogue.close()
        lab.sessions.clear()
        lab.passes.clear()
        lab.route_links.clear()


app.router.lifespan_context = lifespan
# Sur Render, l’absence du drapeau ne doit pas ouvrir le laboratoire.
app.state.interactive = os.getenv("RIHLA_INTERACTIVE") == "1"
_render_auth = web_demo.render_auth(app.state.interactive)
app.state.protected = _render_auth is not None
app.state.web_demo = (
    app.state.interactive or os.getenv("RIHLA_WEB_DEMO") == "1"
    or bool(os.getenv("RENDER_EXTERNAL_HOSTNAME")) or os.getenv("RENDER") == "true"
)


# Le profil visuel n'accorde jamais d'autorisations supplémentaires.
# La carte est toujours expérimentale. Aucun profil « production » implicite.
def terminal_profile():
    fixed = os.getenv("NOURIA_KIOSK_ID")
    if fixed is not None and fixed not in ORIGINS:
        raise RuntimeError("NOURIA_KIOSK_ID doit être B01, B02 ou B03")
    default = "presentation" if app.state.protected or (app.state.web_demo and not app.state.interactive) else "lab"
    mode = os.getenv("NOURIA_MODE", "passenger" if fixed else default)
    if mode not in {"passenger", "presentation", "lab"}:
        raise RuntimeError("NOURIA_MODE doit être passenger, presentation ou lab")
    return mode


app.state.profile = terminal_profile()
app.state.passenger_mode = app.state.profile != "lab"
hosts = ["127.0.0.1", "localhost", "testserver"]
if app.state.web_demo:
    hosts = web_demo.configure(lab, app.state.interactive, protected=_render_auth is not None)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    # Ne pas réafficher une transcription ou des octets fournis par un client.
    return JSONResponse({"detail": "INVALID_INPUT"}, status_code=422)


@app.middleware("http")
async def guard(request: Request, call_next):
    if _render_auth is not None:
        rejection = await web_demo.authorize(request, _render_auth)
        if rejection is not None:
            return rejection
    path = posixpath.normpath("/" + request.scope["path"].lstrip("/"))
    section = path.split("/")[1]
    if app.state.profile == "passenger" and section in {
        "demo", "tickets", "budget", "clips", "docs", "redoc", "openapi.json",
    }:
        return JSONResponse({"detail": "NOT_FOUND"}, status_code=404)
    if app.state.web_demo and not web_demo.allowed(
        request.method, request.scope["path"], app.state.interactive, app.state.protected
    ):
        return JSONResponse({"detail": "NOT_FOUND"}, status_code=404)
    if path in {"/", "/index.html"} and request.method in {"GET", "HEAD"}:
        kiosks = request.query_params.getlist("kiosk")
        fixed = os.getenv("NOURIA_KIOSK_ID")
        if not kiosks and fixed:
            return RedirectResponse("/?kiosk=" + fixed, headers={"Cache-Control": "no-store"})
        if kiosks and (len(kiosks) != 1 or kiosks[0] not in ORIGINS
                       or (fixed and fixed != kiosks[0])):
            return PlainTextResponse(
                "Borne inconnue. Guidage indisponible. Adressez-vous au personnel.",
                status_code=400, headers={"Cache-Control": "no-store"},
            )
    if request.url.path.startswith("/v2/") and request.method != "GET":
        if (
            request.headers.get("x-rihla") != "1"
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "ORIGIN"}, status_code=403)
        if request.url.path != "/v2/vision/frame":
            length = request.headers.get("content-length", "")
            limit = 32768 if request.url.path in {"/v2/admin/config", "/v2/realtime"} else 8192
            if request.url.path == "/v2/resume-qr":
                limit = 524288
            if request.url.path == "/v2/transcribe":
                limit = 320000  # 10 secondes à 16 kHz, PCM mono 16 bits.
            if request.url.path == "/v2/vision/proximity":
                limit = 131072  # Une vignette JPEG, côté long de 448 px maximum.
            if request.url.path in {"/v2/visitor/save", "/v2/visitor/recognise"}:
                limit = 262144
            if not length.isdecimal() or len(length) > 6 or int(length) > limit:
                return JSONResponse({"detail": "REQUEST_SIZE"}, status_code=413)
    if (app.state.protected and request.method in {"GET", "HEAD"}
            and request.scope["path"] in {"/", "/index.html"}):
        response = HTMLResponse(web_demo.mobile_home())
    else:
        response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
        }
    )
    if section == "demo" or path.startswith("/v2/itinerary/") or (app.state.web_demo and not app.state.interactive):
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if app.state.web_demo:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    # Seuls les fichiers publics sont réutilisables par le navigateur, jamais une page ou une réponse.
    if (response.status_code in {200, 206, 304} and not path.startswith("/v2/")
            and (policy := cache_policy(path))):
        response.headers["Cache-Control"] = policy
    if request.url.path in web_demo.SENSOR_ASSETS and response.status_code == 200:
        response.headers["Cache-Control"] = "private, max-age=86400"
    if request.url.path not in ("/docs", "/redoc", "/docs/oauth2-redirect"):
        terminal = request.url.path in ("/", "/index.html", "/sign-worker.js") and (
            not app.state.web_demo or app.state.interactive
        )
        wasm = " 'wasm-unsafe-eval'" if terminal else ""
        response.headers["Content-Security-Policy"] = (
            f"default-src 'self'; script-src 'self'{wasm}; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
    return response


# Contrôler l’hôte avant toute demande d’identifiants, y compris sur la sonde.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False)
app.include_router(router)
app.include_router(presence.router)
app.mount("/tour/cmn", Assets(directory=ROOT / "docs/references-3d/cmn"), name="cmn")
for name in ("budget", "tour", "tickets", "admin"):
    app.mount("/" + name, Assets(directory=ROOT / "apps" / name, html=True), name=name)
app.mount("/clips", Assets(directory=ROOT / "fixtures/videos"), name="clips")
app.mount("/", Assets(directory=ROOT / "apps/terminal", html=True), name="terminal")
