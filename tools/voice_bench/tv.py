"""Corpus « télévision » : une voix continue de fond, un passager par-dessus. 48 kHz float32."""
import json
import numpy as np
from pathlib import Path
import gen_voice as g

R, OUT = 48000, Path(__file__).with_name("out")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(11)
NEWS = ["Bonsoir à tous et bienvenue dans cette édition du journal", "Le gouvernement a présenté ce matin son nouveau budget",
        "La météo annonce de la pluie sur toute la côte atlantique demain", "Et maintenant le sport avec les résultats du championnat",
        "Good evening, here are the main headlines tonight", "Restez avec nous, nous revenons juste après la publicité",
        "Les marchés ont terminé la journée en légère hausse", "Un reportage de notre envoyé spécial à Marrakech"]
ASK = {"toilettes": "Où sont les toilettes ?", "pharmacie": "Je cherche la pharmacie", "cafe": "Où est le café ?",
       "porte": "Je voudrais aller à la porte B zéro quatre", "oui": "Oui"}


def tv(n):
    out, pos = np.zeros(n, np.float32), 0
    while pos < n:
        s = g.tts(NEWS[rng.integers(len(NEWS))], rng.choice(["fr", "fr+m3", "en"]), int(rng.integers(150, 180)), int(rng.integers(30, 60)))
        m = min(len(s), n - pos)
        out[pos:pos + m] = s[:m]
        pos += m + int(rng.uniform(.08, .5) * R)
    return out / np.std(out)


meta = []
for key, text in ASK.items():
    s = g.tts(text, "fr+f3", 150, 60)
    power = np.sqrt(np.mean(s ** 2))
    for snr in (None, 20, 15, 10, 5, 0):
        start = int(6 * R)
        x = np.zeros(start + len(s) + 7 * R, np.float32)
        x[start:start + len(s)] = s
        x += tv(len(x)) * power * 10 ** (-snr / 20) if snr is not None else rng.standard_normal(len(x)).astype(np.float32) * power * .003
        x *= .25 / np.max(np.abs(x))
        name = f"tv_{snr if snr is not None else 'sans'}_{key}"
        x.astype(np.float32).tofile(OUT / f"{name}.f32")
        envelope = [float(np.sqrt(np.mean(s[i:i + 960] ** 2))) for i in range(0, len(s), 960)]
        meta.append({"name": name, "snr": snr, "phrase": key, "start": 6, "end": 6 + len(s) / R, "envelope": envelope})
json.dump(meta, open(OUT / "tv.json", "w"))
print(len(meta), "fichiers")
