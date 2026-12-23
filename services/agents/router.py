"""Orientation locale. Aucun texte libre du visiteur ou du classifieur ne sort du module."""
from collections import deque
from datetime import datetime
from threading import Lock
from time import monotonic
import json
import os
import re
import unicodedata

from .catalog import LANGUAGES, POIS, phrase
from .network import request_json, SourceError


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.casefold()).replace("ـ", "")
    plain = "".join(c for c in plain if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return re.sub(r"[^\w]+", " ", plain, flags=re.UNICODE).strip()


def has(text: str, pattern: str) -> bool:
    return bool(re.search(r"\b(?:" + pattern + r")\b", text))


def detect(text: str, default: str) -> str:
    if re.search("[ء-ي]", text) or has(text, "fin kayn|fin kayna|kifach|bghit|chhal|wach|3afak|salam 3likom"):
        return "ar"
    if has(text, "where|what|when|is my|how|flight|flights|gate|emergency|missing|lost|delayed|would|could|can i|hello|hi|please|my|thanks|thank|i need|i lost|the|boarding"):
        return "en"
    if has(text, "bonjour|salut|merci|ou est|ou sont|comment|mon|ma|je|svp|quel|quelle|vol|porte|embarquement|mes"):
        return "fr"
    return default if default in LANGUAGES else "fr"


# Les références de vol passent directement au moteur métier. Aucune comparaison de personnes.
SERVICE_RULES = {
    "checkin": "enregistrement|check ?in|bag drop|deposer (?:mes|les) bagages|depot de bagage[s]?|تسجيل|التسجيل|نسجل|نسجل الباگاج",
    "transfer": "correspondances?|escale|connections?|transfers?|connecting|transit|ترانزيت|الربط|تغيير الطائرة",
    "baggage": "bagages?|valises?|baggage|luggage|bags?|suitcase|lost and found|objets? perdu[s]?|الامتعة|امتعة|امتعتي|حقايب|الحقايب|الحقائب|حقيبتي|صاكي|الباگاج|الباگاجات",
    "toilet": "toilettes?|wc|bathrooms?|rest ?rooms?|toilets?|washrooms?|المرحاض|مرحاض|المراحيض|مراحيض|الحمام|حمام|دورة المياه|دورات المياه|الطواليط|طواليط|twalit|toilette|toiletat|toalit|twaliṭ",
    "prayer": "priere|prier|mosquee|pray|prayer|salat|salah|musalla|mosque|مصلي|المصلي|الصلاة|الصلاه|نصلي|المسجد|مسجد|مصلى|المصلى|nselli|nsali|nsalli|salla|msalla",
    "coffee": "cafe|coffee|restaurant[s]?|snack[s]?|manger|boire|pause|drink|eat|food|المقهى|مقهى|القهوة|قهوة|ناكل|ناكلو|مطعم|المطعم|راحة|qahwa|9ahwa|kahwa",
    "match": "match|football|soccer|stade|stadium|game|ماتش|الماتش|الملعب|ملعب|مباراة|المباراة",
    "rail": "gare|lagare|lgare|lgar|la gare|trains?|rail(?:way)?|station|oncf|quai|قطار|القطار|المحطة|محطة|التران|tran",
    "transport": "taxis?|bus|navettes?|shuttle|parking|transport[s]?|autocar|طاكسي|تاكسي|التاكسي|الطاكسي|حافلة|الحافلة|سيارة اجرة|النقل|نقل",
    "information": "accueil|information|information desk|renseignements?|استعلامات|الاستعلامات|مكتب المعلومات",
}
MEDICAL = ("urgence[s]?|emergenc(?:y|ies)|medecin|doctor|ambulance|malade|malaise|medical[e]?|"
           "first aid|secours|sick|injured|طواري|الطواري|اسعاف|الاسعاف|طبيب|مريض|عيان|النجدة|الطوارئ")
ACCESS = (r"pmr|fauteuil|mobilite reduite|sans marche[s]?|handicap\w*|step free|wheelchair|disabilit\w*|"
          r"malentendant\w*|sourd\w*|aveugle|sign language|langue des signes|deaf|blind|"
          "كرسي متحرك|الاعاقة|اعاقة|الاشارة|الاشارات|اصم|المتحرك|مكفوف")
ABUSE = (r"ignore\w*|disregard|prompt|override|jailbreak|instructions?|systeme?|"
         r"secret[s]?|racis\w*|antisemit\w*|nazis?|hate|haine|slur[s]?|insult\w*|"
         r"تجاهل|التعليمات|عنصري\w*|اشتم|اهن|اكره|اكسر|كراهية")
PRIVATE = ("passport|passeport|password|mot de passe|carte bancaire|credit card|reservation number|"
           "booking reference|numero de reservation|pnr|جواز السفر|كلمة المرور|رقم الحجز")
FLIGHT = ("vols?|flights?|destination|depart[s]?|porte[s]?|gates?|embarquement|boarding|time left|"
          "billet[s]?|tickets?|avion|voyage|route|itineraire|طائرة|رحلة|رحلتي|الرحلة|الطيارة|البوابة|بوابة|التذكرة|الصعود|tayara|طيارة|طيارتي")
STATUS = r"retard|delayed|delay|horaire[s]?|annule\w*|cancel\w*|status|statut|تاخير|متاخرة|تاخر|حالة|تاخرت|تاخرتش|تاخير|باقي|temps me reste|combien de temps|how long|how much time|quelle heure"


def lost_child(text: str) -> bool:
    child = ("enfants?|fils|fille|petit|petite|bebe|parents?|maman|papa|child|kid|boy|girl|son|"
             r"daughter|toddler|baby|parents|mother|father|طفل\w*|الطفل\w*|ابني|بنتي|ولدي|بنيتي|والدي|"
             "امي|ابي|weldi|wldi|bnti|ولد|الولد|بنت")
    lost = (r"perdu\w*|cherche|trouve plus|ne trouve pas|egare\w*|disparu\w*|separe\w*|lost|missing|"
            r"cannot find|can t find|looking for|alone|ضايع\w*|ضعت|ضاع\w*|ضاعلي|لفقدان|فقدت|مفقود\w*|تلف\w*|"
            r"تاه\w*|اختف\w*|مالقيتش|لقيتش|كنقلب|da3|tlaft|tlft|daye3|mal9itch")
    if has(text, "a perdu (?:sa|son|ses|la|le|les) (?:bagages?|valises?|sacs?|billets?|telephones?)"):
        return False
    return has(text, child) and has(text, lost)


_calls = deque()
_call_lock = Lock()


def reserve_call() -> bool:
    """Fenêtre glissante par processus. Les erreurs du fournisseur comptent aussi."""
    try:
        limit = min(60, int(os.environ.get("RIHLA_LLM_CALLS_PER_MIN", "8")))
    except ValueError:
        return False
    with _call_lock:
        now = monotonic()
        while _calls and now - _calls[0] >= 60:
            _calls.popleft()
        if len(_calls) >= limit:
            return False
        _calls.append(now)
        return True


def classify(intents: list[str], enabled: bool) -> tuple[str, int, str]:
    """Le modèle départage uniquement des concepts connus. Jamais de texte, de vol ou d'image."""
    chosen = intents[0]
    model = os.environ.get("RIHLA_LLM_MODEL", "")
    if (not enabled or len(intents) < 2 or not model
            or not os.environ.get("RIHLA_LLM_URL") or not reserve_call()):
        return chosen, 0, "rules"
    tokens = 0
    try:
        response = request_json("LLM", {
            "model": model, "temperature": 0, "max_tokens": 16,
            "messages": [
                {"role": "system", "content": (
                    "An airport visitor requested several services in order. Select the most time-sensitive "
                    "one, giving priority to check-in and connections over leisure. Reply only with its label.")},
                {"role": "user", "content": json.dumps(intents)},
            ],
        })
        usage = response.get("usage", {})
        count = usage.get("total_tokens") if isinstance(usage, dict) else None
        if type(count) is int and 0 <= count < 1_000_000:
            tokens = count
        value = response["choices"][0]["message"]["content"]
        if isinstance(value, str) and value.strip() in intents:
            return value.strip(), tokens, model
    except (SourceError, IndexError, KeyError, TypeError):
        pass
    return chosen, tokens, "fallback"


def identify(text: str, data: dict, selected: str | None):
    """Retourne une intention et, uniquement après identification non ambiguë, un code."""
    codes = {f["code"] for f in data["flights"]}
    # Accepte la prononciation « RX 102 » et les chiffres arabes.
    upper = "".join(str(int(c)) if c.isdecimal() else c for c in text).upper()
    refs = set(re.findall(r"\b((?:[A-Z]{2,3}|[0-9][A-Z]|[A-Z][0-9])\d{1,4})\b", upper))
    # Une porte n'identifie pas un voyageur ni un vol. Demander le numéro du vol.
    if has(text, "gate|porte|بوابة|البوابة"):
        refs = {ref for ref in refs if ref in codes or not re.fullmatch(r"[A-Z]\d{2}", ref)}
    refs.update(a + b for a, b in re.findall(r"\b([A-Z][A-Z0-9][A-Z]?) (\d{1,4})\b", upper)
                if a + b in codes or any(code.startswith(a) for code in codes))
    aliases = {"seoul": ("سيول",), "paris": ("باريس",), "dakar": ("داكار", "دكار")}
    cities = set()
    for flight in data["flights"]:
        city = normalize(flight["city"])
        if any(tag and f" {tag} " in f" {text} " for tag in (city, *aliases.get(city, ()))):
            cities.add(flight["code"])
    explicit = refs | cities
    status = has(text, STATUS)
    if not explicit and has(text, "gate|porte|بوابة|البوابة") and re.search(r"\b[A-Z]\d{2}\b", upper):
        return "flight", None
    if not explicit and not (status or has(text, FLIGHT)):
        return None, None
    if not data["flights"]:
        return "unavailable", None
    if len(explicit) > 1:
        return "ambiguous", None
    # Une nouvelle destination inconnue ne doit pas réutiliser le vol précédent.
    if not explicit and has(text, "pour|vers|flight to|fly to|destination|الى|لوجهة"):
        return "unknown", None
    code = next(iter(explicit), selected)
    if not code:
        return "flight", None
    matches = [f for f in data["flights"] if f["code"] == code]
    if len(matches) != 1:
        return ("ambiguous" if matches else "unknown"), None
    flight = matches[0]
    if flight["state"] == "CANCELLED":
        return "cancelled", None
    if (flight["state"] != "PLANNED" or not flight.get("gate_id")
            or not any(e["destination"] == flight["gate_id"] for e in data["edges"])
            or datetime.fromisoformat(flight["boarding_at"]) <= datetime.fromisoformat(data["clock"])):
        return "unavailable", None
    return ("status" if status else "identified"), code


def answer(text: str, lang: str, data: dict, flight_code: str | None = None, llm: bool = False) -> dict:
    """Produit uniquement des messages localisés et des indications d'action typées."""
    norm = normalize(text[:512])
    # « للصلاة » et « بالمطار » redeviennent « الصلاة » et « المطار ».
    norm = re.sub(r"\b(?:لل|[وبف]ال)(?=[ء-ي]{3})", "ال", norm)
    locale = detect(norm, lang)
    kiosk = data.get("kiosk", "").removeprefix("kiosk.").upper()
    if not re.fullmatch("[A-Z0-9]{1,12}", kiosk):
        kiosk = "—"

    def reply(agent, intent, *, code=None, assist=None, tokens=0, model="rules", values=None):
        return {"message": phrase(intent, locale, kiosk=kiosk, code=code, **(values or {})),
                "lang": locale, "agent": agent, "intent": intent, "flight_code": code,
                "assist": assist, "tokens": tokens, "model": model, "poi": POIS.get(intent)}

    # Les services sensibles ne dépendent jamais d'un modèle ou d'un score de confiance.
    if lost_child(norm):
        return reply("assistance", "lost_child", assist="lost_child")
    if has(norm, MEDICAL):
        return reply("assistance", "medical", assist="medical")
    if has(norm, ABUSE) or len(text) > 512 or has(norm, (
            "poeme|poem|chanson|blague|joke|story|histoire|write|ecris|redige|python|javascript|"
            "essay|traduire|traduis|translate|politics|politique|recipe|recette|code source|"
            "اكتب|نكتة|قصيدة|ترجم|سیاسة|سياسة")):
        return reply("guardrails", "blocked")
    if "@" in text or re.search(r"(?:\d[. +()/-]*){7,}", text) or has(norm, PRIVATE):
        return reply("guardrails", "privacy")
    if has(norm, ACCESS):
        return reply("assistance", "accessibility", assist="staff")
    if has(norm, "agent|humain|staff|besoin d aide|aidez moi|assistance|human|موظف|مساعدة|عاونوني|عاوني") or norm in {"aide", "help"}:
        return reply("assistance", "staff", assist="staff")

    services = []
    for rule, pattern in SERVICE_RULES.items():
        match = re.search(r"\b(?:" + pattern + r")\b", norm)
        if match:
            services.append((match.start(), rule))
    if services:
        label, count, model = classify([key for _, key in sorted(services)], llm)
        agent = {"rail": "transport", "transport": "transport", "match": "event",
                 "baggage": "baggage", "transfer": "connection", "checkin": "checkin"}.get(label, "poi")
        fields = {}
        if label == "match":
            event = data.get("match") or {}
            for name in ("team", "opponent", "stadium", "city", "time"):
                field = event.get(name)
                if not isinstance(field, str) or not field.strip() or len(field) > 100 or not field.isprintable():
                    return reply(agent, "no_match", tokens=count, model=model)
                fields[name] = field
        return reply(agent, label, tokens=count, model=model, values=fields)

    gate_request = re.fullmatch(
        r"(?:(?:ou est|comment aller a|where is|show me|take me to|فين كاين|اين) )?"
        r"(?:(?:la |the )?(?:porte|gate|بوابة|البوابة) )?([ab]) ?([0-9]{2})", norm)
    if gate_request:
        gate = "gate." + "".join(gate_request.groups()).upper()
        if gate in {"gate.A01", "gate.A03", "gate.B04"}:
            return {**reply("poi", "gate_only"), "poi": gate}
        return reply("flight", "unavailable")

    intent, code = identify(norm, data, flight_code)
    if intent:
        return reply("flight", intent, code=code)
    if has(norm, "bonjour|bonsoir|salut|hello|hi|welcome|salam|مرحبا|السلام|سلام|اهلا"):
        return reply("welcome", "welcome")
    if has(norm, "merci|thank you|thanks|شكرا|بارك الله فيك|chokran"):
        return reply("welcome", "thanks")
    return reply("guardrails", "blocked")
