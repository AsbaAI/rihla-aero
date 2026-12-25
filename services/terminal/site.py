"""Plan d'intégration d'un niveau. Toutes les liaisons sont orientées et explicites."""
from collections import defaultdict
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.core.routing import shortest

Language = Literal["fr", "en", "ar", "es", "ma"]
Name = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[^\x00-\x1f\x7f]+$")]
Identifier = Annotated[str, Field(pattern=r"^(node\.[a-z0-9_]{1,30}|poi\.(wc|prayer|help|pharmacy|cafe|train)|gate\.[A-Z0-9]{1,8})$")]
Coordinate = Annotated[int, Field(ge=0, le=100)]
KioskId = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9]{1,11}$")]
BEARINGS = ("north", "east", "south", "west")
TURNS = ("straight", "right", "back", "left")


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Point(Strict):
    x: Coordinate
    y: Coordinate
    names: dict[Language, Name]

    @model_validator(mode="after")
    def translations(self):
        if len(self.names) != 5:
            raise ValueError("Un nom est requis dans chacune des cinq langues")
        return self


class Link(Strict):
    origin: Identifier
    destination: Identifier
    minutes: int = Field(ge=1, le=60)
    step_free: bool
    open: bool


class Kiosk(Strict):
    origin: Identifier
    facing: Literal["north", "east", "south", "west"]


def bearing(a, b):
    if a.x == b.x and a.y != b.y:
        return 0 if b.y < a.y else 2
    if a.y == b.y and a.x != b.x:
        return 1 if b.x > a.x else 3
    raise ValueError("Chaque segment doit être horizontal ou vertical et non nul")


class Site(Strict):
    version: Literal["1"]
    airport: str = Field(pattern="^[A-Z]{3}$")
    timezone: Name
    revision: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,48}$")
    flights: bool
    reserve_min: int = Field(ge=0, le=120)
    kiosks: dict[KioskId, Kiosk] = Field(min_length=1, max_length=64)
    points: dict[Identifier, Point] = Field(min_length=2, max_length=512)
    links: list[Link] = Field(min_length=1, max_length=2048)

    @model_validator(mode="after")
    def validate_graph(self):
        if len({(p.x, p.y) for p in self.points.values()}) != len(self.points):
            raise ValueError("Coordonnées en double")
        pairs = set()
        for link in self.links:
            a, b = link.origin, link.destination
            if a not in self.points or b not in self.points or (a, b) in pairs:
                raise ValueError("Liaison inconnue ou dupliquée")
            bearing(self.points[a], self.points[b])
            pairs.add((a, b))
        for kiosk in self.kiosks.values():
            if kiosk.origin not in self.points or not kiosk.origin.startswith("node."):
                raise ValueError("Origine de borne inconnue")
            if not self.route(kiosk, "poi.help", True):
                raise ValueError("Le point information doit rester accessible sans escalier")
            if self.flights and not any(self.route(kiosk, key, False) for key in self.gates):
                raise ValueError("Le guidage des vols nécessite une porte accessible")
        return self

    @property
    def gates(self):
        return {key for key in self.points if key.startswith("gate.")}

    def route(self, kiosk, target, step_free):
        graph = defaultdict(list)
        for index, link in enumerate(self.links):
            if link.open and (not step_free or link.step_free):
                graph[link.origin].append((link.destination, link.minutes, index))
        path = shortest(graph, kiosk.origin, target)
        if not path:
            return None
        minutes, nodes, edges = path
        heading = BEARINGS.index(kiosk.facing)
        steps = []
        for edge in edges:
            segment = self.links[edge]
            direction = bearing(self.points[segment.origin], self.points[segment.destination])
            steps.append(dict(target=segment.destination, turn=TURNS[(direction - heading) % 4],
                              minutes=segment.minutes, step_free=segment.step_free))
            heading = direction
        return dict(target=target, minutes=minutes, nodes=nodes, steps=steps,
                    step_free=all(step["step_free"] for step in steps))
