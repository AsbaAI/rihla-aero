"""Interface v2. Le graphe reste fictif même si une source externe de test est reliée."""

import json
import os
import secrets
import time
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from shutil import which
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, HTMLResponse, StreamingResponse

from preparer_visage import verify as verify_face
from services.agents.feed import FeedCache
from services.agents import answer, dialogue, display_flights, live, load_dataset
from services.agents.llm import policy
from services.agents.scope import options as social_options, remember
from services.agents.router import normalize, probe_llm
from services.core.app import DEMO

from services.vision.kits import KITS
from . import commerce, realtime, speech
from .guidance import BY_NAME, inventory, media, select_film
from .kiosks import check_kiosk
from .navigation import EDGES, ZONE_ONE, navigate, pois_for
from .runtime import advance_demo, lab
from .schemas import (
    ArbitrationTest,
    Ask,
    Assist,
    Forget,
    Kiosk,
    Lang,
    Open,
    Resume,
    Role,
    Route,
    Session,
    Settings,
    Source,
    TicketCode,
    Transfer,
    VisitorAnswer,
    VisitorKey,
)

router = APIRouter(prefix="/v2")
ALERTS = {
    "off": None,
    "staff": "EXERCICE · Suivez les consignes du personnel sur place. / DRILL · Follow staff instructions. / تمرين · اتبع تعليمات الموظفين",
    "paused": "EXERCICE · Guidage suspendu. / DRILL · Guidance paused. / تمرين · التوجيه متوقف",
}
_departures = FeedCache()
_feed_lock, _cache = _departures.lock, _departures.cache


def feed():
    if not os.environ.get("RIHLA_FIDS_URL"):
        return "simulation", DEMO
    return _departures.read(DEMO, load_dataset)


def admin(authorization: str | None = Header(None)):
    key = os.environ.get("RIHLA_ADMIN_TOKEN", "")
    if len(key) < 16 or not secrets.compare_digest(
        (authorization or "").encode(), ("Bearer " + key).encode()
    ):
        raise HTTPException(401, "ADMIN_LOCKED")


def running():
    if lab.settings.alert != "off":
        raise HTTPException(409, "EXERCISE")


def face_available():
    try:
        verify_face()
    except (OSError, ValueError):
        return False
    return True


def recognition_enabled(request):
    """Réservé au service privé protégé. RIHLA_RECOGNITION=0 le désactive."""
    from services.vision.visitor import available

    state = request.app.state
    return bool(getattr(state, "interactive", False) and getattr(state, "protected", False)
                and os.getenv("RIHLA_RECOGNITION", "1") == "1"
                and lab.settings.vision and lab.settings.alert == "off"
                and face_available() and available())


def _age_demo(settings):
    if not (os.getenv("RIHLA_DEMO") == "1" and os.getenv("RIHLA_AGE_DEMO") == "1"
            and settings.vision and settings.comfort and settings.alert == "off"):
        return False
    from essai_age import MODEL
    return MODEL.is_file()


def _session_valid(sid, kiosk):
    try:
        return lab.get(sid, touch=False).kiosk == kiosk
    except HTTPException as exc:
        if exc.status_code == 410:
            return False
        raise


