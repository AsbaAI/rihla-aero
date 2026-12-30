"""Voix de synthèse espeak-ng, partagée par les deux corpus."""
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

R = 48000


def tts(text, voice="fr", speed=150, pitch=50):
    subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-p", str(pitch), "-w", "/tmp/t.wav", text], check=True)
    x, r = sf.read("/tmp/t.wav", dtype="float32")
    x = resample_poly(x, R, r).astype(np.float32)
    # rognage des silences de bord
    e = np.abs(x) > 0.01; i = np.argmax(e); j = len(x) - np.argmax(e[::-1])
    return x[i:j] / (np.max(np.abs(x[i:j])) + 1e-9) * 0.5
