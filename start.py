"""Serveur local, un seul worker afin de partager l’état des trois bornes."""

import os
import secrets
import uvicorn
from services.main import app

if __name__ == "__main__":
    if app.state.web_demo:
        raise SystemExit("Profil web isolé. Démarrer services.main:app avec Uvicorn.")
    from services.core.app import ROOT
    from services.terminal.config_store import restore
    from services.terminal.runtime import lab

    try:
        restore(lab, ROOT)
    except (OSError, ValueError):
        raise SystemExit("Réglages illisibles. Vérifiez le profil local de la console.") from None
    print("NourIA • http://127.0.0.1:8765/ • Terminal fictif")
    if not os.environ.get("RIHLA_ADMIN_TOKEN"):
        if os.isatty(1):
            os.environ["RIHLA_ADMIN_TOKEN"] = secrets.token_urlsafe(18)
            print(
                "Accès local /admin/ pour ce démarrage •",
                os.environ["RIHLA_ADMIN_TOKEN"],
            )
        else:
            print("Console verrouillée. Configurer RIHLA_ADMIN_TOKEN pour l'activer.")
    elif len(os.environ["RIHLA_ADMIN_TOKEN"]) < 16:
        raise SystemExit("RIHLA_ADMIN_TOKEN trop court (minimum 16 caractères).")
    if os.getenv("RIHLA_START_YOLO") == "1":
        import cv2
        cv2.setNumThreads(2)
        lab.settings = lab.settings.model_copy(update={"model": "yolo"})
        print("Vision • YOLO ONNX via OpenCV DNN", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False, timeout_graceful_shutdown=2)