@router.get("/status")
def status(request: Request, kiosk: Kiosk = "B01"):
    check_kiosk(kiosk)
    sid = request.headers.get("x-session-id")
    source, data = feed() if lab.settings.alert == "off" else ("simulation", DEMO)
    c = lab.settings
    # Même mesure stabilisée que le réveil diffusé par /presence.
    monitor = getattr(request.app.state, "presence", None)
    with lab.lock:
        source_camera = lab.captures.get("kiosk")
        jersey_camera = bool(
            c.vision and c.match and c.match.jersey and c.alert == "off"
            and source_camera and source_camera[1].kiosk == kiosk
            and source_camera[1].source in ("usb", "rtsp")
            and source_camera[0].status()["status"] == "running"
        )
    flights = display_flights(data)
    interactive = getattr(request.app.state, "interactive", False)
    advertising = c.ad and (
        not c.ad_flight
        or any(f["code"] == c.ad_flight and f["state"] == "PLANNED" for f in flights)
    )
    return {
        "flights": [] if c.alert != "off" else flights,
        "clock": data["clock"],
        "source": source,
        "web_demo": getattr(request.app.state, "web_demo", False),
        "passenger_mode": getattr(request.app.state, "passenger_mode", False),
        "profile": getattr(request.app.state, "profile", "lab"),
        "fixed_kiosk": bool(os.getenv("NOURIA_KIOSK_ID")),
        **({"session_valid": _session_valid(sid, kiosk)} if sid is not None else {}),
        "handoff": not getattr(request.app.state, "web_demo", False)
        or (interactive and request.app.state.protected),
        "interactive": interactive,
        "auto_media": interactive and request.app.state.protected and os.getenv("RIHLA_AUTO_MEDIA", "1") == "1",
        "preview_focus": interactive and request.app.state.protected and os.getenv("RIHLA_PREVIEW_FOCUS", "1") == "1",
        "live_llm": interactive and c.llm and live.enabled(),
        "cloud_chat": interactive and request.app.state.protected and dialogue.enabled(),
        **({"voice_check": dialogue.voice_check()} if interactive and request.app.state.protected else {}),
        "realtime": realtime.enabled(request) and c.voice,
        "transcription": interactive and speech.available(),
        "kiosk": kiosk,
        "orientation": getattr(c.orientation, kiosk),
        "arrow_seconds": c.arrow_seconds,
        "arrow_size": c.arrow_size,
        "busy": lab.busy(),
        "pois": pois_for(kiosk),
        "alert": ALERTS[c.alert],
        "ad": c.ad if advertising and c.alert == "off" else None,
        "match": c.match if c.alert == "off" else None,
        "present": bool(monitor and monitor.read(kiosk) == "present"),
        "presence_ms": c.presence_ms,
        "vision": c.vision,
        "front_pair": interactive and os.getenv("RIHLA_MIC_PROFILE") == "front_pair",
        "proximity": interactive and c.vision and c.alert == "off" and face_available(),
        "recognition": recognition_enabled(request),
        "attention": c.vision and not interactive and face_available(),
        "jersey_camera": jersey_camera,
        **({"kit_codes": list(KITS)} if interactive and c.vision and c.alert == "off" else {}),
        "age_demo": _age_demo(c) and face_available(),
        "voice": c.voice,
        "voice_style": c.voice_style,
        "voice_rate": c.voice_rate,
        "gestures": c.vision and c.gestures,
        "comfort": c.comfort,
        "offer_comfort": c.comfort and c.offer_comfort,
        "zellige": c.zellige,
        "priority_minutes": c.priority_minutes,
        "coffee_minutes": c.coffee_minutes,
        "shopping_minutes": c.shopping_minutes,
        "coupon_minutes": c.coupon_minutes,
        "scan": c.scan and c.vision,
        "idle_fps": c.idle_fps,
        "active_fps": c.active_fps,
        "revision": [lab.revision, data["revision"]],
        "simulation": True,
    }


@router.post("/session")
def create_session(req: Open, request: Request):
    check_kiosk(req.kiosk)
    with lab.lock:
        running()
        sid = lab.new(req.kiosk, req.lang)
        settings = lab.settings
        journey = lab.get(sid)
        journey.interactive = request.app.state.interactive
    if journey.interactive and settings.voice:
        speech.prewarm()
    return {"session_id": sid, "ttl_s": 120}


@router.post("/end")
def end(req: Session):
    with lab.lock:
        if lab.sessions.pop(req.session_id, None):
            lab.count("ended")
        return {"ok": True}


