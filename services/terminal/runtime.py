"""État du site. Seuls les trajets réutilisables peuvent être persistés sur option."""

import os
import secrets
import threading
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

from . import zone_flows
from .handoff_store import HandoffStore
from .kiosks import ORIGINS
from .navigation import navigate
from .schemas import Settings


SESSIONS_PER_KIOSK = 32


def advance_demo(data, minutes):
    """Seul le jeu de données fictif a une horloge figée entre les bornes."""
    if not minutes:
        return data
    clock = datetime.fromisoformat(data["clock"]) + timedelta(minutes=minutes)
    return {**data, "clock": clock.isoformat().replace("+00:00", "Z")}


@dataclass(frozen=True, slots=True)
class Handoff:
    until: float  # Deuxième horloge pour le cas d'une machine mise en veille.
    lang: str
    flight: str | None
    flight_id: str | None
    poi: str | None
    accessible: bool
    large: bool
    audio: bool
    remember: bool
    colors: tuple[str, str] | None
    origin: str
    nodes: tuple[str, ...]
    slow: bool
    contrast: bool
    seated: bool
    qr_key: str | None = field(repr=False)
    demo_minutes: dict[str, int] = field(default_factory=dict)

    def on_path(self, kiosk, data, settings):
        origin = ORIGINS[kiosk]
        if not data or origin not in self.nodes:
            return False
        # Vérifier le tronçon restant, pas seulement la position de la borne.
        # Un détour, une porte fermée ou une arrivée tardive excluent le message rassurant.
        current = navigate(data, kiosk, self.flight, self.poi, False, False, self.accessible,
                           settings.closed, priority_minutes=settings.priority_minutes)
        p = current["payload"]
        return (current["decision"] == "GUIDE"
                and p.get("flight_id") == self.flight_id
                and p.get("timing") != "LATE"
                and tuple(p["node_ids"]) == self.nodes[self.nodes.index(origin):])


@dataclass
class Visitor:
    """Profil accepté par le voyageur. En mémoire seulement, une heure au plus."""

    expires: float
    until: float
    session: str
    saved: Handoff
    look: object = field(repr=False)
    seen: set = field(default_factory=set)


@dataclass
class Journey:
    kiosk: str
    lang: str
    last: float = field(default_factory=time.monotonic)
    flight_code: str | None = None
    flight_id: str | None = None
    accessible: bool = False
    poi: str | None = None
    colors: tuple[str, str] | None = None
    pass_code: str | None = field(default=None, repr=False)
    consumed: tuple[str, ...] = field(default=(), repr=False)
    engines: dict = field(default_factory=dict)
    frame_lock: threading.Lock = field(default_factory=threading.Lock)
    epoch: int = 0
    assist: dict = field(default_factory=dict)
    interactive: bool = False
    offered_pois: tuple[str, ...] = ()
    last_social: str | None = None
    chat: tuple[dict[str, str], ...] = field(default=(), repr=False)
    chat_turn: int = 0
    route_memo: tuple | None = None
    demo_minutes: int = 0
    simulated_route: bool = False
    coupon_refs: dict = field(default_factory=dict)

    def demo_arrivals(self):
        if not self.simulated_route or not self.route_memo:
            return {}
        payload = self.route_memo[3]
        elapsed = self.demo_minutes
        arrivals = {}
        for step in payload["steps"]:
            if step["from"] in ("poi.cafe", payload.get("offer", {}).get("stop")):
                elapsed += payload["pause_min"]
            elapsed += step["minutes"]
            if step["to"] in ORIGINS.values():
                arrivals[step["to"]] = elapsed
        return arrivals

    def reset(self, clear_outfit=False):
        if clear_outfit:
            self.colors = None
        self.engines.clear()
        self.epoch += 1


