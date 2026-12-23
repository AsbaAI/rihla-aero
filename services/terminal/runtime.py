"""État éphémère d'un unique serveur de laboratoire. Pas de fichier voyageur."""

from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
import secrets
import threading
import time

from fastapi import HTTPException

from .schemas import Settings


@dataclass
class Journey:
    kiosk: str
    lang: str
    last: float = field(default_factory=time.monotonic)
    flight_code: str | None = None
    flight_id: str | None = None
    accessible: bool = False
    engines: dict = field(default_factory=dict)
    frame_lock: threading.Lock = field(default_factory=threading.Lock)
    epoch: int = 0
    assist: dict = field(default_factory=dict)

    def reset(self):
        self.engines.clear()
        self.epoch += 1


class Lab:
    def __init__(self):
        self.lock = threading.RLock()
        self.control = threading.Lock()
        self.settings = Settings()
        self.sessions = {}
        self.passes = {}
        self.errors = deque(maxlen=8)
        self.requests = {}
        self.captures = {}
        self.latest = {}
        self.totals = Counter()
        self.minutes = {}
        self.birth = time.monotonic()
        self.cpu = time.process_time()
        self.delays = deque(maxlen=256)
        self.revision = 1

    def clean(self):
        now = time.monotonic()
        with self.lock:
            for key, s in list(self.sessions.items()):
                if now - s.last > 120:
                    del self.sessions[key]
                    self.totals["expired"] += 1
            for key, (expiration, *_) in list(self.passes.items()):
                if now >= expiration:
                    del self.passes[key]
            for key, item in list(self.requests.items()):
                if now - item["since"] > 1800:
                    del self.requests[key]
            for key, item in list(self.latest.items()):
                if now - item["at"] > 4:
                    del self.latest[key]
            for key in list(self.minutes):
                if key <= int(time.time() // 60) - 60:
                    del self.minutes[key]

    def count(self, key, n=1):
        with self.lock:
            self.totals[key] += n
            self.minutes.setdefault(int(time.time() // 60), Counter())[key] += n

    def new(self, kiosk, lang):
        with self.lock:
            self.clean()
            if len(self.sessions) >= 32:
                raise HTTPException(429, "CAPACITY")
            sid = secrets.token_urlsafe(24)
            self.sessions[sid] = Journey(kiosk=kiosk, lang=lang)
            self.count("sessions")
            return sid

    def get(self, sid, touch=True):
        with self.lock:
            s = self.sessions.get(sid)
            if not s or time.monotonic() - s.last > 120:
                self.sessions.pop(sid, None)
                raise HTTPException(410, "SESSION_ENDED")
            if touch:
                s.last = time.monotonic()
            return s

    def issue(self, sid):
        with self.lock:
            self.clean()
            s = self.get(sid)
            if s.kiosk != "B01" or not s.flight_code or not s.flight_id or len(self.passes) >= 128:
                raise HTTPException(409, "NO_TRANSFER")
            code = f"{secrets.randbelow(1000000):06d}"
            while code in self.passes:
                code = f"{secrets.randbelow(1000000):06d}"
            self.passes[code] = (
                time.monotonic() + 180, s.lang, s.flight_code, s.flight_id, s.accessible
            )
            del self.sessions[sid]
            self.count("issued")
            return {"code": code, "expires_in": 180}

    def resume(self, req):
        with self.lock:
            self.clean()
            now = time.monotonic()
            if len(self.errors) >= 8 and now - self.errors[0] < 60:
                raise HTTPException(429, "WAIT")
            if req.kiosk != "B02" or req.code not in self.passes:
                self.errors.append(now)
                raise HTTPException(404, "INVALID_CODE")
            expiry, lang, flight, flight_id, accessible = self.passes[req.code]
            sid = self.new(req.kiosk, lang)
            # new() nettoie aussi les codes. Ne pas consommer un code sur une erreur
            # de capacité ni conserver de session si la limite vient d'être franchie.
            if self.passes.pop(req.code, None) is None or time.monotonic() >= expiry:
                del self.sessions[sid]
                self.count("expired")
                raise HTTPException(404, "INVALID_CODE")
            self.sessions[sid].flight_code = flight
            self.sessions[sid].flight_id = flight_id
            self.sessions[sid].accessible = accessible
            self.count("resumes")
            return dict(session_id=sid, lang=lang, flight_code=flight, flight_id=flight_id,
                        accessible=accessible)

    def request_help(self, req):
        with self.lock:
            s = self.get(req.session_id)
            ref = s.assist.get(req.kind)
            if ref not in self.requests:
                if len(self.requests) >= 100:
                    raise HTTPException(429, "QUEUE_FULL")
                ref = secrets.token_hex(4).upper()
                s.assist[req.kind] = ref
                self.requests[ref] = dict(
                    reference=ref,
                    kind=req.kind,
                    kiosk=s.kiosk,
                    since=time.monotonic(),
                    time=datetime.now(timezone.utc).isoformat(),
                )
                self.count("assists")
            return dict(reference=ref, delivered=False, channel="local_demo")

    def observe(self, sample, source):
        with self.lock:
            self.count(source + "_frames")
            for key in ("entries", "exits"):
                self.count(source + "_" + key, int(sample.get(key, 0)))
            if sample.get("busy"):
                self.count(source + "_busy_frames")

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
                    key != role and item[1].source == req.source for key, item in self.captures.items()
                ):
                    raise HTTPException(409, "DEVICE_IN_USE")
            self.stop(role)
            if req.source == "off":
                return {"status": "stopped"}

            def publish(sample):
                with self.lock:
                    if self.captures.get(role, (None,))[0] is not cap:
                        return
                    self.observe(sample, "sensor")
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
                with self.lock:
                    self.captures[role] = (cap, req)
                cap.start()
                return cap.status()
            except Exception:
                self.stop(role)
                raise HTTPException(409, "CAMERA_UNAVAILABLE") from None

    def configure(self, cfg):
        with self.control:
            with self.lock:
                previous = self.settings
                self.settings = cfg
                self.revision += 1
                if cfg.alert != previous.alert:
                    self.sessions.clear()
                    self.passes.clear()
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
                        s.reset()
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
            return dict(
                uptime_s=round(elapsed),
                active_sessions=len(self.sessions),
                settings=self.settings.model_dump(),
                revision=self.revision,
                cpu_cores=round((time.process_time() - self.cpu) / elapsed, 3),
                p95_ms=round(delays[int((len(delays) - 1) * 0.95)], 1) if delays else None,
                sources=states,
                totals=dict(self.totals),
                series=[
                    {"minute": k, **self.minutes.get(k, {})} for k in range(minute - 59, minute + 1)
                ],
                requests=[
                    {k: v for k, v in item.items() if k != "since"} for item in self.requests.values()
                ],
            )


lab = Lab()
