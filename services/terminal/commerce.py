"""Bons et mémo de trajet locaux. Les transactions sont sérialisées par le verrou de Lab."""

import base64
from dataclasses import dataclass
from datetime import UTC, datetime
import hmac
from html import escape
from io import BytesIO
import os
import re
import secrets
import time
from typing import Literal

from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from pydantic import Field
import qrcode

from .schemas import Session, Strict


MERCHANTS = {"coffee": "Café Atlas", "shop": "Boutique Atlas"}
KEY = secrets.token_bytes(32)


class Issue(Session):
    merchant: Literal["coffee", "shop"]


class Memo(Session):
    lang: Literal["fr", "en", "ar", "ma", "es"] = "fr"


class Present(Strict):
    code: str = Field(min_length=1, max_length=512, repr=False)


def png(text):
    stream = BytesIO()
    qrcode.make(text, box_size=8, border=4).save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


@dataclass
class Coupon:
    merchant: str
    expiration: int
    until: float
    used: bool = False

    def expired(self):
        return time.time() >= self.expiration or time.monotonic() >= self.until

    def signature(self, ref):
        body = f"RIHLA:v2:{ref}:{self.merchant}:{self.expiration}:10:family"
        tag = hmac.digest(KEY, body.encode(), "sha256")[:12]
        return base64.b32encode(tag).decode("ascii").rstrip("=")

    def receipt(self, ref):
        return dict(
            simulation=True, merchant=self.merchant, label=MERCHANTS[self.merchant],
            discount_percent=10, family=True, expires_at=self.expiration,
            code=ref + "-" + self.signature(ref)
        )


def live_campaign(lab):
    return (not os.environ.get("RIHLA_FIDS_URL") and lab.settings.agents.commercial
            and lab.settings.alert == "off")


def remember_route(lab, session, result, is_demo):
    """Seul un trajet autorisé peut créer un bon. Ne pas faire confiance au client."""
    session.route_memo = None
    if result["decision"] != "GUIDE":
        return
    p = result["payload"]
    if is_demo and live_campaign(lab) and p.get("margin_min", 0) >= max(1, lab.settings.priority_minutes):
        if p.get("advice") == "SHOP_SELECTED" and p.get("offer"):
            p["coupon"] = "shop"
        elif p.get("advice") == "PAUSE_SELECTED":
            p["coupon"] = "coffee"
    ttl = 60
    if "valid_until" in result:
        ttl = min(ttl, (datetime.fromisoformat(result["valid_until"]) -
                        datetime.fromisoformat(result["as_of"])).total_seconds())
    session.route_memo = (time.monotonic() + ttl, lab.revision, lab.busy(), p)


def current(lab, session):
    if session.route_memo:
        until, version, busy, p = session.route_memo
        if (time.monotonic() < until and version == lab.revision and busy == lab.busy()
                and session.flight_id == p.get("flight_id")):
            return p
    raise HTTPException(409, "ROUTE_CHANGED")


def issue(lab, req):
    session = lab.get(req.session_id)
    p = current(lab, session)
    if not live_campaign(lab) or p.get("coupon") != req.merchant:
        raise HTTPException(409, "NO_COUPON")
    ref = session.coupon_refs.get(req.merchant)
    if ref is not None:
        # Recalcul du trajet ou double clic : ne jamais multiplier les bons.
        prior = lab.coupons.get(ref)
        if not prior or prior.used or prior.expired():
            raise HTTPException(409, "COUPON_CLOSED")
        return prior.receipt(ref)
    lab.clean()
    if len(lab.coupons) >= 1024:
        raise HTTPException(429, "COUPON_CAPACITY")
    ref = secrets.token_hex(6).upper()
    while ref in lab.coupons:
        ref = secrets.token_hex(6).upper()
    seconds = 60 * min(lab.settings.coupon_minutes, p["margin_min"])
    coupon = Coupon(req.merchant, int(time.time()) + seconds, time.monotonic() + seconds)
    lab.coupons[ref] = coupon
    session.coupon_refs[req.merchant] = ref
    lab.count("coupon_issued")
    return coupon.receipt(ref)


def coupon_text(receipt):
    when = datetime.fromtimestamp(receipt["expires_at"], UTC).strftime("%d/%m/%Y %H:%M:%S UTC")
    # Les lecteurs clavier terminent sur Retour. Le bon est donc sur une seule ligne.
    label = receipt["label"].replace("é", "e")
    return f"{receipt['code']} | DEMO NourIA | {label} | -10% famille | {when}"