@router.post("/route")
def route(req: Route, request: Request):
    lab.get(req.session_id)
    source, data = feed()
    with lab.lock:
        running()
        s = lab.get(req.session_id)
        s.simulated_route = source == "simulation"
        if s.simulated_route:
            data = advance_demo(data, s.demo_minutes)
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
                shop=req.shop,
                stay=req.stay,
                demo_offer=source == "simulation" and lab.settings.agents.commercial,
                priority_minutes=lab.settings.priority_minutes,
                coffee_minutes=lab.settings.coffee_minutes,
                shopping_minutes=lab.settings.shopping_minutes,
            )
            if req.flight_code and result["decision"] == "GUIDE":
                # Un numéro peut être réutilisé pour un départ ultérieur. Une
                # nouvelle porte du même départ reste, elle, parfaitement valide.
                actual = result["payload"]["flight_id"]
                bound = s.flight_id if s.flight_code == req.flight_code else None
                if any(
                    expected and expected != actual
                    for expected in (req.flight_id, bound)
                ):
                    result.update(
                        decision="BLOCK", payload={"reason": "STATUS_UNCERTAIN"}
                    )
        result.update(session_id=req.session_id, source=source, simulation=True)
        commerce.remember_route(lab, s, result, source == "simulation")
        s.accessible = req.accessible
        s.poi = None
        if req.poi not in s.offered_pois or result["decision"] != "GUIDE":
            s.offered_pois = ()
        if result["decision"] == "GUIDE":
            if req.poi and req.poi != ZONE_ONE["id"]:
                s.poi = req.poi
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
        film = select_film(s.kiosk, result, bundled_only=request.app.state.web_demo)
        with lab.lock:
            running()
            lab.get(req.session_id, touch=False)
            if film and lab.settings.guidance:
                result["payload"]["video"] = film
                lab.count("routes_with_film")
    return result


@router.get("/films/{name}")
def film_file(name: str, request: Request):
    running()
    item = (media(BY_NAME.get(name), bundled_only=request.app.state.web_demo)
            if lab.settings.guidance else None)
    if not item:
        raise HTTPException(404, "NO_GUIDANCE_VIDEO")
    return FileResponse(item[0], media_type="video/mp4")


@router.post("/ask")
async def ask_http(req: Ask, request: Request):
    wants_stream = request.headers.get("accept") == "application/x-ndjson"
    if not request.app.state.interactive or req.preview:
        return await run_in_threadpool(ask, req)
    # La même analyse contrôle les alertes et le préambule. Les erreurs HTTP
    # de session doivent être produites avant l’envoi des premiers octets.
    result, finish, history, seq = await run_in_threadpool(_prepare, req)
    use_cloud = (request.app.state.protected and dialogue.enabled() and
                 not lab.settings.llm and social_options(result) is not None)

    async def generate():
        if use_cloud:
            async for sentence in dialogue.stream(history, result):
                with lab.lock:
                    running()
                    if lab.get(req.session_id).chat_turn != seq:
                        raise HTTPException(409, "SUPERSEDED")
                yield sentence
        elif first := live.opening(result):
            yield first

    if not wants_stream or not (use_cloud or live.opening(result)):
        if use_cloud:
            async for _ in generate():
                pass
        return await run_in_threadpool(finish)

    async def sentences():
        try:
            async for first in generate():
                yield json.dumps({"first": first, "lang": result["lang"]}) + "\n"
            if await request.is_disconnected():
                return
            final = await run_in_threadpool(finish)
            yield json.dumps({"answer": final}) + "\n"
        except HTTPException as exc:
            yield json.dumps({"error": exc.status_code}) + "\n"

    return StreamingResponse(sentences(), media_type="application/x-ndjson",
                             headers={"X-Accel-Buffering": "no"})


def ask(req: Ask, *, speech_language: Lang | None = None):
    _, finish, _, _ = _prepare(req, speech_language=speech_language)
    return finish()


