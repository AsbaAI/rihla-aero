"""Interface v2. Le graphe reste fictif même si une source externe de test est reliée."""

from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
import os
import secrets
from shutil import which
import threading
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse

from services.agents import FeedError, answer, display_flights, load_dataset
from services.core.app import DEMO
from .navigation import EDGES, POIS, ZONE_ONE, navigate
from .guidance import BY_NAME, inventory, media, select_film
from .runtime import lab
from .schemas import Ask, Assist, Kiosk, Open, Resume, Role, Route, Session, Settings, Source, Transfer

router = APIRouter(prefix="/v2")
ALERTS = {
    "off": None,
    "staff": "EXERCICE · Suivez les consignes du personnel sur place. / DRILL · Follow staff instructions. / تمرين · اتبع تعليمات الموظفين",
    "paused": "EXERCICE · Guidage suspendu. / DRILL · Guidance paused. / تمرين · التوجيه متوقف",
}
_feed_lock = threading.Lock()
_cache = {}


def _unavailable():
    # L'horloge des services du plan continue même quand le FIDS ne répond plus.
    return "unavailable", {**DEMO, "flights": [], "clock": datetime.now(timezone.utc).isoformat()}


def feed():
    if not os.environ.get("RIHLA_FIDS_URL"):
        return "simulation", DEMO
    with _feed_lock:
        now = datetime.now(timezone.utc)
        if _cache.get("until", 0) > time.monotonic():
            data = _cache.get("data")
            if not data:
                return _unavailable()
            if -5 <= (now - datetime.fromisoformat(data["feed_as_of"])).total_seconds() <= 60:
                return "fids", {**data, "clock": now.isoformat()}
        try:
            data = load_dataset(DEMO)
        except FeedError:
            _cache.update(until=time.monotonic() + 3, data=None)
            return _unavailable()
        _cache.update(until=time.monotonic() + 5, data=data)
        return "fids", data


def admin(authorization: str | None = Header(None)):
    key = os.environ.get("RIHLA_ADMIN_TOKEN", "")
    if len(key) < 16 or not secrets.compare_digest(
        (authorization or "").encode(), ("Bearer " + key).encode()
    ):
        raise HTTPException(401, "ADMIN_LOCKED")


def running():
    if lab.settings.alert != "off":
        raise HTTPException(409, "EXERCISE")


@router.get("/status")
def status(kiosk: Kiosk = "B01"):
    source, data = feed() if lab.settings.alert == "off" else ("simulation", DEMO)
    c = lab.settings
    carrier = lab.background("kiosk")
    flights = display_flights(data)
    advertising = c.ad and (
        not c.ad_flight
        or any(f["code"] == c.ad_flight and f["state"] == "PLANNED" for f in flights)
    )
    return dict(
        flights=[] if c.alert != "off" else flights,
        clock=data["clock"],
        source=source,
        kiosk=kiosk,
        busy=lab.busy(),
        pois=[ZONE_ONE, *POIS] if kiosk == "B01" else POIS,
        alert=ALERTS[c.alert],
        ad=c.ad if advertising and c.alert == "off" else None,
        match=c.match if c.alert == "off" else None,
        present=bool(carrier.get("kiosk") == kiosk and carrier.get("present")),
        vision=c.vision,
        voice=c.voice,
        scan=c.scan and c.vision,
        idle_fps=c.idle_fps,
        active_fps=c.active_fps,
        revision=[lab.revision, data["revision"]],
        simulation=True,
    )


@router.post("/session")
def create_session(req: Open):
    with lab.lock:
        running()
        return {"session_id": lab.new(req.kiosk, req.lang), "ttl_s": 120}


@router.post("/end")
def end(req: Session):
    with lab.lock:
        if lab.sessions.pop(req.session_id, None):
            lab.count("ended")
        return {"ok": True}


@router.post("/route")
def route(req: Route):
    lab.get(req.session_id)
    source, data = feed()
    with lab.lock:
        running()
        s = lab.get(req.session_id)
        if source == "unavailable" and req.flight_code:
            result = {"decision": "BLOCK", "payload": {"reason": "SOURCE_UNAVAILABLE"}}
        else:
            result = navigate(
                data,
                s.kiosk,
                req.flight_code,
                req.poi,
                req.busy or lab.busy(),
                req.coffee,
                req.accessible,
                lab.settings.closed,
            )
            if req.flight_code and result["decision"] == "GUIDE":
                # Un numéro peut être réutilisé pour un départ ultérieur. Une
                # nouvelle porte du même départ reste, elle, parfaitement valide.
                actual = result["payload"]["flight_id"]
                bound = s.flight_id if s.flight_code == req.flight_code else None
                if any(expected and expected != actual for expected in (req.flight_id, bound)):
                    result.update(decision="BLOCK", payload={"reason": "STATUS_UNCERTAIN"})
        result.update(session_id=req.session_id, source=source, simulation=True)
        s.accessible = req.accessible
        if result["decision"] == "GUIDE":
            s.flight_code = req.flight_code
            s.flight_id = result["payload"].get("flight_id")
            lab.count("routes")
            lab.count("advice_" + result["payload"]["advice"])
        else:
            s.flight_code = s.flight_id = None
            lab.count("refusals")
        enabled = lab.settings.guidance
    # Décodage du conteneur hors du verrou qui protège les sessions.
    if enabled and result["decision"] == "GUIDE":
        film = select_film(s.kiosk, result)
        with lab.lock:
            running()
            lab.get(req.session_id, touch=False)
            if film and lab.settings.guidance:
                result["payload"]["video"] = film
                lab.count("routes_with_film")
    return result


