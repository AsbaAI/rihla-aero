"""Comparer en alternance deux décodeurs sur les mêmes annonces du dépôt."""
import argparse
import importlib.util
import os
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.prewarm()
    if not module._pending:
        raise RuntimeError("Vérifier le modèle Whisper local et les dépendances vocales.")
    module._pending[1].result()
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Chemin vers speech.py de la version précédente")
    parser.add_argument("--model", type=Path, default=Path("local/modeles/ggml-tiny-q5_1.bin"))
    args = parser.parse_args()
    os.environ["RIHLA_RENDER_PRIVATE"] = "1"
    os.environ["RIHLA_WHISPER_MODEL"] = str(args.model.resolve())
    models = [load("before", args.reference), load("after", "services/terminal/speech.py")]
    for name in ["left", "right", "original/greet", "coffee", "scan", "goodbye"]:
        audio = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", f"apps/terminal/voice/{name}-fr.mp3",
                                         "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:"])
        times = [[], []]
        for run in range(6):
            for index in ((0, 1) if run % 2 == 0 else (1, 0)):
                start = perf_counter()
                text = models[index].recognize(audio, "fr")
                times[index].append(round((perf_counter() - start) * 1000))
                if run == 0:
                    print(name, ["avant", "après"][index], text)
        print(name, round(len(audio) / 32000, 2), "s, médianes en ms", *(median(values) for values in times))
    for model in models:
        model._pending = None


if __name__ == "__main__":
    main()
