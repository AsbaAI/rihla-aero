"""Arbitrage entre catégories de services. Toute destination HTTP reste côté serveur."""
from dataclasses import dataclass
import json
import os
import re

from .network import SourceError, endpoint, request_json


@dataclass(frozen=True)
class Policy:
    status: str
    configured: bool
    api: str
    models: tuple[str, ...]
    model: str | None
    calls_per_min: int
    limit_per_min: int
    effort: str
    max_tokens: int


def server_limit() -> int:
    try:
        return max(0, min(60, int(os.environ.get("RIHLA_LLM_CALLS_PER_MIN", "8"))))
    except ValueError:
        return 0


def policy(settings: dict) -> Policy:
    """Configuration publique sans URL ni clé. Aucun appel pour établir le statut."""
    names = [os.getenv("RIHLA_LLM_MODEL", ""), *os.getenv("RIHLA_LLM_MODELS", "").split(",")]
    token = os.getenv("RIHLA_LLM_TOKEN", "").strip()
    models = tuple(dict.fromkeys(
        name for name in map(str.strip, names)
        if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,127}", name)
        and "//" not in name and not name.startswith("sk-") and name != token
    ))
    model = settings.get("llm_model") or next(iter(models), None)
    limit = server_limit()
    rate = min(limit, settings.get("llm_calls_per_min") or limit)
    api = "chat"
    try:
        url = endpoint("LLM")
        if url.path.rstrip("/").endswith("/responses"):
            api = "responses"
        configured = bool(model in models and rate and (url.hostname != "api.openai.com" or token))
    except SourceError:
        configured = False
    status = "local" if not settings.get("llm") else ("ready" if configured else "unavailable")
    return Policy(status, configured, api, models, model if model in models else None,
                  rate, limit, settings.get("llm_effort", "low"), settings.get("llm_max_tokens", 256))


INSTRUCTIONS = (
    "An airport visitor requested several services in order. Select the most time-sensitive "
    "one, giving priority to check-in and connections over leisure. Reply only with its label."
)


def _payload(categories: list[str] | dict, cfg: Policy, instructions: str = INSTRUCTIONS) -> dict:
    labels = json.dumps(categories)
    if cfg.api == "responses":
        return {
            "model": cfg.model, "store": False, "instructions": instructions, "input": labels,
            "reasoning": {"effort": cfg.effort}, "max_output_tokens": cfg.max_tokens,
        }
    return {
        "model": cfg.model, "temperature": 0, "max_tokens": cfg.max_tokens,
        "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": labels}],
    }


def _label(response: dict, api: str):
    if api == "chat":
        choice = response["choices"][0]
        if choice.get("finish_reason", "stop") == "stop":
            return choice["message"]["content"]
        return None
    if response.get("status", "completed") != "completed":
        return None
    # Le fournisseur peut précéder le message d'une étape de raisonnement.
    messages = [item for item in response["output"] if item["type"] != "reasoning"]
    if len(messages) == 1 and messages[0]["type"] == "message":
        content = messages[0]["content"]
        if len(content) == 1 and content[0]["type"] == "output_text":
            return content[0]["text"]
    return None


def choose(categories: list[str], cfg: Policy, *, client=None, task: dict | None = None,
           instructions: str = INSTRUCTIONS) -> tuple[str, int, str]:
    """Ne restituer qu'une des catégories soumises, même si le fournisseur répond librement."""
    tokens = 0
    try:
        body = _payload(task or categories, cfg, instructions)
        if task:
            body["stream"] = True
        response = request_json("LLM", body, client=client)
        usage = response.get("usage")
        total = usage.get("total_tokens") if isinstance(usage, dict) else None
        if type(total) is int and 0 <= total < 1_000_000:
            tokens = total
        label = _label(response, cfg.api)
        if isinstance(label, str) and label.strip() in categories:
            return label.strip(), tokens, cfg.model
    except (SourceError, AttributeError, IndexError, KeyError, TypeError):
        pass
    return categories[0], tokens, "fallback"
