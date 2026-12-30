"""Entrées typées de la borne et de la console locale."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .kiosks import Kiosk
from .navigation import COFFEE_MIN, EDGES, POIS, PRIORITY_MIN, SHOPPING_MIN

Lang = Literal["fr", "en", "ar", "es", "ma"]
Role = Literal["kiosk", "corridor"]
Code = Annotated[str, Field(pattern=r"^[A-Z0-9]{2,8}$")]
Label = Annotated[str, Field(min_length=1, max_length=70, pattern=r"^[^<>\x00-\x1f]+$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Open(Strict):
    kiosk: Kiosk
    lang: Lang = "fr"


class Session(Strict):
    session_id: str = Field(min_length=16, max_length=80)


class TicketCode(Session):
    # Un BCBP contient des champs de largeur fixe, espaces de remplissage compris.
    model_config = ConfigDict(str_strip_whitespace=False)
    code: str = Field(min_length=1, max_length=4096, repr=False)


class Route(Session):
    flight_code: Code | None = None
    flight_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9._-]{1,64}$")
    poi: str | None = None
    busy: bool = False
    coffee: bool = False
    shop: bool = False
    stay: bool = False
    accessible: bool = False

    @model_validator(mode="after")
    def check_route(self):
        if sum((self.coffee, self.shop, self.stay)) > 1:
            raise ValueError("Choisir une seule activité")
        if (self.shop or self.stay) and not self.flight_code:
            raise ValueError("Un vol est nécessaire pour calculer le temps disponible")
        if self.flight_id is not None and not self.flight_code:
            raise ValueError("Identifiant sans numéro de vol")
        if bool(self.flight_code) == bool(self.poi) or (
            self.poi is not None
            and self.poi
            not in {p["id"] for p in POIS}
            | {"gate.A01", "gate.A03", "gate.B04", "node.checkin"}
        ):
            raise ValueError("Choisir un vol ou un service")
        return self


class Ask(Session):
    language_mode: Literal["auto", "fixed"] | None = None
    preview: bool = False  # Analyser avant accord sans changer de destination.
    text: str = Field(min_length=1, max_length=500)
    lang: Lang = "fr"


class Assist(Session):
    kind: Literal["lost_child", "medical", "staff"]


class Transfer(Session):
    lang: Lang | None = None
    journey: bool = False
    remember: bool = False
    large: bool = False
    slow: bool = False
    contrast: bool = False
    seated: bool = False
    audio: bool = False
    outfit: bool = False

    @model_validator(mode="after")
    def explicit_opt_in(self):
        if self.outfit and not self.remember:
            raise ValueError("Accord de reprise longue requis")
        return self


QR_PATTERN = r"NOURIA1:[A-Za-z0-9_-]{32}"
PassCode = Annotated[str, Field(pattern=rf"^([0-9]{{6}}|[0-9]{{12}}|{QR_PATTERN})$", repr=False)]


class Resume(Strict):
    kiosk: Kiosk
    code: PassCode


class Forget(Strict):
    code: PassCode


class VisitorKey(Strict):
    visitor: str = Field(pattern=r"^[A-Za-z0-9_-]{24}$", repr=False)


class VisitorAnswer(VisitorKey):
    kiosk: Kiosk
    accepted: bool


class Match(Strict):
    team: Label
    opponent: Label
    stadium: Label
    city: Label
    time: Label
    event_id: str = Field(default="MATCH01", pattern=r"^[A-Z0-9]{2,16}$")
    phase: Literal["upcoming", "live", "finished"] = "upcoming"
    team_score: int | None = Field(default=None, ge=0, le=99)
    opponent_score: int | None = Field(default=None, ge=0, le=99)
    team_color: str = Field(default="#C1272D", pattern=r"^#[0-9A-Fa-f]{6}$")
    opponent_color: str = Field(default="#1559B7", pattern=r"^#[0-9A-Fa-f]{6}$")
    team_accent: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    opponent_accent: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    jersey: bool = False

    @model_validator(mode="after")
    def check_score(self):
        if self.team.casefold() == self.opponent.casefold():
            raise ValueError("Deux équipes distinctes sont requises")
        if self.phase == "upcoming" and self.team_score is not None:
            raise ValueError("Score avant le début du match")
        if (self.team_score is None) != (self.opponent_score is None):
            raise ValueError("Saisir les deux scores ensemble")
        if self.phase == "finished" and self.team_score is None:
            raise ValueError("Le résultat final est obligatoire")
        return self


QuarterTurn = Annotated[int, Field(ge=0, le=270, multiple_of=90)]


class Orientation(Strict):
    """Angle horaire du passager face à chaque écran sur le plan de référence."""

    B01: QuarterTurn = 0
    B02: QuarterTurn = 0
    B03: QuarterTurn = 0


class ZoneLabels(Strict):
    B01: Label = "Hall d’accueil"
    B02: Label = "Formalités"
    B03: Label = "Galerie B"
    CENTRAL: Label = "Passage central"


class Agents(Strict):
    commercial: bool = True
    baggage: bool = True
    transport: bool = True
    connection: bool = True
    checkin: bool = True


class ArbitrationTest(Strict):
    """Aucun texte ni paramètre de connexion fourni par la console."""


class Settings(Strict):
    priority_minutes: int = Field(default=PRIORITY_MIN, ge=0, le=20)
    coffee_minutes: int = Field(default=COFFEE_MIN, ge=25, le=90)
    shopping_minutes: int = Field(default=SHOPPING_MIN, ge=30, le=120)
    coupon_minutes: int = Field(default=15, ge=1, le=60)
    idle_fps: int = Field(default=2, ge=1, le=5)
    active_fps: int = Field(default=8, ge=2, le=15)
    threshold: int = Field(default=3, ge=1, le=40)
    model: Literal["motion", "yolo"] = "motion"
    llm: bool = False
    llm_model: str | None = Field(default=None, min_length=1, max_length=128)
    llm_effort: Literal["low", "medium", "high"] = "low"
    llm_calls_per_min: int | None = Field(default=None, ge=1, le=60)
    llm_max_tokens: int = Field(default=256, ge=16, le=1024)
    agents: Agents = Field(default_factory=Agents)
    voice: bool = True
    voice_style: Literal["marin", "coral", "shimmer", "male", "original", "system"] = "marin"
    voice_rate: int = Field(default=100, ge=75, le=120)
    gestures: bool = True
    comfort: bool = True
    offer_comfort: bool = False
    zellige: int = Field(default=5, ge=0, le=6)
    presence_ms: int = Field(default=400, ge=200, le=2000)
    guidance: bool = True
    vision: bool = True
    scan: bool = True
    force_busy: bool = False
    alert: Literal["off", "staff", "paused"] = "off"
    closed: list[str] = Field(default_factory=list, max_length=len(EDGES))
    ad: str = Field(default="", max_length=180, pattern=r"^[^<>\x00-\x1f]*$")
    ad_flight: Code | None = None
    match: Match | None = None
    events: list[Match] = Field(default_factory=list, max_length=12)
    zone_labels: ZoneLabels = Field(default_factory=ZoneLabels)
    orientation: Orientation = Field(default_factory=Orientation)
    arrow_seconds: int = Field(default=3, ge=0, le=12)
    arrow_size: int = Field(default=100, ge=60, le=125)

    @field_validator("arrow_seconds")
    @classmethod
    def cue_duration(cls, seconds: int) -> int:
        # Les profils précédents acceptaient toutes les durées de 1 à 12 s.
        # Conserver le choix automatique ou manuel lors de leur chargement.
        return 3 if seconds else 0

    @model_validator(mode="after")
    def check_config(self):
        ids = [m.event_id for m in self.events]
        if self.match:
            ids.append(self.match.event_id)
        if len(ids) > 12 or len(set(ids)) != len(ids):
            raise ValueError("Douze matchs au plus avec des codes distincts")
        if self.idle_fps > self.active_fps or not set(self.closed).issubset(EDGES):
            raise ValueError("Cadences ou passages incorrects")
        return self


class Source(Strict):
    source: Literal["usb", "rtsp", "01", "02", "03", "off"]
    role: Role
    kiosk: Kiosk = "B01"

    @model_validator(mode="after")
    def check_zone(self):
        if self.source in ("01", "02", "03") and (self.role == "corridor") != (
            self.source == "03"
        ):
            raise ValueError("Le couloir utilise 03, la borne 01 ou 02")
        return self
