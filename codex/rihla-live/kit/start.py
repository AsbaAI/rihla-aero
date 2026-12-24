"""Exécuter python start.py depuis un environnement disposant des dépendances."""
import uvicorn
from services.main import app

if __name__ == "__main__":
    print("RIHLA • http://127.0.0.1:8765/ • Simulation sur données fictives")
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False)
