"""Point d'entrée de la borne de laboratoire, un processus par site de test."""

from contextlib import asynccontextmanager, suppress
import asyncio

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from services.core.app import ROOT, app
from services.terminal.api import router
from services.terminal import presence
from services.terminal.runtime import lab


@asynccontextmanager
async def lifespan(app):
    async def clean():
        while True:
            await asyncio.sleep(5)
            lab.clean()

    app.state.presence = presence.Presence()
    await asyncio.to_thread(presence.start_usb)
    task = asyncio.create_task(clean())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        for role in list(lab.captures):
            lab.stop(role)
        lab.sessions.clear()
        lab.passes.clear()


app.router.lifespan_context = lifespan
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    # Ne pas réafficher une transcription ou des octets fournis par un client.
    return JSONResponse({"detail": "INVALID_INPUT"}, status_code=422)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/v2/") and request.method != "GET":
        if (
            request.headers.get("x-rihla") != "1"
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "ORIGIN"}, status_code=403)
        if request.url.path != "/v2/vision/frame":
            length = request.headers.get("content-length", "")
            limit = 32768 if request.url.path == "/v2/admin/config" else 8192
            if not length.isdecimal() or len(length) > 5 or int(length) > limit:
                return JSONResponse({"detail": "REQUEST_SIZE"}, status_code=413)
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
    if request.url.path not in ("/docs", "/redoc", "/docs/oauth2-redirect"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
    return response


app.include_router(router)
app.include_router(presence.router)
for name in ("budget", "tour", "tickets", "admin"):
    app.mount("/" + name, StaticFiles(directory=ROOT / "apps" / name, html=True), name=name)
app.mount("/clips", StaticFiles(directory=ROOT / "fixtures/videos"), name="clips")
app.mount("/", StaticFiles(directory=ROOT / "apps/terminal", html=True), name="terminal")
