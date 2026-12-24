"""Chronométrer le premier texte et la fin du flux HTTP sans fournisseur externe.

Depuis chaque révision, lancer ce fichier avec Python 3.12 et requirements-dev.
Le retard fixe ne simule ni la qualité d'un modèle ni le réseau d'un aéroport.
"""

import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter, sleep
from unittest.mock import patch

import httpx


def main():
    root = Path.cwd()
    sys.path[:0] = [str(root), str(root / "tests")]
    from browser_directions import demo

    with patch.dict(os.environ, RIHLA_INTERACTIVE="1"), demo() as host:
        from services.agents import live

        original = live.refine

        def delayed(*args, **kwargs):
            sleep(.4)
            return original(*args, **kwargs)

        # Comparer la même session HTTP persistante et les mêmes phrases.
        with httpx.Client(base_url=host, headers={"X-Rihla": "1"}, trust_env=False) as client, \
                patch.object(live, "refine", delayed):
            sid = client.post("/v2/session", json={"kiosk": "B01"}).json()["session_id"]
            starts, ends = [], []
            for i in range(11):
                question = ("Bonjour", "Comment allez-vous ?")[i % 2]
                start = perf_counter()
                with client.stream("POST", "/v2/ask", headers={"Accept": "application/x-ndjson"},
                                   json={"text": question, "session_id": sid}) as response:
                    response.raise_for_status()
                    lines = response.iter_lines()
                    first = next(lines)
                    elapsed = (perf_counter()-start)*1000
                    rest = list(lines)
                    completed = (perf_counter()-start)*1000
                    assert "message" in first or ("first" in first and "answer" in rest[0])
                    if i:
                        starts.append(round(elapsed, 1))
                        ends.append(round(completed, 1))
            print("Premier texte (ms)", starts, "médiane", median(starts))
            print("Réponse complète (ms)", ends, "médiane", median(ends))


if __name__ == "__main__":
    main()
