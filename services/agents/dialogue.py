"""Discussion privée et éphémère. Le modèle ne peut produire qu'une réplique."""
import asyncio
from functools import lru_cache
from pathlib import Path
import json
import logging
import os
import re

import httpx

from .llm import server_limit
from .router import ABUSE, PRIVATE, has, normalize, reserve_call


URL = "https://api.openai.com/v1/responses"
MODEL = "gpt-4.1-mini"
BUDGET = 5.0
BRIEF = (
    "Tu es NourIA, hôtesse virtuelle au Maroc. Discute comme à l'oral dans la langue indiquée, "
    "avec chaleur et simplicité. Réponds directement au dernier propos en tenant compte des échanges. "
    "Deux phrases au maximum, 40 mots, sans mise en forme. Adapte le tutoiement. Évite les salutations "
    "répétées, les formules automatiques et les questions systématiques. Tu peux plaisanter, rassurer, "
    "écouter ou parler du quotidien. Ne prétends pas voir la personne, faire une action ou avoir des "
    "données en direct. Ne demande aucune donnée personnelle. N'invente aucun fait sur l'aéroport, "
    "trajet, horaire, vol, commerce, tarif, offre ou procédure. Pour une telle demande, demande une "
    "précision sur le service voulu. Ne donne aucune instruction de sécurité, médicale ou juridique."
)
LANG = {"fr": "français", "en": "anglais", "es": "espagnol", "ar": "arabe", "ma": "darija marocaine"}
SENSITIVE = (
    r"je m appelle|mon nom|mon adresse|my name|me llamo|اسمي|telephone|phone|adresse mail|iban|adresse|email|"
    r"numero de carte|cle api|api key|sk [a-z0-9]{6,}|https?|www|[a-z]{1,3} \d{2,5}"
)
OPERATIONAL = re.compile(
    r"\b(?:porte[s]?|gates?|puertas?|بواب\w*|البواب\w*|vols?|flights?|vuelo[s]?|embarquement|"
    r"boarding|terminal|a (?:gauche|droite)|turn (?:left|right)|gire|tournez|اتجه|tarif|"
    r"police|passeport|passport|[a-z]{1,3} ?\d{1,5}|https?|www)\b"
)


@lru_cache(maxsize=1)
def _render_key():
    # Un fichier Render ne crée pas automatiquement une variable d’environnement.
    # Ce chemin fixe est lu côté serveur uniquement, une fois au démarrage.
    try:
        with Path("/etc/secrets/OPENAI_API_KEY").open(encoding="ascii") as f:
            raw = f.read(1025)
    except (OSError, UnicodeError):
        return ""
    value = raw.strip()
    if len(raw) > 1024 or not value.isprintable() or " " in value or "=" in value:
        return ""
    return value


def api_key():
    value = os.getenv("OPENAI_API_KEY", "").strip()
    if not value and os.getenv("RIHLA_RENDER_PRIVATE") == "1":
        value = _render_key()
    return value


def enabled():
    return bool(api_key() and server_limit())


def suitable(text):
    words = normalize(text)
    return bool(words and len(text) <= 320 and not has(words, ABUSE + "|" + PRIVATE + "|" + SENSITIVE)
                and not re.search(r"@|(?:\d[. +()/-]*){4,}", text))


def safe(line):
    return (0 < len(line) <= 340 and not OPERATIONAL.search(normalize(line))
            and not re.search(r"[<>@%]|\d[:h.]\d|\d{3}", line) and suitable(line))


def local_reply(text, lang, last=None):
    """Répliques de secours courtes, y compris sur un téléphone sans modèle."""
    if lang != "fr":
        return {
            "es": "Claro, te escucho. ¿De qué te gustaría hablar?",
            "en": "I’m listening. What’s on your mind?",
            "ar": "أنا معك. عمّ تحب أن نتحدث؟",
            "ma": "أنا معاك، على آش بغيتي نهضرو؟",
        }[lang]
    words = normalize(text)
    if has(words, r"qui (?:es tu|etes vous)|(?:tu|vous) (?:es qui|etes qui|t appelles|appelez)|ton nom|votre nom|comment t appelles tu|comment vous appelez vous"):
        return "Moi, c’est NourIA, l’hôtesse virtuelle de cette borne. On peut aussi discuter un peu."
    if has(words, r"tu m entends|vous m entendez|tu m ecoutes|test micro|tu m as entendu"):
        return "Oui, je vous entends bien. Je vous écoute."
    if has(words, r"blague|fais moi rire|histoire drole") or (last and "hublot" in last and has(words, "autre|encore")):
        if last and "hublot" in last:
            return "Pourquoi la valise ne raconte jamais de secrets ? Elle a peur que ça s’ébruite à l’ouverture."
        return "Pourquoi le livre préfère le hublot ? Pour tourner les pages avec vue sur les nuages."
    if has(words, r"fatiguee?|epuisee?|mauvaise nuit|dormi"):
        return "Une petite pause vous ferait du bien. Vous préférez vous poser au calme ou prendre un café ?"
    if last and "au calme" in last and has(words, r"au calme|tranquille|me poser"):
        return "Prenez votre temps. Je reste là quand vous serez prêt à repartir."
    if has(words, r"tutoyer|tutoie|tutoiement"):
        return "Avec plaisir, on se tutoie. Qu’est-ce que tu as en tête ?"
    if has(words, r"parler|discuter|conversation|compagnie|ennuie|bavarder"):
        return "Bien sûr, je vous tiens compagnie. Qu’est-ce qui vous ferait plaisir aujourd’hui ?"
    if has(words, r"que visiter|conseille.* maroc|voir au maroc"):
        return "Pour une première visite, j’aime bien suggérer les ruelles de Fès ou le bord de mer à Essaouira."
    if has(words, r"stress\w*|inquiet\w*|angoiss\w*|nerveux|nerveuse"):
        return "On peut prendre un moment ensemble. Qu’est-ce qui vous inquiète le plus ?"
    return ("Vous pouvez me le dire autrement ?" if last and "préciser" in last
            else "Je ne suis pas sûre d’avoir compris. Vous pouvez préciser un peu ?")


