"""Dialogue de la borne privée. Seuls des choix du catalogue sortent de la borne."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from functools import lru_cache
import os
import re
from threading import BoundedSemaphore, Lock
from time import monotonic

import httpx

from .catalog import POIS
from .llm import choose, policy
from .network import SourceError, endpoint
from .router import normalize, reserve_call

# L'inférence ne doit jamais retarder une alerte ni décider d'un itinéraire.
BRIEF = (
    "Choose the most natural airport host reply for this interaction. "
    "For a service list, pick the first service to offer. Prefer transport over leisure. "
    "Keep all choices available. Return only one exact key from options."
)
ALTERNATIVES = {
    "welcome": "Marhaban ! Je suis Rihla. Comment puis-je vous aider ?",
    "how_are_you": "Très bien, merci de demander ! Et vous, tout se passe bien ?",
    "feeling_well": "Tant mieux ! Est-ce que je peux vous aider à trouver quelque chose ?",
    "encouragement": "Prenez votre temps. Je peux vous guider pas à pas. Bon courage !",
    "thanks": "Avec plaisir ! Je reste là si vous avez une autre question.",
    "goodbye": "À bientôt, et bon voyage !",
    "morocco": "Bienvenue au Maroc ! Je vous souhaite un très beau séjour.",
    "appreciation": "Oui, j’aime vous aider à trouver votre chemin. Bienvenue au Maroc !",
}
_SERVICES = {value: key for key, value in POIS.items()}
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="live")
_slots = BoundedSemaphore(2)
_lock = Lock()
_next_warmup = 0.0
BUDGET_S = 0.65


def enabled():
    return os.getenv("RIHLA_LLM_LIVE") == "1"


@lru_cache(maxsize=1)
def _client():
    return httpx.Client(trust_env=False, follow_redirects=False, timeout=1.0,
                        limits=httpx.Limits(max_connections=2, keepalive_expiry=45))


def close():
    if _client.cache_info().currsize:
        _client().close()
        _client.cache_clear()


def _connect():
    try:
        # Aucun identifiant ni demande d'inférence. Même un 405 prépare TLS.
        _client().head(endpoint("LLM").geturl())
    except (SourceError, httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
        pass


def prewarm():
    global _next_warmup
    with _lock:
        now = monotonic()
        if now >= _next_warmup:
            _next_warmup = now + 30
            _pool.submit(_connect)


def task_for(result, text, guiding):
    """Ne renvoyer aucun texte saisi, nom, numéro, capteur ni détail du trajet."""
    intent = result["intent"]
    if result["agent"] == "welcome" and result["lang"] == "fr" and intent in ALTERNATIVES:
        options = {"standard": result["message"], "warm": ALTERNATIVES[intent]}
    elif intent == "service_choice" and all(poi in _SERVICES for poi in result["choices"]):
        # Conserver l'ordre explicite et les choix d'accessibilité.
        if result.get("accessible") or re.search(
            r"\b(?:puis|ensuite|apres|abord|avant|then|first|despues|luego|ثم|من بعد)\b", normalize(text)
        ):
            return None
        options = {_SERVICES[poi]: poi for poi in result["choices"]}
    else:
        return None
    return {"topic": intent, "guiding": guiding, "options": options}


def refine(result, text, guiding, settings):
    task = task_for(result, text, guiding)
    if not task:
        return
    if not settings.llm:
        # Le navigateur peut choisir localement, sans accès à un secret.
        result["dialogue"] = task
        return
    cfg = policy(settings.model_dump())
    if cfg.status != "ready" or not _slots.acquire(blocking=False):
        return
    if not reserve_call(cfg.calls_per_min):
        _slots.release()
        return
    options = task["options"]

    def classify():
        return choose(list(options), cfg, client=_client(), task=task, instructions=BRIEF)

    future = _pool.submit(classify)
    future.add_done_callback(lambda _: _slots.release())
    try:
        key, result["tokens"], result["model"] = future.result(timeout=BUDGET_S)
    except (TimeoutError, RuntimeError, OSError, ValueError):
        future.cancel()
        result["model"] = "fallback"
        return
    if result["model"] == "fallback":
        return
    selected = options[key]
    if "choices" in result:
        result["choices"] = [selected, *(poi for poi in result["choices"] if poi != selected)]
    else:
        result["message"] = selected
