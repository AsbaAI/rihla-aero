"""Rendu local d’un portrait parlant à partir d’un WAV fourni.

Exécuter dans l’environnement de Ditto déjà installé et de confiance.
Le script ne télécharge rien. Le clip final contient le son fourni.
CLI de référence : https://github.com/antgroup/ditto-talkinghead
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]


def required(path, label):
    path = path.resolve()
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"{label} absent ou vide — {path}")
    return path


def wav_duration(path):
    try:
        with wave.open(str(path), "rb") as audio:
            count = audio.getnframes()
            duration = count / audio.getframerate()
            if not 0 < duration <= 60 or audio.getnchannels() not in (1, 2):
                raise ValueError("Utiliser un WAV PCM mono ou stéréo de 60 secondes maximum.")
            if not audio.readframes(1):
                raise ValueError("Le fichier WAV est vide.")
            audio.setpos(count - 1)
            if len(audio.readframes(1)) != audio.getsampwidth() * audio.getnchannels():
                raise ValueError("Le fichier WAV est incomplet.")
            return duration
    except (EOFError, wave.Error, ZeroDivisionError) as exc:
        raise ValueError("WAV illisible. Fournir un fichier PCM non compressé.") from exc


def validate_mp4(path, seconds):
    """Ditto peut quitter normalement même si le multiplexage FFmpeg échoue."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
         "-of", "json", str(required(path, "Clip produit"))],
        capture_output=True, check=True, text=True, timeout=30,
    )
    streams = json.loads(probe.stdout).get("streams", [])
    for kind in ("video", "audio"):
        stream = next((s for s in streams if s.get("codec_type") == kind), {})
        if not abs(float(stream.get("duration", -1)) - seconds) < 0.5:
            raise ValueError(f"Piste {kind} absente ou durée incohérente.")


def render(args):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", args.clip):
        raise ValueError("Nom de clip attendu en minuscules ASCII, sans chemin ni extension.")
    source = required(ROOT / "avatar/PNG/01_RIHLA_face.png", "Portrait de référence")
    wav = required(args.wav, "WAV")
    seconds = wav_duration(wav)
    ditto = args.ditto.resolve()
    required(ditto / "inference.py", "Script Ditto")
    ckpt = ditto / "checkpoints"
    model = (args.data_root or ckpt / "ditto_pytorch").resolve()
    if not model.is_dir() or not any(model.iterdir()):
        raise ValueError(f"Répertoire du modèle absent ou vide — {model}")
    config = required(args.cfg or ckpt / "ditto_cfg/v0.4_hubert_cfg_pytorch.pkl", "Config Ditto")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise ValueError(f"{tool} doit être disponible dans le PATH.")
    media = ROOT / "avatar/media"
    target = media / (args.clip + ".mp4")
    if media.is_symlink() or target.is_symlink():
        raise ValueError("La destination doit rester dans le projet sans lien symbolique.")
    if target.exists() and not args.replace:
        raise ValueError(f"{target} existe déjà. Utiliser --replace pour le remplacer.")
    if args.dry_run:
        print(f"Contrôles de fichiers réussis. Rendu prévu de {seconds:.2f} s vers {target}")
        print("Aucun modèle chargé. Compatibilité GPU et dépendances à vérifier lors du rendu.")
        return

    # Ditto assemble la commande FFmpeg en interne. Lui passer uniquement des
    # chemins relatifs maîtrisés pour le son et la sortie, y compris sous Windows.
    with tempfile.TemporaryDirectory(dir=ditto, prefix="rihla_") as tmp:
        job = Path(tmp)
        shutil.copyfile(wav, job / "voice.wav")
        output = job / "result.mp4"
        cmd = [
            sys.executable, "inference.py", "--data_root", str(model), "--cfg_pkl", str(config),
            "--audio_path", f"{job.name}/voice.wav", "--source_path", str(source),
            "--output_path", f"{job.name}/result.mp4",
        ]
        env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        subprocess.run(cmd, cwd=ditto, env=env, check=True, timeout=1800)
        validate_mp4(output, seconds)
        media.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=media, delete=False) as dest:
            staged = Path(dest.name)
        try:
            shutil.copyfile(output, staged)
            if args.replace:
                os.replace(staged, target)
            else:
                os.link(staged, target)
        finally:
            staged.unlink(missing_ok=True)
    print(f"Clip prêt — {target}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ditto", type=Path, required=True, help="Dossier inscriptible de Ditto")
    parser.add_argument("--wav", type=Path, required=True, help="Voix WAV PCM fournie, 60 s maximum")
    parser.add_argument("--clip", required=True, help="Nom simple sans extension, ex. accueil")
    parser.add_argument("--data-root", type=Path, help="Dossier de poids local")
    parser.add_argument("--cfg", type=Path, help="Configuration .pkl locale de confiance")
    parser.add_argument("--dry-run", action="store_true", help="Vérifier les fichiers sans lancer le modèle")
    parser.add_argument("--replace", action="store_true", help="Remplacer un clip existant après validation")
    try:
        render(parser.parse_args(argv))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Échec du rendu local — {exc}\n")


if __name__ == "__main__":
    main()