def _prepare(req: Ask, *, speech_language: Lang | None = None):
    with lab.lock:
        s = lab.get(req.session_id)
        c = lab.settings
        running()
        previous = (s.flight_code, s.flight_id)
        previous_poi = s.poi
        offered = s.offered_pois
        last_social = s.last_social
        if s.interactive and not req.preview:
            s.chat_turn += 1
        seq, history = s.chat_turn, s.chat
    context = {
        "kiosk": "kiosk." + s.kiosk.lower(),
        "agents": c.agents.model_dump(),
        "match": c.match.model_dump() if c.match else None,
        "selected_poi": previous_poi,
        "conversation": s.interactive,
        "language_mode": req.language_mode,
        "speech_language": speech_language,
        "offered_pois": offered,
        "scan": c.vision and c.scan,
    }
    # Traiter les alertes humaines sans attendre la source des vols.
    selected = previous[0]
    result = answer(req.text, req.lang, {**DEMO, **context, "flights": []}, selected)
    if (result["agent"] not in {"assistance", "welcome", "scanner", "faq", "guardrails"}
            or result.get("unrecognized")):
        source, data = feed()
        if source == "simulation":
            data = advance_demo(data, s.demo_minutes)
        if selected and not any(
            (f["code"], f["id"]) == previous for f in data["flights"]
        ):
            selected = None
            context["lost_flight"] = True
        # En dialogue interactif, conserver tous les choix jusqu'à la décision du passager.
        llm = policy(c.model_dump()) if c.llm and not s.interactive else False
        result = answer(req.text, req.lang, {**data, **context}, selected, llm)
        if result.get("departures"):
            # Figer la liste proposée. Un numéro seul peut changer de vol.
            by_code = {f["code"]: f for f in display_flights(data)}
            result["departure_options"] = [
                by_code[code] for code in result["departures"]
            ]

    if result["agent"] == "welcome" and result["lang"] == "fr" and result["intent"] == last_social:
        # Ne pas reposer exactement la même question deux fois de suite.
        result["message"] = live.ALTERNATIVES.get(last_social, result["message"])

    def finish():
        if s.interactive and not req.preview and result["model"] == "rules" and (not c.llm or live.enabled()):
            live.refine(result, req.text, bool(previous[0] or previous_poi), c)
        with lab.lock:
            running()
            lab.get(req.session_id)
            if req.preview:
                # Une correction orale doit retrouver le vol et le trajet initiaux.
                return result
            if s.interactive and seq != s.chat_turn:
                raise HTTPException(409, "SUPERSEDED")
            s.lang = result["lang"]
            if result["agent"] == "welcome":
                if s.interactive:
                    s.chat = remember(history, result)
                s.last_social = None if result["intent"] == last_social else result["intent"]
            elif result["intent"] == "service_choice":
                s.offered_pois = tuple(result["choices"])
            elif result.get("poi") not in offered:
                s.offered_pois = ()
            # Un refus ou un changement de destination retire la carte. Seul un
            # nouveau /route accepté autorise un transfert vers la seconde borne.
            if (
                (s.flight_code, s.flight_id) == previous
                and s.poi == previous_poi
                and (
                    result["assist"]
                    or result["poi"]
                    or result["intent"] in ("already_here", "service_choice")
                    or (previous[0] and selected is None)
                    or (
                        result["agent"] == "flight"
                        and (previous_poi or result["flight_code"] != selected)
                    )
                )
            ):
                s.flight_code = s.flight_id = s.poi = None
                s.route_memo = None
            lab.count("questions")
            lab.count("agent_" + result["agent"])
            lab.count("tokens", result["tokens"])
            if result["model"] != "rules":
                lab.count("model_calls")
            return result
    return result, finish, history, seq


@router.post("/assist")
def assist(req: Assist):
    return lab.request_help(req)


@router.post("/transfer")
def transfer(req: Transfer, request: Request):
    if request.app.state.web_demo and (req.outfit or not req.journey):
        raise HTTPException(403, "JOURNEY_ONLY")
    with lab.lock:
        running()
        return lab.issue(req)


@router.post("/forget")
def forget(req: Forget):
    return lab.forget(req.code)


@router.post("/resume")
def resume(req: Resume, request: Request):
    check_kiosk(req.kiosk)
    running()
    source, data = feed()
    with lab.lock:
        running()
        return lab.resume(req, data=data if source != "unavailable" else None,
                          simulation=source == "simulation",
                          interactive=request.app.state.interactive)


def _decode_handoff(raw):
    import re
    import zxingcpp
    from services.vision.engine import decode_jpeg
    from .schemas import QR_PATTERN

    frame = decode_jpeg(raw)
    codes = zxingcpp.read_barcodes(frame, formats=zxingcpp.BarcodeFormat.QRCode)
    if len(codes) == 1 and codes[0].valid and re.fullmatch(QR_PATTERN, codes[0].text):
        return codes[0].text
    return None


@router.post("/resume-qr")
async def resume_qr(request: Request):
    """Ne lit qu'un QR de reprise. Aucun OCR, aucune conservation d'image."""
    running()
    if not lab.settings.vision or not lab.settings.scan:
        raise HTTPException(409, "DISABLED")
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "JPEG_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 524288:
            raise HTTPException(413, "FRAME_SIZE")
        raw.extend(part)
    try:
        code = await run_in_threadpool(_decode_handoff, bytes(raw))
    except (ValueError, RuntimeError):
        raise HTTPException(422, "BAD_JPEG") from None
    return {"code": code}


