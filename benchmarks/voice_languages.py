"""Rejouer les annonces de la borne avec Whisper local, sans appel extérieur."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.terminal import speech


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "local/modeles/ggml-tiny-q5_1.bin")
    args = parser.parse_args()
    os.environ["RIHLA_RENDER_PRIVATE"] = "1"
    os.environ["RIHLA_WHISPER_MODEL"] = str(args.model.resolve())
    if not speech.available():
        parser.error("Installer pywhispercpp et indiquer un modèle Whisper local avec --model.")
    print(args.model.name, "· annonces sans bruit ajouté · la présence de texte ne valide pas son exactitude")
    totals = {"fixed": Counter(), "auto": Counter()}
    for lang in ("fr", "en", "ar", "es", "ma"):
        for name in ("greet", "scan"):
            path = ROOT / f"apps/terminal/voice/{name}-{lang}.mp3"
            pcm = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", str(path),
                                           "-ar", "16000", "-ac", "1", "-f", "s16le", "-"])
            for mode, counts in totals.items():
                text = speech.recognize(pcm, lang if mode == "fixed" else "auto")
                status = "incertain" if isinstance(text, speech.UncertainTranscript) else "texte" if text else "vide"
                counts[status] += 1
                print(lang, name, mode, status, text, sep="\t")
    for mode, counts in totals.items():
        print(mode, dict(counts))


if __name__ == "__main__":
    main()