def encode(receipt):
    return {**receipt, "image": png(coupon_text(receipt))}


def inspect(lab, code, *, redeem=False):
    if not live_campaign(lab):
        raise HTTPException(409, "CAMPAIGN_CLOSED")
    match = re.fullmatch(r"([A-F0-9]{12})-([A-Z2-7]{20})(?: \| .*)?", code.upper())
    ref = match[1] if match else ""
    coupon = lab.coupons.get(ref)
    if (not coupon or not hmac.compare_digest(match[2], coupon.signature(ref))
            or coupon.expired()):
        raise HTTPException(410, "UNKNOWN_OR_EXPIRED")
    if " | " in code and code.upper() != coupon_text(coupon.receipt(ref)).upper():
        raise HTTPException(410, "UNKNOWN_OR_EXPIRED")
    if coupon.used:
        raise HTTPException(409, "ALREADY_USED")
    if redeem:
        coupon.used = True
    lab.count("coupon_redeemed" if redeem else "coupon_checked")
    return {**coupon.receipt(ref), "used": coupon.used}


def merchant_auth(authorization):
    key = os.environ.get("RIHLA_MERCHANT_TOKEN", "")
    if not key:
        key = os.environ.get("RIHLA_ADMIN_TOKEN", "")
    if len(key) < 16 or not secrets.compare_digest(
            (authorization or "").encode(), ("Bearer " + key).encode()):
        raise HTTPException(401, "MERCHANT_LOCKED")


# Ne pas inclure de numéro de vol, de code de reprise ou d'identifiant de session.
PATH_LABELS = {
    "node.central": ("Centre", "Central", "الوسط", "Centro"),
    "node.east": ("Est", "East", "الشرق", "Este"),
    "node.hallA": ("Galerie A", "Hall A", "صالة A", "Galería A"),
    "node.hallB": ("Galerie B", "Hall B", "صالة B", "Galería B"),
    "node.checkin": ("Formalités", "Check-in", "التسجيل", "Facturación"),
    "poi.help": ("Information", "Information", "الاستقبال", "Información"),
    "poi.wc": ("Toilettes", "Restrooms", "المراحيض", "Baños"),
    "poi.prayer": ("Salle de prière", "Prayer room", "قاعة الصلاة", "Sala de oración"),
    "poi.cafe": ("Café", "Café", "المقهى", "Café"),
    "poi.train": ("Gare", "Train", "محطة القطار", "Tren"),
    "gate": ("Porte", "Gate", "البوابة", "Puerta"),
    "demo": ("Simulation · Vérifier les écrans", "Demo · Check airport screens",
             "تجربة · راجع الشاشات", "Simulación · Verifique las pantallas"),
    "left": ("Gauche", "Left", "يسار", "Izquierda"),
    "straight": ("Tout droit", "Straight", "مباشرة", "Recto"),
    "right": ("Droite", "Right", "يمين", "Derecha"),
    "back": ("Demi-tour", "Turn back", "استدر", "Media vuelta"),
}


DARIJA_PATH = {
    "node.central": "الوسط", "node.east": "الشرق", "node.checkin": "التسجيل",
    "poi.help": "الاستعلامات", "poi.wc": "الطواليط", "poi.prayer": "المصلّى",
    "poi.cafe": "القهوة", "poi.train": "محطة التران",
    "demo": "تجربة · تأكّد من الشاشات", "left": "على ليسر", "straight": "نيشان",
    "right": "على ليمن", "back": "دور ورجع",
}