class Lab:
    def __init__(self):
        self.lock = threading.RLock()
        self.control = threading.Lock()
        self.settings = Settings()
        self.store = None
        self.sessions = {}
        path = os.getenv("NOURIA_HANDOFF_DB")
        self.handoffs = HandoffStore(path) if path else None
        self.passes = self.handoffs.load(Handoff) if self.handoffs else {}
        self.visitors = {}
        self.coupons = {}
        self.route_links = {}
        # Erreurs de code par borne : une faute de frappe à B02 ne bloque pas B03.
        self.errors = defaultdict(lambda: deque(maxlen=8))
        self.all_errors = deque(maxlen=16)
        self.requests = {}
        self.captures = {}
        self.latest = {}
        self.totals = Counter()
        self.minutes = {}
        self.zone_minutes = defaultdict(zone_flows.ZoneMinute)
        self.birth = time.monotonic()
        self.cpu = time.process_time()
        self.delays = deque(maxlen=256)
        # Un onglet antérieur au redémarrage ne peut pas écraser le profil relu.
        self.revision = secrets.randbits(48)

    def clean(self):
        now = time.monotonic()
        with self.lock:
            for token, link in list(self.route_links.items()):
                if link.expires <= now:
                    del self.route_links[token]
            for ref, coupon in list(self.coupons.items()):
                if coupon.expired():
                    del self.coupons[ref]
            for key, s in list(self.sessions.items()):
                if now - s.last > 120:
                    del self.sessions[key]
                    self.totals["expired"] += 1
            for key, (expiration, saved) in list(self.passes.items()):
                if now >= expiration or time.time() >= saved.until:
                    self._remove(key)
            for key, visitor in list(self.visitors.items()):
                if now >= visitor.expires or time.time() >= visitor.until:
                    del self.visitors[key]
            for key, item in list(self.requests.items()):
                if now - item["since"] > 1800:
                    del self.requests[key]
            for key, item in self.latest.items():
                if now - item["at"] > 4:
                    # L'âge du signal reste utile au diagnostic tant que la
                    # source est affectée, même sans mesure d'occupation valide.
                    self.latest[key] = {"at": item["at"]}
            current = int(time.time() // 60)
            for key in list(self.minutes):
                if not current - 59 <= key <= current:
                    del self.minutes[key]
                    self.zone_minutes.pop(key, None)

    def _record(self, values):
        # Tous les compteurs d'une même image portent la même minute UTC.
        minute = int(time.time() // 60)
        self.totals.update(values)
        self.minutes.setdefault(minute, Counter()).update(values)
        return minute

    def count(self, key, n=1):
        with self.lock:
            self._record({key: n})

    def new(self, kiosk, lang):
        with self.lock:
            self.clean()
            # Préserver les places des autres bornes même si une borne est saturée.
            if (len(self.sessions) >= SESSIONS_PER_KIOSK * len(ORIGINS)
                    or sum(s.kiosk == kiosk for s in self.sessions.values()) >= SESSIONS_PER_KIOSK):
                raise HTTPException(429, "CAPACITY")
            sid = secrets.token_urlsafe(24)
            self.sessions[sid] = Journey(kiosk=kiosk, lang=lang)
            minute = self._record({"sessions": 1})
            self.zone_minutes[minute].sessions[kiosk] += 1
            return sid

    def get(self, sid, touch=True):
        with self.lock:
            s = self.sessions.get(sid)
            if s and s.pass_code and not self._valid(s.pass_code):
                self._remove(s.pass_code)
                s = None
            if not s or time.monotonic() - s.last > 120:
                self.sessions.pop(sid, None)
                raise HTTPException(410, "SESSION_ENDED")
            if touch:
                s.last = time.monotonic()
            return s

    def _valid(self, code):
        item = self.passes.get(code)
        return bool(item and time.monotonic() < item[0] and time.time() < item[1].until)

    def _index(self, code):
        return self.handoffs.digest(code) if self.handoffs else code

    def _resolve(self, code):
        key = self._index(code)
        if code.startswith("NOURIA1:"):
            return next((k for k, (_, p) in self.passes.items() if p.qr_key == key), "")
        return key

    def _remove(self, code, *, persist=True):
        if self.handoffs and persist and code in self.passes:
            self.handoffs.replace(code)
        self.passes.pop(code, None)
        for sid, session in list(self.sessions.items()):
            if session.pass_code == code:
                del self.sessions[sid]

    def hint(self, colors):
        # Une intersection de couleurs ne permet jamais d'accéder au trajet.
        with self.lock:
            self.clean()
            return bool(
                colors and sum(p.colors == colors for _, p in self.passes.values()) == 1
            )

    def _snapshot(self, s, ttl, lang=None, **options):
        return Handoff(**{
            "until": time.time() + ttl, "lang": lang or s.lang,
            "flight": s.flight_code, "flight_id": s.flight_id, "poi": s.poi,
            "accessible": s.accessible, "origin": s.kiosk,
            "nodes": tuple(s.route_memo[3]["node_ids"]) if s.route_memo else (),
            "large": False, "slow": False, "contrast": False, "seated": False, "audio": False,
            "remember": False, "colors": None, "qr_key": None, **options})

    # Une heure suffit pour rejoindre la porte. Au-delà, le profil disparaît.
    VISITOR_TTL = 3600
    VISITORS = 64

    def enrol(self, sid, lang, look):
        """Associer un profil accepté au trajet en cours. Un seul profil par personne."""
        from services.vision.visitor import same_face

        with self.lock:
            self.clean()
            s = self.get(sid)
            if s.kiosk == "B03" or not (s.flight_code or s.poi):
                raise HTTPException(409, "NO_TRANSFER")
            # Un nouveau trajet remplace l'ancien, y compris depuis une autre borne.
            for key, visitor in list(self.visitors.items()):
                if visitor.session == sid or same_face(visitor.look, look):
                    del self.visitors[key]
            if len(self.visitors) >= self.VISITORS:
                raise HTTPException(429, "CAPACITY")
            key = secrets.token_urlsafe(18)
            self.visitors[key] = Visitor(
                time.monotonic() + self.VISITOR_TTL, time.time() + self.VISITOR_TTL, sid,
                self._snapshot(s, self.VISITOR_TTL, lang, demo_minutes=s.demo_arrivals()), look)
            self.count("visitors_saved")
            # Effacer à l'heure dite, même si plus aucune borne n'appelle le serveur.
            timer = threading.Timer(self.VISITOR_TTL + 1, self.clean)
            timer.daemon = True
            timer.start()
            return {"visitor": key, "expires_in": self.VISITOR_TTL}

    def expected(self, kiosk):
        """Profils venant d'une borne précédente et pas encore accueillis ici."""
        with self.lock:
            self.clean()
            return {key: v.look for key, v in self.visitors.items()
                    if v.saved.origin < kiosk and kiosk not in v.seen}

    def visitor_trip(self, key):
        with self.lock:
            visitor = self.visitors.get(key)
            if not visitor:
                return None
            saved = visitor.saved
            self.count("visitors_recognised")
            return {"visitor": key, "from": saved.origin, "lang": saved.lang, "poi": saved.poi,
                    "flight_code": saved.flight}

    def visitor_answer(self, key, kiosk, accepted, **options):
        with self.lock:
            self.clean()
            visitor = self.visitors.get(key)
            if not visitor or visitor.saved.origin >= kiosk or kiosk in visitor.seen:
                raise HTTPException(404, "UNKNOWN_VISITOR")
            if not accepted:
                del self.visitors[key]
                self.count("visitors_refused")
                return {"ok": True}
            from .schemas import Resume

            # Même reprise qu'avec un code, à usage unique et jamais affiché.
            code = f"{secrets.randbelow(10**12):012d}"
            self.passes[self._index(code)] = (time.monotonic() + 30, visitor.saved)
            result = self.resume(Resume(kiosk=kiosk, code=code), **options)
            visitor.seen.add(kiosk)
            return {**result, "visitor_expires_in": max(0, int(visitor.expires - time.monotonic()))}

    def forget_visitor(self, key):
        with self.lock:
            self.visitors.pop(key, None)
            return {"ok": True}

    def issue(self, req):
        from .commerce import png

        with self.lock:
            self.clean()
            s = self.get(req.session_id)
            valid_target = (s.flight_code and s.flight_id) or ((req.remember or req.journey) and s.poi)
            if (s.kiosk != "B01" and not (s.kiosk == "B02" and req.journey)) or not valid_target:
                raise HTTPException(409, "NO_TRANSFER")
            if len(self.passes) >= 128 or (
                req.remember and sum(p.remember for _, p in self.passes.values()) >= 96
            ):
                raise HTTPException(429, "CAPACITY")
            ttl, digits = (43200, 12) if req.remember else (180, 6)
            if req.journey:
                ttl = 3600
            qr = "NOURIA1:" + secrets.token_urlsafe(24) if req.journey else None
            image = png(qr) if qr else None
            while True:
                code = f"{secrets.randbelow(10**digits):0{digits}d}"
                key = self._index(code)
                if key not in self.passes and all(key not in j.consumed for j in self.sessions.values()):
                    break
            saved = self._snapshot(
                s, ttl, req.lang,
                large=req.remember and req.large,
                slow=req.remember and req.slow,
                contrast=req.remember and req.contrast,
                seated=req.remember and req.seated,
                audio=req.remember and req.audio and self.settings.voice,
                remember=req.remember,
                colors=s.colors if req.outfit and self.settings.vision else None,
                qr_key=self._index(qr) if qr else None,
                demo_minutes=s.demo_arrivals() if req.journey else {},
            )
            if self.handoffs and (s.pass_code or (req.journey and req.remember)):
                self.handoffs.replace(s.pass_code, key, saved)
            if s.pass_code:
                self._remove(s.pass_code, persist=False)
            self.passes[key] = (time.monotonic() + ttl, saved)
            self.sessions.pop(req.session_id, None)
            self.count("issued")
            return {"code": code, "expires_in": ttl, "outfit": bool(saved.colors),
                    **({"image": image} if image else {})}

    def forget(self, code):
        with self.lock:
            self._remove(self._resolve(code))
            # Un code à usage unique déjà consommé n'autorise plus de reprise.
            # Son détenteur peut néanmoins fermer la session encore ouverte.
            key = self._index(code)
            for sid, session in list(self.sessions.items()):
                if key in session.consumed:
                    del self.sessions[sid]
            # Idempotent, y compris pour un code déjà supprimé ou expiré.
            return {"ok": True}

    def resume(self, req, *, data=None, interactive=False, simulation=False):
        with self.lock:
            self.clean()
            now = time.monotonic()
            errors = self.errors[req.kiosk]
            if ((len(errors) >= 8 and now - errors[0] < 60)
                    or (len(self.all_errors) >= 16 and now - self.all_errors[0] < 60)):
                raise HTTPException(429, "WAIT")
            code = self._resolve(req.code)
            if not self._valid(code) or req.kiosk <= self.passes[code][1].origin:
                errors.append(now)
                self.all_errors.append(now)
                raise HTTPException(404, "INVALID_CODE")
            expiry, saved = self.passes[code]
            minutes = saved.demo_minutes.get(ORIGINS[req.kiosk], 0) if simulation else 0
            data = advance_demo(data, minutes)
            on_path = saved.on_path(req.kiosk, data, self.settings)
            sid = self.new(req.kiosk, saved.lang)
            # Une création peut nettoyer les codes, ou échouer à capacité maximale.
            if not self._valid(code):
                self._remove(code)
                del self.sessions[sid]
                self.count("expired")
                raise HTTPException(404, "INVALID_CODE")
            s = self.sessions[sid]
            if saved.remember:
                # Une seule session active, sans repousser l'échéance initiale.
                for old, session in list(self.sessions.items()):
                    if session.pass_code == code:
                        del self.sessions[old]
                s.pass_code = code
            else:
                del self.passes[code]
                s.consumed = (code, saved.qr_key) if saved.qr_key else (code,)
            s.interactive = interactive
            s.demo_minutes = minutes
            s.flight_code = saved.flight
            s.flight_id = saved.flight_id
            s.poi = saved.poi
            s.accessible = saved.accessible
            self.count("resumes")
            return {
                "session_id": sid,
                "lang": s.lang,
                "flight_code": s.flight_code,
                "gate_id": saved.nodes[-1] if saved.nodes else None,
                "flight_id": s.flight_id,
                "poi": s.poi,
                "accessible": s.accessible,
                "large": saved.large,
                "slow": saved.slow,
                "contrast": saved.contrast,
                "seated": saved.seated,
                "on_path": on_path,
                "remaining_nodes": saved.nodes[saved.nodes.index(ORIGINS[req.kiosk]):] if on_path else (),
                "simulated_clock": data["clock"] if minutes else None,
                "audio": saved.audio and self.settings.voice,
                "remember": saved.remember,
                "remaining_ms": max(
                    0,
                    int(
                        1000 * min(expiry - time.monotonic(), saved.until - time.time())
                    ),
                ),
            }

    def request_help(self, req):
        with self.lock:
            s = self.get(req.session_id)
            # Le bouton tactile suit la même règle que l’aide demandée par écrit.
            if req.kind in ("lost_child", "medical"):
                s.flight_code = s.flight_id = s.poi = s.route_memo = None
            ref = s.assist.get(req.kind)
            if ref not in self.requests:
                if len(self.requests) >= 100:
                    raise HTTPException(429, "QUEUE_FULL")
                ref = secrets.token_hex(4).upper()
                s.assist[req.kind] = ref
                self.requests[ref] = {
                    "reference": ref,
                    "kind": req.kind,
                    "kiosk": s.kiosk,
                    "since": time.monotonic(),
                    "time": datetime.now(UTC).isoformat(),
                }
                self.count("assists")
            return {"reference": ref, "delivered": False, "channel": "local_demo"}

    def observe(self, sample, source):
        with self.lock:
            values = {source + "_frames": 1}
            for key in ("entries", "exits"):
                values[source + "_" + key] = int(sample.get(key, 0))
            if sample.get("busy"):
                values[source + "_busy_frames"] = 1
            return self._record(values)

    def background(self, key):
        with self.lock:
            v = self.latest.get(key, {})
            return v if time.monotonic() - v.get("at", -100) <= 4 else {}

    def busy(self):
        return self.settings.force_busy or bool(self.background("corridor").get("busy"))

    def stop(self, role):
        with self.lock:
            previous = self.captures.pop(role, None)
            self.latest.pop(role, None)
        if previous:
            previous[0].stop()

    def start(self, req):
        from services.vision import Capture, Engine

        with self.control:
            cfg = self.settings
            role = req.role
            if req.source != "off":
                if not cfg.vision or cfg.alert != "off":
                    raise HTTPException(409, "VISION_DISABLED")
                if req.source == "rtsp" and not os.getenv("RIHLA_RTSP_URL"):
                    raise HTTPException(409, "NO_RTSP")
                if any(
                    key != role and item[1].source == req.source
                    for key, item in self.captures.items()
                ):
                    raise HTTPException(409, "DEVICE_IN_USE")
            self.stop(role)
            if req.source == "off":
                return {"status": "stopped"}

            def publish(sample):
                with self.lock:
                    if self.captures.get(role, (None,))[0] is not cap:
                        return
                    # Seules les captures serveur de présence / circulation
                    # alimentent les zones. Ni navigateur, ni lecture de billet.
                    if sample.get("model") not in ("motion", "yolo"):
                        return
                    minute = self.observe(sample, "sensor")
                    self.zone_minutes[minute].observe(req, sample)
                    self.latest[role] = {
                        k: sample.get(k) for k in ("present", "count", "busy", "model")
                    }
                    self.latest[role].update(at=time.monotonic(), kiosk=req.kiosk)

            try:
                engine = Engine(role=role, model=cfg.model, threshold=cfg.threshold)
                cap = Capture(
                    source=req.source,
                    engine=engine,
                    publish=publish,
                    idle_fps=cfg.idle_fps,
                    active_fps=cfg.active_fps,
                )
                cap.configure_jersey(cfg.match)
                with self.lock:
                    self.captures[role] = (cap, req)
                cap.start()
                return cap.status()
            except (OSError, RuntimeError, ValueError, OverflowError):
                self.stop(role)
                raise HTTPException(409, "CAMERA_UNAVAILABLE") from None

    def configure(self, cfg, expected=None):
        with self.control:
            with self.lock:
                if expected is not None and expected != str(self.revision):
                    raise HTTPException(409, "CONFIG_CHANGED")
                if self.store:
                    try:
                        self.store.write(cfg)
                    except OSError:
                        raise HTTPException(503, "CONFIG_WRITE_FAILED") from None
                previous = self.settings
                self.settings = cfg
                self.revision += 1
                if "kiosk" in self.captures:
                    self.captures["kiosk"][0].configure_jersey(
                        cfg.match if cfg.vision and cfg.alert == "off" else None
                    )
                if cfg.alert != previous.alert:
                    if self.handoffs:
                        self.handoffs.clear()
                    self.sessions.clear()
                    self.passes.clear()
                if cfg.alert != previous.alert or not cfg.vision:
                    self.visitors.clear()
                reset = any(
                    getattr(previous, k) != getattr(cfg, k)
                    for k in (
                        "vision",
                        "scan",
                        "model",
                        "threshold",
                        "idle_fps",
                        "active_fps",
                        "alert",
                    )
                )
                if reset:
                    for s in self.sessions.values():
                        s.reset(clear_outfit=True)
            if reset:
                for role in list(self.captures):
                    self.stop(role)
            return {"revision": self.revision, "restart_sources": reset}

    def snapshot(self):
        with self.lock:
            self.clean()
            elapsed = max(0.001, time.monotonic() - self.birth)
            minute = int(time.time() // 60)
            delays = sorted(self.delays)
            states = {
                k: {**cap.status(), "kiosk": req.kiosk, "last": self.background(k)}
                for k, (cap, req) in self.captures.items()
            }
            return {
                "uptime_s": round(elapsed),
                "active_sessions": len(self.sessions),
                "saved_journeys": sum(p.remember for _, p in self.passes.values()),
                "settings": self.settings.model_dump(),
                "persistent": self.store is not None,
                "revision": self.revision,
                "cpu_cores": round((time.process_time() - self.cpu) / elapsed, 3),
                "p95_ms": round(delays[int((len(delays) - 1) * 0.95)], 1)
                if delays
                else None,
                "sources": states,
                "zones": zone_flows.snapshot(
                    self.zone_minutes,
                    minute,
                    states,
                    self.latest,
                    enabled=self.settings.vision and self.settings.alert == "off",
                ),
                "totals": dict(self.totals),
                "series": [
                    {"minute": k, **self.minutes.get(k, {})}
                    for k in range(minute - 59, minute + 1)
                ],
                "requests": [
                    {k: v for k, v in item.items() if k != "since"}
                    for item in self.requests.values()
                ],
            }


lab = Lab()