async def _visitor_image(request):
    if not recognition_enabled(request):
        raise HTTPException(404)
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "JPEG_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 262144:
            raise HTTPException(413, "FRAME_SIZE")
        raw.extend(part)
    return bytes(raw)


async def _visitor_vision(work, *args):
    try:
        return await run_in_threadpool(work, *args)
    except BlockingIOError:
        raise HTTPException(429, "FRAME_PENDING") from None
    except ValueError:
        raise HTTPException(422, "INVALID_IMAGE") from None
    except RuntimeError:
        raise HTTPException(503, "FACE_MODEL") from None


@router.post("/visitor/save")
async def visitor_save(request: Request, consent: Literal["yes"], lang: Lang = "fr",
                       x_session_id: str | None = Header(None)):
    """Après un accord distinct du trajet. L'image sert au calcul puis disparaît."""
    from services.vision.visitor import enrol

    raw = await _visitor_image(request)
    if not x_session_id:
        raise HTTPException(401, "SESSION_REQUIRED")
    lab.get(x_session_id)
    look = await _visitor_vision(enrol, raw)
    if look is None:
        return {"visitor": None}
    with lab.lock:
        running()
        return lab.enrol(x_session_id, lang, look)


@router.get("/visitor/expected")
def visitor_expected(request: Request, kiosk: Kiosk):
    """Éviter d'envoyer une image quand personne n'est attendu à cette borne."""
    check_kiosk(kiosk)
    return {"expected": recognition_enabled(request) and bool(lab.expected(kiosk))}


@router.post("/visitor/recognise")
async def visitor_recognise(request: Request, kiosk: Kiosk):
    from services.vision.visitor import recognise

    check_kiosk(kiosk)
    raw = await _visitor_image(request)
    match = await _visitor_vision(recognise, raw, lab.expected(kiosk))
    running()
    trip = lab.visitor_trip(match[0]) if match else None
    if trip:
        lab.count("visitors_by_" + match[1])
    return trip or {"visitor": None}


@router.post("/visitor/answer")
def visitor_answer(req: VisitorAnswer, request: Request):
    check_kiosk(req.kiosk)
    if not recognition_enabled(request):
        raise HTTPException(404)
    source, data = feed() if req.accepted else (None, None)
    with lab.lock:
        running()
        return lab.visitor_answer(
            req.visitor, req.kiosk, req.accepted, data=data if source != "unavailable" else None,
            simulation=source == "simulation", interactive=request.app.state.interactive)


@router.post("/visitor/forget")
def visitor_forget(req: VisitorKey):
    return lab.forget_visitor(req.visitor)


@router.post("/vision/reset")
def reset(req: Session):
    with lab.lock:
        lab.get(req.session_id).reset()
        return {"ok": True}


@router.post("/vision/code")
def scan_code(req: TicketCode) -> dict[str, str | None]:
    """Lire un code du lecteur 2D. Seul le choix confirmé sur /route engage le guidage."""
    from services.vision.ticket import parse_ticket

    with lab.lock:
        running()
        lab.get(req.session_id, touch=False)
        if not lab.settings.vision or not lab.settings.scan:
            raise HTTPException(409, "DISABLED")
        candidate, method = parse_ticket(req.code)
        if method == "match":
            active = lab.settings.match
            return {
                "flight_code": None,
                "match_id": candidate if active and candidate == active.event_id else None,
            }
        if candidate:
            lab.count("ticket_candidates")
        return {"flight_code": candidate}


