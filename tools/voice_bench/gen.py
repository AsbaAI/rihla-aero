"""Corpus synthétique : voix espeak + bruits d'aéroport à plusieurs SNR, en 48 kHz float32."""
import subprocess, json, numpy as np, soundfile as sf
from scipy.signal import resample_poly, lfilter
R = 48000
from pathlib import Path
OUT = Path(__file__).with_name("out"); OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(7)
def tts(text, voice="fr", speed=150, pitch=50):
    subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-p", str(pitch), "-w", "/tmp/t.wav", text], check=True)
    x, r = sf.read("/tmp/t.wav", dtype="float32")
    x = resample_poly(x, R, r).astype(np.float32)
    # rognage des silences de bord
    e = np.abs(x) > 0.01; i = np.argmax(e); j = len(x) - np.argmax(e[::-1])
    return x[i:j] / (np.max(np.abs(x[i:j])) + 1e-9) * 0.5
def pink(n):
    w = rng.standard_normal(n)
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]; a = [1, -2.494956002, 2.017265875, -0.522189400]
    y = lfilter(b, a, w); return (y / np.std(y)).astype(np.float32)
def babble(n, k=6):
    lines = ["Le vol pour Paris est en retard", "We are boarding now", "Où est le taxi", "Merci beaucoup madame",
             "Gate twelve is closed", "On se retrouve au café", "Attention à la marche", "Boarding pass please"]
    out = np.zeros(n, np.float32)
    for _ in range(k):
        pos = 0
        while pos < n:
            s = tts(lines[rng.integers(len(lines))], rng.choice(["fr", "en"]), int(rng.integers(140, 190)), int(rng.integers(20, 80)))
            g = int(rng.integers(0, R // 2)); pos += g
            m = min(len(s), n - pos)
            if m <= 0: break
            out[pos:pos + m] += s[:m]; pos += m
    return out / np.std(out)
def clicks(n):
    out = np.zeros(n, np.float32)
    for p in rng.integers(0, n - 2000, 25):
        out[p:p + 1500] += (rng.standard_normal(1500) * np.exp(-np.arange(1500) / 200)).astype(np.float32) * 4
    return out / (np.std(out) + 1e-9)
def announce(n):
    s = np.concatenate([tts("Mesdames et messieurs, le vol RX cent deux à destination de Paris est prêt à l'embarquement porte A zéro un", "fr", 140, 40)] * 3)[:n]
    s = np.pad(s, (0, max(0, n - len(s))))
    rev = np.exp(-np.arange(int(.4 * R)) / (.08 * R)) * rng.standard_normal(int(.4 * R)) * .05
    s = np.convolve(s, rev)[:n]
    return (s / np.std(s)).astype(np.float32)
PHRASES = {
  "toilettes": ("fr", "Où sont les toilettes ?"),
  "porte": ("fr", "Je cherche la porte A zéro trois, s'il vous plaît"),
  "vol": ("fr", "Mon vol, R X cent un"),
  "hesitation": ("fr", "Bonjour... [[_:_:_:_:_:_:_:_]] où est la salle de prière ?"),
  "oui": ("fr", "Oui"),
  "en": ("en", "Where is gate A three?"),
}
speech = {}
for k, (v, t) in PHRASES.items():
    if k == "hesitation":
        a = tts("Bonjour", v); b = tts("où est la salle de prière ?", v)
        speech[k] = np.concatenate([a, np.zeros(int(.8 * R), np.float32), b])
    else:
        speech[k] = tts(t, v)
NOISES = {"calme": None, "ventilation": pink, "foule": babble, "valises": clicks, "annonce": announce}
LEAD, TAIL = 2.0, 3.0
meta = []
for nk, fn in NOISES.items():
    for snr in ([None] if fn is None else [20, 10, 5, 0]):
        for pk, s in speech.items():
            n = int((LEAD + TAIL) * R) + len(s)
            sig = np.zeros(n, np.float32); start = int(LEAD * R); sig[start:start + len(s)] = s
            ps = np.mean(s ** 2)
            if fn is None:
                noise = rng.standard_normal(n).astype(np.float32) * np.sqrt(ps) * 10 ** (-60 / 20)
            else:
                noise = fn(n) * np.sqrt(ps / 10 ** (snr / 10))
            x = (sig + noise).astype(np.float32)
            x *= 0.3 / max(1e-6, np.max(np.abs(x)))  # gain de capture plausible
            name = f"{nk}_{snr if snr is not None else 'x'}_{pk}"
            x.tofile(OUT / f"{name}.f32")
            meta.append({"name": name, "noise": nk, "snr": snr, "phrase": pk, "start": LEAD, "end": LEAD + len(s) / R, "len": n / R})
json.dump(meta, open(OUT / "meta.json", "w"), indent=0)
print(len(meta), "fichiers")