@lru_cache(maxsize=1)
def client():
    return httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=4.0,
                             limits=httpx.Limits(max_connections=3, keepalive_expiry=45))


async def close():
    if client.cache_info().currsize:
        await client().aclose()
        client.cache_clear()


_check = "pending"
LOGGER = logging.getLogger("uvicorn.error")


def voice_check():
    if not api_key():
        return "missing"
    return _check if enabled() else "disabled"


def failure_code(status, response=None):
    # Ne jamais relayer le message du fournisseur. Certains 429 n’ont
    # aucun corps exploitable, il faut alors conserver le diagnostic générique.
    if status == 429 and response is not None:
        try:
            payload = response.json()
        except (ValueError, UnicodeError):
            payload = None
        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict):
            for code in (error.get("code"), error.get("type")):
                if code in ("insufficient_quota", "billing_hard_limit_reached", "billing_not_active"):
                    return "VOICE_BILLING"
                if code in ("rate_limit_exceeded", "rate_limit_error", "requests", "tokens"):
                    return "VOICE_RATE"

    return {400: "VOICE_CONFIG", 401: "VOICE_KEY", 403: "VOICE_ACCESS",
            404: "VOICE_ACCESS", 429: "VOICE_QUOTA"}.get(status, "VOICE_NETWORK")


async def check_key():
    """Lecture authentifiée sans audio ni génération. La session WebRTC reste le test décisif."""
    global _check
    if not enabled():
        return voice_check()
    model = "gpt-realtime" if os.getenv("RIHLA_REALTIME", "1") == "1" else MODEL
    try:
        response = await client().get(
            "https://api.openai.com/v1/models/" + model, timeout=3,
            headers={"Authorization": "Bearer " + api_key()})
        _check = "model_visible" if response.is_success else failure_code(response.status_code, response)
    except (httpx.HTTPError, UnicodeError, ValueError):
        _check = "VOICE_NETWORK"
    LOGGER.info("RIHLA OpenAI model=%s verification=%s", model, _check)
    return _check


async def warm():
    if await check_key() == "VOICE_NETWORK":
        await asyncio.sleep(10)
        await check_key()
    while True:
        try:
            await client().head(URL, timeout=2)
        except httpx.HTTPError:
            await asyncio.sleep(5)
        else:
            await asyncio.sleep(30)


async def stream(text, lang, history, result):
    """Émettre une première phrase contrôlée puis la réponse complète, ou le repli local."""
    if not enabled() or not suitable(text) or not reserve_call():
        return
    payload = {"model": MODEL, "store": False, "stream": True, "max_output_tokens": 130,
               "instructions": BRIEF + " Langue de réponse : " + LANG[lang] + ".",
               "input": [*history, {"role": "user", "content": text}]}
    headers = {"Authorization": "Bearer " + api_key(),
               "Accept": "text/event-stream"}
    answer = first = ""
    result["model"] = "fallback"
    try:
        async with asyncio.timeout(BUDGET):
            async with client().stream("POST", URL, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    return
                size = 0
                async for line in response.aiter_lines():
                    size += len(line)
                    if size > 65536:
                        return
                    if not line.startswith("data:"):
                        continue
                    event = json.loads(line[5:])
                    if event["type"] == "response.output_text.delta":
                        answer += event["delta"]
                        if len(answer) > 350:
                            return
                        cut = re.search(r"(?<=[.!?؟])\s+(?=\S)", answer.strip())
                        if cut and not first:
                            first = " ".join(answer.strip()[:cut.start()].split())
                            if not safe(first):
                                return
                            result["message"] = first
                            yield first
                    elif event["type"] == "response.completed":
                        complete = " ".join(answer.split())
                        if not safe(complete):
                            return
                        usage = event["response"].get("usage") or {}
                        result.update(message=complete, model=MODEL, tokens=int(usage.get("total_tokens", 0)))
                        return
                    elif event["type"] in ("error", "response.failed", "response.incomplete"):
                        return
    except (httpx.HTTPError, TimeoutError, AttributeError, ValueError, TypeError, KeyError):
        return