def _attention(s, sid, epoch, raw, outfit, age_opt_in=False):
    import cv2

    from services.vision.attention import Attention
    from services.vision.engine import decode_jpeg
    from services.vision.outfit import consensus, signature
    from services.vision.jersey import JerseyObservation

    with lab.lock:
        running()
        if s.flight_code or s.poi or s.pass_code or s.engines.get("greeted"):
            raise HTTPException(409, "ACTIVE_SESSION")
        tracker = s.engines.get("attention")
        match = lab.settings.match
        revision = lab.revision
        jersey = s.engines.pop("jersey", None)
        if not (match and match.jersey):
            jersey = None
        elif not jersey or jersey.colours != match:
            jersey = JerseyObservation(match)
        samples = list(s.engines.get("swatches", ())) if outfit else []
    if tracker is None:
        try:
            tracker = Attention()
        except (OSError, RuntimeError, ValueError, cv2.error):
            raise HTTPException(503, "FACE_MODEL") from None
    try:
        frame = decode_jpeg(raw)
        event = tracker.observe(frame)
        if event["state"] != "waiting" and not event["ready"]:
            samples.clear()
        elif outfit:
            samples = [*samples[-2:], signature(frame, tracker.face_box)]
        colors = consensus(samples) if event["ready"] and outfit else None
        side = jersey.compare(frame, tracker.face_box, event, event["elapsed_ms"] / 1000) if jersey else None
        comfort = False
        if event["ready"] and age_opt_in and _age_demo(lab.settings):
            from essai_age import suggest_comfort
            comfort = suggest_comfort(frame, tracker.face_box)
    except (ValueError, OverflowError, cv2.error):
        tracker.reset()
        with lab.lock:
            s.engines.pop("swatches", None)
        raise HTTPException(422, "INVALID_IMAGE") from None
    with lab.lock:
        running()
        if lab.get(sid, touch=False).epoch != epoch or s.flight_code or s.poi:
            raise HTTPException(409, "RESET")
        s.last = time.monotonic()
        lab.count("attention_frames")
        hint = False
        if event["ready"]:
            if lab.revision == revision:
                if side:
                    event["jersey_hint"] = {"event_id": match.event_id, "side": side}
                if comfort and _age_demo(lab.settings):
                    event["comfort_hint"] = True
            # Fin de capture. Éliminer modèle, géométrie et échantillons.
            s.engines.pop("attention", None)
            s.engines.pop("swatches", None)
            s.engines["greeted"] = True
            if s.kiosk == "B01":
                s.colors = colors
            elif outfit:
                # Fréquence des invitations, sans estimation de l'identité.
                lab.count("outfit_trials")
                hint = bool(colors and lab.hint(colors))
                if hint:
                    lab.count("outfit_hints")
            lab.count("greetings")
        else:
            if jersey and lab.revision == revision:
                s.engines["jersey"] = jersey
            s.engines["attention"] = tracker
            s.engines["swatches"] = samples
        return {**event, "hint": hint, "outfit": bool(s.colors)}


def _analyse(sid, role, scan, raw, attention=False, outfit=False, age_opt_in=False):
    from services.vision import Engine

    s = lab.get(sid, touch=False)
    if not s.frame_lock.acquire(blocking=False):
        raise HTTPException(429, "FRAME_PENDING")
    try:
        with lab.lock:
            epoch = s.epoch
            cfg = lab.settings
            running()
            if not cfg.vision or (scan and (not cfg.scan or role != "kiosk")):
                raise HTTPException(409, "DISABLED")
            if (attention and (scan or role != "kiosk")) or ((outfit or age_opt_in) and not attention):
                raise HTTPException(409, "FRAME_MODE")
            engine = s.engines.get(role)
        begin = time.monotonic()
        if attention:
            event = _attention(s, sid, epoch, raw, outfit, age_opt_in)
            with lab.lock:
                lab.delays.append((time.monotonic() - begin) * 1000)
            return event
        if engine is None:
            engine = Engine(role, cfg.model, cfg.threshold)
        try:
            result = engine.jpeg(raw, scan=scan)
        except ValueError:
            raise HTTPException(422, "INVALID_IMAGE") from None
        with lab.lock:
            running()
            if lab.get(sid, touch=False).epoch != epoch:
                raise HTTPException(409, "RESET")
            if "match_id" in result:
                # Un changement d'affiche pendant le décodage invalide ce billet.
                active = lab.settings.match
                if not active or active != cfg.match or result["match_id"] != active.event_id:
                    result["match_id"] = None
            s.engines[role] = engine
            lab.delays.append((time.monotonic() - begin) * 1000)
            lab.observe(result, "browser")
            if result["flight_code"]:
                lab.count("ticket_candidates")
            if not scan and cfg.model != engine.model:
                lab.count("fallback_frames")
            return result
    finally:
        s.frame_lock.release()


