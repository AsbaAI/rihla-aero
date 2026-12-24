"""HTTP borné. La destination est fournie par le déploiement, jamais par un voyageur."""
import json
import os
from time import monotonic
from urllib.parse import SplitResult, urlsplit

import httpx


class SourceError(Exception):
    """Erreur volontairement opaque, sans URL ni extrait du flux."""


def endpoint(service: str) -> SplitResult:
    """Vérifier la destination du serveur sans tenter de connexion."""
    try:
        parts = urlsplit(os.environ.get(f"RIHLA_{service}_URL", "").strip())
        if (not parts.hostname or parts.port == 0 or parts.username is not None or parts.fragment or parts.query
                or parts.scheme != "https" and not (
                    parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1", "::1"})):
            raise SourceError
        return parts
    except ValueError:
        raise SourceError from None


def request_json(service: str, payload: dict | None = None, *, client: httpx.Client | None = None) -> dict:
    url = endpoint(service).geturl()
    token = os.environ.get(f"RIHLA_{service}_TOKEN", "").strip()
    try:
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if token:
            headers["Authorization"] = "Bearer " + token
        deadline = monotonic() + 4
        stream = client.stream if client else httpx.stream
        options = {"timeout": 1.0} if client else {"timeout": 2.0, "trust_env": False}
        with stream("GET" if payload is None else "POST", url, headers=headers,
                    json=payload, follow_redirects=False, **options) as response:
            if response.status_code != 200 or response.headers.get("content-encoding", "identity") != "identity":
                raise SourceError
            result = bytearray()
            for chunk in response.iter_bytes():
                if monotonic() > deadline or len(result) + len(chunk) > (524288 if payload is None else 32768):
                    raise SourceError
                result.extend(chunk)
        obj = json.loads(result)
        if not isinstance(obj, dict):
            raise SourceError
        return obj
    except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, ValueError, OSError, RecursionError):
        raise SourceError from None
