"""Entrées typées de la borne et de la console locale."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .navigation import EDGES, POIS

Kiosk = Literal["B01", "B02"]
Lang = Literal["fr", "en", "ar"]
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
    text: str = Field(min_length=1, max_length=500)
    lang: Lang = "fr"


class Assist(Session):
    kind: Literal["lost_child", "medical", "staff"]


class Transfer(Session):
    lang: Lang | None = None
    remember: bool = False
    large: bool = False
    audio: bool = False
    outfit: bool = False

    @model_validator(mode="after")
    def explicit_opt_in(self):
        if self.outfit and not self.remember:
            raise ValueError("Accord de reprise longue requis")
        return self


class Resume(Strict):
    kiosk: Kiosk
    code: str = Field(pattern=r"^([0-9]{6}|[0-9]{12})$")


class Forget(Strict):
    code: str = Field(pattern=r"^[0-9]{12}$")


class Match(Strict):
    team: Label
    opponent: Label
    stadium: Label
    city: Label
    time: Label


class Settings(Strict):
    idle_fps: int = Field(default=2, ge=1, le=5)
    active_fps: int = Field(default=8, ge=2, le=15)
    threshold: int = Field(default=3, ge=1, le=40)
    model: Literal["motion", "yolo"] = "motion"
    llm: bool = False
    voice: bool = True
    guidance: bool = True
    vision: bool = True
    scan: bool = True
    force_busy: bool = False
    alert: Literal["off", "staff", "paused"] = "off"
    closed: list[str] = Field(default_factory=list, max_length=len(EDGES))
    ad: str = Field(default="", max_length=180, pattern=r"^[^<>\x00-\x1f]*$")
    ad_flight: Code | None = None
    match: Match | None = None

    @model_validator(mode="after")
    def check_config(self):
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