def first_turn(turn, degrees):
    """Même repère physique que l'animation de départ dans arrow.js."""
    compass = ("straight", "right", "back", "left")
    return compass[(compass.index(turn) - degrees // 90) % 4]


def route_minutes(count: int, lang: str) -> str:
    """Durées positives du mémo, accordées comme routeMinutes dans labels.js."""
    if lang not in {"ar", "ma"}:
        return f"{count} min"
    if count == 1:
        return "دقيقة"
    if count == 2:
        return "جوج دقايق" if lang == "ma" else "دقيقتان"
    plural = "دقايق" if lang == "ma" else "دقائق"
    return f"{count} {plural if 3 <= count % 100 <= 10 else 'دقيقة'}"


def itinerary(lab, req):
    session = lab.get(req.session_id)
    plan = current(lab, session)
    orientation = getattr(lab.settings.orientation, session.kiosk)
    pos = {"fr": 0, "en": 1, "es": 3}.get(req.lang, 2)

    def label(key):
        if key.startswith("gate."):
            return PATH_LABELS["gate"][pos] + " " + key[5:]
        if req.lang == "ma" and key in DARIJA_PATH:
            return DARIJA_PATH[key]
        return PATH_LABELS[key][pos]

    lines = [f"NourIA · {session.kiosk} · {route_minutes(plan['duration_min'], req.lang)}", label("demo")]
    for index, step in enumerate(plan["steps"]):
        if plan["pause_min"] and step["from"] == (
                "poi.cafe" if plan["advice"] == "PAUSE_SELECTED" else "node.checkin"):
            lines.append(f"Atlas · {route_minutes(plan['pause_min'], req.lang)}")
        turn = step["turn"] if index else first_turn(step["turn"], orientation)
        lines.append(f"{label(turn)} · {label(step['to'])} · {route_minutes(step['minutes'], req.lang)}")
    lab.count("route_qr")
    return "\n".join(lines)


@dataclass(frozen=True)
class RouteLink:
    expires: float
    revision: int
    busy: bool
    lang: str
    text: str


def share(lab, lang, text):
    # L'origine publique est configurée par l'exploitant, jamais dérivée des
    # en-têtes HTTP. Sans domaine HTTPS, garder le mémo hors ligne.
    host = os.getenv("NOURIA_ROUTE_HOST")
    if host is None:
        host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
        if not re.fullmatch(r"[a-z0-9-]+\.onrender\.com", host):
            return None
    if (len(host) > 253 or not re.fullmatch(
            r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
            or len(lab.route_links) >= 1024):
        return None
    token = secrets.token_urlsafe(18)
    lab.route_links[token] = RouteLink(time.monotonic() + 900, lab.revision, lab.busy(), lang, text)
    return f"https://{host}/v2/itinerary/{token}"


def phone_page(lab, token):
    link = lab.route_links.get(token)
    if (not link or link.expires <= time.monotonic() or link.revision != lab.revision
            or lab.settings.alert != "off" or link.busy != lab.busy()):
        lab.route_links.pop(token, None)
        return HTMLResponse("<meta charset=utf-8><title>NourIA</title><h1>NourIA</h1>"
                            "<p>Itinéraire indisponible · Route unavailable · المسار غير متاح · Ruta no disponible</p>",
                            status_code=410)
    heading, notice, *steps = map(escape, link.text.splitlines())
    lang = "ar-MA" if link.lang == "ma" else link.lang
    direction = "rtl" if link.lang in {"ar", "ma"} else "ltr"
    items = "".join(f"<li>{step}</li>" for step in steps)
    return f"""<!doctype html>
<html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>{heading}</title>
<style>
body {{background:#faf8f1;color:#103d33;margin:auto;padding:1.3rem;max-width:34rem;font:1.1rem/1.5 system-ui}}
h1 {{font-size:1.5rem}} p {{color:#745217}} ol {{padding:0;list-style-position:inside}}
li {{padding:1rem;margin:.75rem 0;background:white;border-radius:1rem;border:1px solid #d5e5de}}
li::marker {{color:#03644c;font-weight:bold}} li:last-child {{background:#dfefe6;font-weight:bold}}
</style></head><body><main><h1>{heading}</h1><p>{notice}</p><ol>{items}</ol></main></body></html>"""


MERCHANT_PAGE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NourIA · Contrôle des bons</title>
<link rel="stylesheet" href="/commerce.css">
<script type="module" src="/commerce.js"></script>
</head>
<body id="couponDesk">
<main>
  <small>NourIA · EXERCICE DE CAISSE</small>
  <h1>Contrôle des bons</h1>
  <p>Aucune remise réelle. Vérifiez le commerce indiqué avant toute validation.</p>
  <label>Clé du poste<input id="deskKey" type="password" autocomplete="off"></label>
  <form id="deskForm">
    <label>Code du bon<input id="deskCode" required maxlength="512" autocomplete="off"
         placeholder="Lecture USB ou saisie du code" spellcheck="false"></label>
    <video id="deskVideo" autoplay muted playsinline hidden></video>
    <button id="deskCamera" type="button">Scanner le QR</button>
    <button type="submit">Vérifier</button>
  </form>
  <p id="deskStatus" role="status"></p>
  <button id="deskRedeem" hidden>Confirmer l’utilisation unique</button>
  <button id="deskClear">Effacer et verrouiller</button>
</main>
</body>
</html>"""