@router.post("/transcribe")
async def transcribe(request: Request, lang: Lang = "fr", x_session_id: str | None = Header(None),
                     preview: bool = False, partial: bool = False,
                     language_mode: Literal["auto", "fixed"] | None = None):
    if not request.app.state.interactive:
        raise HTTPException(404)
    if not x_session_id:
        raise HTTPException(401, "SESSION_REQUIRED")
    lab.get(x_session_id, touch=False)
    running()
    if not lab.settings.voice or not speech.available():
        raise HTTPException(503, "VOICE_UNAVAILABLE")
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "PCM_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 320000:
            raise HTTPException(413, "AUDIO_SIZE")
        raw.extend(part)
    if len(raw) < 9600 or len(raw) % 2:
        raise HTTPException(422, "INVALID_AUDIO")
    # En mode automatique chaque demande est transcrite sans traduction.
    source_language = "auto" if language_mode == "auto" else lang
    if partial:
        if preview:
            raise HTTPException(422, "PARTIAL_ONLY")
        text = await run_in_threadpool(speech.recognize, raw, source_language, partial=True)
    else:
        text = await run_in_threadpool(speech.recognize, raw, source_language)
    lab.get(x_session_id, touch=False)
    running()
    # Regrouper la transcription et la lecture sans engagement. Les commandes
    # du micro ne passent jamais par le moteur de dialogue.
    result = {"text": str(text)}
    if isinstance(text, speech.UncertainTranscript):
        result["uncertain"] = True
    if preview and 0 < len(text.strip()) <= 500 and normalize(text) not in {
        "stop", "arrete", "arretez", "arreter", "terminer", "fin de conversation",
        "fin de la conversation", "stop listening", "parar", "توقف", "حبس",
    }:
        # L'indice est interne. Il ne provient ni du client ni d'un ancien tour.
        hint = (text.speech_language
                if language_mode == "auto" and isinstance(text, speech.DetectedTranscript) else None)
        result["preview"] = await run_in_threadpool(
            ask, Ask(session_id=x_session_id, lang=lang, text=result["text"], preview=True, language_mode=language_mode),
            speech_language=hint,
        )
    return result


@router.post("/vision/proximity")
async def proximity(request: Request, kits: str | None = None, framing: bool = False):
    """Veille distincte du comptage et indépendante des sessions voyageurs."""
    if not request.app.state.interactive:
        raise HTTPException(404)
    running()
    if not lab.settings.vision:
        raise HTTPException(409, "DISABLED")
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "JPEG_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 131072:
            raise HTTPException(413, "FRAME_SIZE")
        raw.extend(part)
    from services.vision.proximity import detect_zone

    try:
        options = {"framing": True} if framing else {}
        if kits is not None:
            if not kits or len(kits) > 7:
                raise ValueError
            result = await run_in_threadpool(detect_zone, bytes(raw), kits, **options)
        else:
            zone = await run_in_threadpool(detect_zone, bytes(raw), **options)
            result = zone if isinstance(zone, dict) else {"zone": zone}
    except BlockingIOError:
        raise HTTPException(429, "FRAME_PENDING") from None
    except ValueError:
        raise HTTPException(422, "INVALID_IMAGE") from None
    except RuntimeError:
        raise HTTPException(503, "FACE_MODEL") from None
    running()
    if not lab.settings.vision:
        raise HTTPException(409, "DISABLED")
    return result


@router.post("/vision/frame")
async def video(
    request: Request,
    role: Role = "kiosk",
    scan: bool = False,
    x_session_id: str | None = Header(None),
    attention: bool = False,
    outfit: bool = False,
    age_opt_in: bool = False,
):
    if request.app.state.interactive and (role != "kiosk" or attention or outfit or age_opt_in):
        raise HTTPException(403, "FRAME_MODE")
    sid = x_session_id
    if not sid:
        raise HTTPException(401, "SESSION_REQUIRED")
    lab.get(sid, touch=False)
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "JPEG_ONLY")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > (524288 if request.app.state.interactive else 2097152):
            raise HTTPException(413, "FRAME_SIZE")
        raw.extend(part)
    return await run_in_threadpool(
        _analyse, sid, role, scan, bytes(raw), attention, outfit, age_opt_in
    )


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


