"""Contrôles locaux de recette. Ne jamais afficher les corps HTTP ou l'environnement."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "RIHLA_YOLO_ONNX": ("yolo11n.onnx", "634279b40c07c6391472c51ad45b81ebc48706a9a1fe72dd3396322acd0c053b"),
    "RIHLA_WHISPER_MODEL": ("ggml-tiny-q5_1.bin", "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7"),
    None: ("face_detection_yunet_2023mar.onnx", "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
}


def require(ok, label):
    if not ok:
        raise SystemExit("ÉCHEC · " + label)


def check_files():
    for key, value in {"NOURIA_MODE": "passenger", "RIHLA_INTERACTIVE": "1",
                       "RIHLA_REALTIME": "0", "RIHLA_LLM_CALLS_PER_MIN": "0"}.items():
        require(os.getenv(key) == value, key)
    require(os.getenv("NOURIA_KIOSK_ID") in ("B01", "B02", "B03"), "borne fixe")
    for key in ("OPENAI_API_KEY", "RIHLA_LLM_TOKEN", "RIHLA_LLM_URL", "RIHLA_FIDS_URL",
                "RIHLA_FIDS_TOKEN", "RIHLA_ADMIN_TOKEN", "RIHLA_RENDER_PRIVATE",
                "NOURIA_HANDOFF_DB", "NOURIA_HANDOFF_KEY", "NOURIA_ROUTE_HOST"):
        require(not os.getenv(key), "variable incompatible " + key)
    require(not Path("/etc/secrets/OPENAI_API_KEY").exists(), "secret OpenAI monté")
    for key, (name, expected) in MODELS.items():
        path = ROOT / "local/modeles" / name
        if key:
            require(Path(os.getenv(key, "")).resolve() == path.resolve(), key)
        require(path.is_file(), name)
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "empreinte " + name)
    for name in ("audio/rnnoise.wasm", "signs/gesture.task.gz", "signs/vision.wasm.gz",
                 "signs/lsf.json", "signs/asl.json", "signs/mosl.json", "vision/yunet-2023mar.bin"):
        require((ROOT / "apps/terminal/vendor" / name).stat().st_size > 0, name)
    import pywhispercpp.model  # noqa: F401


def request(port, path, data=None, expected=200):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    header = "X-Nouria" if port == 8770 else "X-Rihla"
    try:
        if data is None:
            conn.request("GET", path)
        else:
            conn.request("POST", path, json.dumps(data), {header: "1", "Content-Type": "application/json"})
        response = conn.getresponse()
        require(response.status == expected, f"{path} HTTP {response.status}")
        if expected == 200 and path != "/v2/end":
            return json.loads(response.read(1024 * 1024))
    finally:
        conn.close()


def check_borne(kiosk):
    require(kiosk in ("B01", "B02", "B03"), "identifiant inconnu")
    require(request(8765, "/health")["mode"] == "simulation", "mode")
    state = request(8765, "/v2/status?" + urlencode({"kiosk": kiosk}))
    require(state["kiosk"] == kiosk and state["profile"] == "passenger"
            and state["source"] == "simulation", "borne ou source")
    for key in ("simulation", "web_demo", "passenger_mode", "fixed_kiosk", "interactive",
                "voice", "transcription", "vision", "scan", "proximity"):
        require(state[key] is True, key)
    for key in ("auto_media", "handoff", "realtime", "cloud_chat", "live_llm"):
        require(state[key] is False, key)
    for path in ("/admin/", "/demo/"):
        request(8765, path, expected=404)
    sid = request(8765, "/v2/session", {"kiosk": kiosk, "lang": "fr"})["session_id"]
    try:
        answer = request(8765, "/v2/ask", {"session_id": sid, "lang": "fr", "preview": True,
                                           "text": "Où sont les toilettes ?"})
        require(answer["poi"] == "poi.wc", "intention toilettes")
        route = request(8765, "/v2/route", {"session_id": sid, "poi": "poi.wc", "accessible": True})
        require(route["decision"] == "GUIDE" and route["simulation"] is True
                and route["payload"]["gate_id"] == "poi.wc" and route["payload"]["steps"]
                and all(s["step_free"] is True for s in route["payload"]["steps"]), "trajet")
    finally:
        request(8765, "/v2/end", {"session_id": sid})


def check_plan(kiosk, revision, source, selector):
    health = request(8770, "/health")
    require(health["mode"] == "integration" and health["simulation"] is True
            and health["production_ready"] is False, "mode")
    info = request(8770, "/ready")
    state = request(8770, "/v2/status")
    require(info["ready"] is True and info["source"] == source and info["selector_config"] == selector,
            "disponibilité ou dépendance inattendue")
    require(info["kiosk"] == state["kiosk"] == kiosk and info["revision"] == state["revision"] == revision,
            "poste ou révision")
    result = request(8770, "/v2/guidance", {"kiosk": kiosk, "lang": "fr", "revision": revision,
                                           "step_free": True, "service": "poi.help"})
    require(result["decision"] == "guide" and result["route"]["target"] == "poi.help"
            and result["route"]["step_free"] is True, "accès au point d’aide")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profil", choices=("fichiers", "borne", "plan"))
    parser.add_argument("--kiosk", default="B01")
    parser.add_argument("--revision", default="exemple-fictif-01")
    parser.add_argument("--source", choices=("disabled", "fids"), default="disabled")
    parser.add_argument("--selector", choices=("local", "ready"), default="local")
    args = parser.parse_args()
    try:
        if args.profil == "fichiers":
            check_files()
        elif args.profil == "borne":
            check_borne(args.kiosk)
        else:
            check_plan(args.kiosk, args.revision, args.source, args.selector)
    except (OSError, ImportError, ValueError, TypeError, KeyError, http.client.HTTPException) as exc:
        raise SystemExit("ÉCHEC · " + args.profil + " · " + type(exc).__name__) from None
    print("OK · " + args.profil)
