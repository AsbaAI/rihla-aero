"""Discussion privée et éphémère. Le modèle ne peut produire qu'une réplique."""
import asyncio
from functools import lru_cache
from pathlib import Path
import json
import logging
import os

import httpx

from .llm import server_limit
from .router import reserve_call
from .scope import BRIEF, selector_task


URL = "https://api.openai.com/v1/responses"
MODEL = "gpt-6-luna"
REALTIME_MODEL = "gpt-realtime-2.1"
BUDGET = 1.2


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
    model = REALTIME_MODEL if os.getenv("RIHLA_REALTIME", "1") == "1" else MODEL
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


async def stream(history, result):
    """Seule l'amorce commune du catalogue peut être lue avant validation complète."""
    task = selector_task(result, history)
    if not task or not enabled() or not reserve_call():
        return
    choices = task["options"]
    payload = {"model": MODEL, "store": False, "stream": True, "max_output_tokens": 32,
               "reasoning": {"effort": "none"},
               "instructions": BRIEF, "input": json.dumps(task, ensure_ascii=False),
               "text": {"format": {"type": "json_schema", "name": "nouria_choice", "strict": True,
                                    "schema": {"type": "object", "properties": {
                                        "choice": {"type": "string", "enum": list(choices)}},
                                        "required": ["choice"], "additionalProperties": False}}}}
    headers = {"Authorization": "Bearer " + api_key(), "Accept": "text/event-stream"}
    result["model"] = "fallback"
    first = result["message"].split(". ", 1)[0] + "."
    if all(value.startswith(first + " ") for value in choices.values()):
        yield first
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
                    kind = event["type"]
                    if kind in ("error", "response.failed", "response.incomplete", "response.refusal.delta"):
                        return
                    if kind != "response.completed":
                        continue
                    completed = event["response"]
                    if completed["status"] != "completed":
                        return
                    message, = completed["output"]
                    part, = message["content"]
                    if message["type"] != "message" or part["type"] != "output_text":
                        return
                    value = json.loads(part["text"])
                    if not isinstance(value, dict) or set(value) != {"choice"} or value["choice"] not in choices:
                        return
                    tokens = (completed.get("usage") or {}).get("total_tokens", 0)
                    result.update(message=choices[value["choice"]], model=MODEL,
                                  tokens=tokens if type(tokens) is int and 0 <= tokens < 1000000 else 0)
                    return
    except (httpx.HTTPError, TimeoutError, AttributeError, ValueError, TypeError, KeyError, RecursionError):
        return