@router.get("/films/{name}")
def film_file(name: str):
    running()
    item = media(BY_NAME.get(name)) if lab.settings.guidance else None
    if not item:
        raise HTTPException(404, "NO_GUIDANCE_VIDEO")
    return FileResponse(item[0], media_type="video/mp4")


@router.post("/ask")
def ask(req: Ask):
    with lab.lock:
        s = lab.get(req.session_id)
        c = lab.settings
        running()
        previous = (s.flight_code, s.flight_id)
    context = {"kiosk": "kiosk." + s.kiosk.lower(), "match": c.match.model_dump() if c.match else None}
    # Traiter les alertes humaines sans attendre la source des vols.
    selected = previous[0]
    result = answer(req.text, req.lang, {**DEMO, **context, "flights": []}, selected)
    if result["agent"] not in {"assistance", "welcome"}:
        _, data = feed()
        if selected and not any((f["code"], f["id"]) == previous for f in data["flights"]):
            selected = None
        result = answer(req.text, req.lang, {**data, **context}, selected, c.llm)
    with lab.lock:
        running()
        s = lab.get(req.session_id)
        s.lang = result["lang"]
        # Un refus ou un changement de destination retire la carte. Seul un
        # nouveau /route accepté autorise un transfert vers la seconde borne.
        if (s.flight_code, s.flight_id) == previous and (
            result["assist"] or result["poi"] or result["intent"] == "already_here" or selected is None
            or (result["agent"] == "flight" and result["flight_code"] != selected)
        ):
            s.flight_code = s.flight_id = None
        lab.count("questions")
        lab.count("agent_" + result["agent"])
        lab.count("tokens", result["tokens"])
        if result["model"] != "rules":
            lab.count("model_calls")
        return result


@router.post("/assist")
def assist(req: Assist):
    return lab.request_help(req)


@router.post("/transfer")
def transfer(req: Transfer):
    with lab.lock:
        if req.lang:
            lab.get(req.session_id).lang = req.lang
        return lab.issue(req.session_id)


@router.post("/resume")
def resume(req: Resume):
    with lab.lock:
        running()
        return lab.resume(req)


@router.post("/vision/reset")
def reset(req: Session):
    with lab.lock:
        lab.get(req.session_id).reset()
        return {"ok": True}


def _analyse(sid, role, scan, raw):
    from services.vision import Engine

    s = lab.get(sid, touch=False)
    if not s.frame_lock.acquire(blocking=False):
        raise HTTPException(429, "FRAME_PENDING")
    try:
        with lab.lock:
            epoch = s.epoch
            cfg = lab.settings
            if not cfg.vision or (scan and (not cfg.scan or role != "kiosk")):
                raise HTTPException(409, "DISABLED")
            engine = s.engines.get(role)
        begin = time.monotonic()
        if engine is None:
            engine = Engine(role, cfg.model, cfg.threshold)
        try:
            result = engine.jpeg(raw, scan=scan)
        except ValueError:
            raise HTTPException(422, "INVALID_IMAGE") from None
        with lab.lock:
            if lab.get(sid, touch=False).epoch != epoch:
                raise HTTPException(409, "RESET")
            s.engines[role] = engine
            lab.delays.append((time.monotonic() - begin) * 1000)
            lab.observe(result, "browser")
            if result["flight_code"]:
                lab.count("ticket_candidates")
            if cfg.model != engine.model:
                lab.count("fallback_frames")
            return result
    finally:
        s.frame_lock.release()


@router.post("/vision/frame")
async def video(
    request: Request, role: Role = "kiosk", scan: bool = False, x_session_id: str | None = Header(None)
):
    sid = x_session_id
    if not sid:
        raise HTTPException(401, "SESSION_REQUIRED")
    lab.get(sid, touch=False)
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "JPEG_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 2097152:
            raise HTTPException(413, "FRAME_SIZE")
        raw.extend(part)
    return await run_in_threadpool(_analyse, sid, role, scan, bytes(raw))


@lru_cache(maxsize=3)
def _demo_ticket(code):
    import qrcode

    image = qrcode.make(code)
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


@router.get("/ticket/{code}.png")
def ticket(code: str):
    if code not in {f["code"] for f in DEMO["flights"]}:
        raise HTTPException(404)
    return Response(_demo_ticket(code), media_type="image/png")


ops = APIRouter(prefix="/admin", dependencies=[Depends(admin)])


@ops.get("/films")
def list_films():
    return {"enabled": lab.settings.guidance, "films": inventory()}


@ops.get("/overview")
def overview():
    return {
        **lab.snapshot(),
        "edges": sorted(EDGES),
        "feed": feed()[0],
        "available": {
            k: bool(os.environ.get("RIHLA_" + k))
            for k in ("RTSP_URL", "YOLO_ONNX", "LLM_URL", "FIDS_URL")
        },
        "ocr": bool(which("tesseract")),
        "simulation": True,
    }


@ops.post("/config")
def configure(req: Settings):
    if req.llm and not (os.getenv("RIHLA_LLM_URL") and os.getenv("RIHLA_LLM_MODEL")):
        raise HTTPException(409, "NO_LLM")
    if req.model == "yolo" and not os.getenv("RIHLA_YOLO_ONNX"):
        raise HTTPException(409, "NO_YOLO")
    return lab.configure(req)


@ops.post("/source")
def source(req: Source):
    return lab.start(req)


@ops.post("/ack/{ref}")
def acknowledge(ref: str):
    with lab.lock:
        if not lab.requests.pop(ref, None):
            raise HTTPException(404, "ALREADY_CLOSED")
        lab.count("ack")
        return {"ok": True}


router.include_router(ops)
