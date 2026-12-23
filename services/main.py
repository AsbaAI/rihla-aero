"""Démarrage du laboratoire sur la boucle locale. Aucun service payant."""
from fastapi.staticfiles import StaticFiles
from services.core.app import ROOT, app

# L'API garde la priorité sur les chemins statiques.
app.mount("/budget", StaticFiles(directory=ROOT/"apps/budget", html=True), name="budget")
app.mount("/", StaticFiles(directory=ROOT/"apps/kiosk", html=True), name="kiosk")
