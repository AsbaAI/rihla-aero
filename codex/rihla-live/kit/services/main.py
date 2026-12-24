"""Borne de démonstration. Les médias sont locaux et facultatifs."""
from fastapi import Response
from fastapi.staticfiles import StaticFiles
from services.core.app import ROOT, app

AVATAR = ROOT / "avatar"


@app.get("/v1/avatar/media")
def media(response: Response):
    """Seul le clip générique d'accueil est joué, jamais de direction inventée."""
    response.headers["Cache-Control"] = "no-store"
    clip = AVATAR / "media" / "accueil.mp4"
    return {"accueil": "/avatar/media/accueil.mp4" if clip.is_file() else None}


app.mount("/budget", StaticFiles(directory=ROOT/"apps/budget", html=True), name="budget")
app.mount("/avatar", StaticFiles(directory=AVATAR, html=True, check_dir=False), name="avatar")
app.mount("/", StaticFiles(directory=ROOT/"apps/kiosk", html=True), name="kiosk")
