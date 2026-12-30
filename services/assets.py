"""Fichiers publics de la borne : compressés une fois, puis gardés par le navigateur."""

from functools import lru_cache
import gzip
from pathlib import Path

from fastapi.staticfiles import StaticFiles
from starlette.responses import Response

_TEXT = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
# Un fichier modifié garde son nom : le code est donc revérifié à chaque visite
# (réponse 304 sans contenu), les images et les voix une fois par jour.
_CODE = "private, no-cache"
_MEDIA = "private, max-age=86400"
_POLICY = {**dict.fromkeys(_TEXT, _CODE), **dict.fromkeys((".webp", ".woff2", ".mp3"), _MEDIA)}


def cache_policy(path):
    return _POLICY.get(Path(path).suffix)


@lru_cache(maxsize=128)
def _packed(path, modified):
    return gzip.compress(Path(path).read_bytes(), 6, mtime=0)


class Assets(StaticFiles):
    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        kind = _TEXT.get(Path(full_path).suffix)
        if not kind or stat_result.st_size < 1024:
            return response
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        response.headers["Vary"] = "Accept-Encoding"
        if (response.status_code != 200 or scope["method"] != "GET" or "range" in headers
                or "gzip" not in headers.get("accept-encoding", "")):
            return response
        return Response(
            _packed(str(full_path), stat_result.st_mtime_ns), media_type=kind,
            headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding",
                     "ETag": response.headers["etag"], "Last-Modified": response.headers["last-modified"]},
        )