@router.post("/route-qr")
def route_qr(req: commerce.Memo):
    with lab.lock:
        running()
        session = lab.get(req.session_id)
        route = commerce.current(lab, session)
        verify_flight = session.flight_id and not session.simulated_route
    # Ne pas bloquer l'assistance pendant une requête FIDS.
    if verify_flight:
        source, data = feed()
    with lab.lock:
        running()
        session = lab.get(req.session_id)
        if commerce.current(lab, session) is not route:
            raise HTTPException(409, "ROUTE_CHANGED")
        if verify_flight:
            matches = [f for f in display_flights(data) if f["code"] == session.flight_code]
            if (source != "fids" or len(matches) != 1 or matches[0]["state"] != "PLANNED"
                    or matches[0]["id"] != route["flight_id"] or matches[0]["gate_id"] != route["gate_id"]
                    or datetime.fromisoformat(matches[0]["boarding_at"]) != datetime.fromisoformat(route["boarding_at"])):
                session.route_memo = None
                raise HTTPException(409, "ROUTE_CHANGED")
        text = commerce.itinerary(lab, req)
        link = commerce.share(lab, req.lang, text) if not verify_flight else None
    if link:
        return {"image": commerce.png(link), "url": link}
    return {"image": commerce.png(text)}


@router.get("/itinerary/{token}", response_class=HTMLResponse)
def phone_itinerary(token: str):
    with lab.lock:
        return commerce.phone_page(lab, token)


@router.post("/coupon")
def coupon(req: commerce.Issue):
    with lab.lock:
        running()
        receipt = commerce.issue(lab, req)
    return commerce.encode(receipt)


@router.get("/merchant", response_class=HTMLResponse)
def merchant():
    return commerce.MERCHANT_PAGE


@router.post("/merchant/coupon/{operation}")
def merchant_coupon(operation: str, req: commerce.Present, authorization: str | None = Header(None)):
    commerce.merchant_auth(authorization)
    return check_coupon(operation, req)


@ops.post("/coupon/{operation}")
def check_coupon(operation: str, req: commerce.Present):
    if operation not in ("verify", "redeem"):
        raise HTTPException(404, "UNKNOWN_OPERATION")
    with lab.lock:
        running()
        return commerce.inspect(lab, req.code, redeem=operation == "redeem")


@ops.get("/films")
def list_films():
    return {"enabled": lab.settings.guidance, "films": inventory()}


@ops.get("/overview")
def overview():
    snapshot = lab.snapshot()
    return {
        **snapshot,
        "llm": policy(snapshot["settings"]),
        "edges": sorted(EDGES),
        "kits": KITS,
        "feed": feed()[0],
        "available": {
            k: bool(os.environ.get("RIHLA_" + k))
            for k in ("RTSP_URL", "YOLO_ONNX", "LLM_URL", "FIDS_URL")
        },
        "ocr": bool(which("tesseract")),
        "simulation": True,
    }


@ops.get("/match-ticket/{event_id}.png")
def match_ticket(event_id: str):
    """Exemple sans identifiant personnel, limité à la rencontre publiée."""
    with lab.lock:
        match = lab.settings.match
        if not match or match.event_id != event_id or lab.settings.alert != "off":
            raise HTTPException(404, "MATCH_NOT_ACTIVE")
    return Response(_demo_ticket("RIHLA:MATCH:" + event_id), media_type="image/png")


@ops.post("/config")
def configure(req: Settings, if_match: str | None = Header(None)):
    cfg = policy(req.model_dump())
    if req.llm_model and req.llm_model not in cfg.models:
        raise HTTPException(409, "MODEL_NOT_ALLOWED")
    if req.llm and not cfg.configured:
        raise HTTPException(409, "NO_LLM")
    if req.model == "yolo" and not os.getenv("RIHLA_YOLO_ONNX"):
        raise HTTPException(409, "NO_YOLO")
    return lab.configure(req, expected=if_match)


@ops.post("/llm/test")
def test_arbitration(req: ArbitrationTest = ArbitrationTest()):
    result = probe_llm(policy(lab.settings.model_dump()))
    if result["status"] in {"ok", "fallback"}:
        with lab.lock:
            lab.count("model_calls")
            lab.count("tokens", result["tokens"])
    return result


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


@router.post("/realtime")
async def start_realtime(request: Request, x_session_id: str = Header()):
    if not realtime.enabled(request) or not lab.settings.voice:
        raise HTTPException(403, "VOICE_DISABLED")
    if request.headers.get("content-type") != "application/sdp":
        raise HTTPException(415, "SDP")
    running()
    lab.get(x_session_id)
    preferred = request.headers.get("X-Rihla-Voice")
    style = preferred if preferred in realtime.VOICES else lab.settings.voice_style
    return await realtime.connect(await request.body(), style)
