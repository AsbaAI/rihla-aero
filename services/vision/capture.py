"""Une capture par source. Le contrôle de configuration reste local au serveur."""
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock, Thread, current_thread
from time import monotonic
from urllib.parse import urlsplit

import cv2 as cv

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ("01", "02", "03")


def configured_device(source):
    if source == "usb":
        number = os.environ.get("RIHLA_USB_INDEX", "0")
        if number.isascii() and number.isdecimal() and len(number) <= 2:
            return int(number)
    if source == "rtsp":
        url = os.environ.get("RIHLA_RTSP_URL", "")
        try:
            parts = urlsplit(url)
            if (parts.scheme in ("rtsp", "rtsps") and parts.hostname
                    and 0 < len(url) <= 2048 and not any(c.isspace() for c in url)):
                return url
        except ValueError:
            pass
    raise ValueError("Périphérique non configuré")


def sample_stream(video, engine, publish, idle, active, stop, *, playback=False, mobility=None, jersey=None):
    """Lit à la cadence de la source et soumet seulement les images utiles."""
    if not video.isOpened():
        raise OSError("Source indisponible")
    hz = video.get(cv.CAP_PROP_FPS) if playback else None
    if playback and not 0 < hz <= 240:
        raise OSError("Cadence vidéo invalide")
    start = monotonic()
    index, due = 0, 0
    engine.reset()
    while not stop.is_set():
        if not video.grab():
            if playback and index:
                # La dernière image analysée peut précéder la fin du clip d'une
                # période de veille. Respecter sa durée, sauf arrêt demandé.
                stop.wait(max(0, start + index / hz - monotonic()))
                return
            raise OSError("Fin de flux")
        t = index / hz if playback else monotonic() - start
        index += 1
        if t + 1e-6 < due:
            continue
        if playback and stop.wait(max(0, start + t - monotonic())):
            return
        ok, frame = video.retrieve()
        if not ok:
            raise OSError("Image indisponible")
        result = engine.process(frame, scan=False)
        # Réinitialiser les votes dès qu’un deuxième voyageur entre dans le cadre.
        solo = result["present"] and result["count"] == 1
        if mobility is not None and not playback and engine.role == "kiosk":
            before = monotonic()
            hint = mobility.observe(frame, solo, t)
            after = monotonic()
            # Un réseau trop lent ne doit pas ralentir toutes les mesures suivantes.
            if after - before >= 1:
                mobility = None
            elif solo and hint and after - start - t < 1:
                result["comfort_hint"] = True
        if jersey is not None and not playback and engine.role == "kiosk":
            try:
                hint = jersey.sample(frame, solo, start + t)
            except Exception:
                # Le comptage reste indépendant du service de personnalisation.
                jersey = None
            else:
                if solo and hint:
                    result["jersey_hint"] = hint
        del frame
        if stop.is_set():
            return
        publish(result)
        due = t + 1 / (active if result["count"] else idle)


class Capture:
    """Les clips s'arrêtent en fin de lecture. Les sources en direct se reconnectent."""

    def __init__(self, source, engine, publish, idle_fps=2, active_fps=10):
        if source not in CLIPS:
            configured_device(source)
        if not 0.5 <= idle_fps <= active_fps <= 30:
            raise ValueError("Cadence hors limites")
        self.source, self.engine, self.publish = source, engine, publish
        self.idle, self.active = idle_fps, active_fps
        self._stop, self._lock = Event(), Lock()
        self._thread = self._device = None
        self._state = "idle"
        self._model = engine.model
        self._frames = self._retries = 0
        self._comfort_until = 0.0
        self._jersey_key = self._jersey_result = None
        self._jersey_generation = 0
        self._command = b"null\n"

    @staticmethod
    def _match_key(match):
        if match and match.jersey:
            return (match.event_id, match.team, match.opponent,
                    match.team_color.upper(), match.opponent_color.upper(),
                    match.team_accent, match.opponent_accent)
        return None

    def configure_jersey(self, match):
        """Révoquer immédiatement les anciens résultats, sans redémarrer la source."""
        if self.engine.role != "kiosk" or self.source not in ("usb", "rtsp"):
            return
        with self._lock:
            key = self._match_key(match)
            if key == self._jersey_key:
                return
            self._jersey_result = None
            self._jersey_key = key
            self._jersey_generation += 1
            command = None
            if key:
                command = dict(jersey=True, generation=self._jersey_generation,
                               team_color=key[3], opponent_color=key[4])
                if key[5] or key[6]:
                    command.update(team_accent=key[5], opponent_accent=key[6])
            self._command = (json.dumps(command) + "\n").encode("ascii")

    def jersey_hint(self, match):
        with self._lock:
            if (self._state == "running" and self._jersey_result and
                    self._jersey_key == self._match_key(match)):
                until, side = self._jersey_result
                if monotonic() < until:
                    return {"event_id": match.event_id, "side": side}
            return None

    def status(self):
        with self._lock:
            return dict(source=self.source, role=self.engine.role, model=self._model,
                        status=self._state, frames=self._frames, retries=self._retries)

    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self._state = "starting"
            self._thread = Thread(target=self._run, daemon=True, name="RIHLA-vision")
            self._thread.start()

    def stop(self):
        self._stop.set()
        with self._lock:
            proc, thread = self._device, self._thread
            self._state = "stopped"
            self._jersey_result = None
        if proc and proc.poll() is None:
            proc.kill()
        if thread and thread is not current_thread():
            thread.join(timeout=2)

    @property
    def comfort_hint(self):
        with self._lock:
            return self._state == "running" and monotonic() < self._comfort_until

    def _send(self, result):
        # Retirer le signal avant publication des compteurs. Il ne rejoint
        # ni le tableau de supervision, ni les sessions, ni les historiques.
        hint = result.pop("comfort_hint", False)
        jersey = result.pop("jersey_hint", None)
        with self._lock:
            if self._stop.is_set():
                return
            solo = result.get("present") is True and result.get("count") == 1
            usable = (hint is True and self.engine.role == "kiosk" and
                      self.source in ("usb", "rtsp") and solo)
            self._comfort_until = monotonic() + 1 if usable else 0.0
            self._jersey_result = None
            if (self._jersey_key and solo and isinstance(jersey, dict)
                    and jersey.get("generation") == self._jersey_generation
                    and jersey.get("side") in ("team", "opponent")):
                observed = jersey.get("observed")
                # L'horloge monotone est commune aux deux processus. Un
                # résultat répété ne prolonge jamais une observation périmée.
                if type(observed) in (float, int) and 0 <= monotonic() - observed < 1:
                    self._jersey_result = observed + 1, jersey["side"]
            self._frames += 1
            self._model = result["model"]
            self._state = "running"
        self.publish(result)

    def _hardware(self):
        # Isoler les pilotes qui bloquent à la déconnexion et leurs traces natives.
        # L'URL est lue uniquement dans le processus fils, hors ligne de commande.
        cmd = [sys.executable, "-u", "-m", "services.vision.device", self.source,
               self.engine.role, self.engine.model, str(self.engine.threshold),
               str(self.idle), str(self.active)]
        env = {k: v for k, v in os.environ.items()
               if (k != "OPENAI_API_KEY" and not k.startswith("RIHLA_")) or k in
               {"RIHLA_USB_INDEX", "RIHLA_RTSP_URL", "RIHLA_YOLO_ONNX"}}
        if self.engine.role == "kiosk" and os.getenv("RIHLA_MOBILITY_ONNX"):
            env["RIHLA_MOBILITY_ONNX"] = os.environ["RIHLA_MOBILITY_ONNX"]
        if self.engine.role == "kiosk" and os.getenv("RIHLA_KIT_WHITE_RGB"):
            env["RIHLA_KIT_WHITE_RGB"] = os.environ["RIHLA_KIT_WHITE_RGB"]
        if env.get("PYTHONPATH"):
            # Les chemins relatifs pointent vers le répertoire du processus appelant.
            env["PYTHONPATH"] = os.pathsep.join(
                str(Path(p).absolute()) for p in env["PYTHONPATH"].split(os.pathsep))
        control = subprocess.DEVNULL
        if self.engine.role == "kiosk":
            control = subprocess.PIPE
            env["RIHLA_JERSEY_PIPE"] = "1"
        with subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=control,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            activity = monotonic()
            done = Event()

            def watchdog():
                while not done.wait(1):
                    if monotonic() - activity > 15:
                        if proc.poll() is None:
                            proc.kill()
                        break

            monitor = Thread(target=watchdog, daemon=True, name="RIHLA-pilote")
            monitor.start()
            try:
                with self._lock:
                    self._device = proc
                if self._stop.is_set():
                    return
                sent = channel = None
                if proc.stdin:
                    try:
                        os.set_blocking(proc.stdin.fileno(), False)
                        channel = proc.stdin.fileno()
                    except (OSError, ValueError):
                        pass
                for line in proc.stdout:
                    if self._stop.is_set():
                        return
                    activity = monotonic()
                    self._send(json.loads(line))
                    # Une mise à jour condensée entre deux trames. La boucle
                    # d'administration ne touche jamais aux E/S du pilote.
                    command = self._command
                    if channel is not None and command != sent:
                        try:
                            os.write(channel, command)
                            sent = command
                        except BlockingIOError:
                            pass
                        except OSError:
                            channel = None
            finally:
                done.set()
                monitor.join(timeout=1)
                if proc.poll() is None:
                    proc.kill()
                with self._lock:
                    self._device = None
        raise OSError("Connexion interrompue")

    def _run(self):
        delay = 1
        while not self._stop.is_set():
            before = self._frames
            try:
                if self.source not in CLIPS:
                    self._hardware()
                    return
                video = cv.VideoCapture(str(ROOT / "fixtures/videos" / f"{self.source}.mp4"))
                try:
                    sample_stream(video, self.engine, self._send, self.idle, self.active,
                                  self._stop, playback=True)
                finally:
                    video.release()
                    self.engine.reset()
                with self._lock:
                    if not self._stop.is_set():
                        self._state = "ended"
                return
            except (OSError, cv.error):
                with self._lock:
                    if self._stop.is_set():
                        return
                    if self.source in CLIPS:
                        self._state = "error"
                        return
                    self._state = "retrying"
                    self._retries += 1
                if self._frames > before:
                    delay = 1
                self._stop.wait(delay)
                delay = min(30, delay * 2)
            except Exception:
                # Ne pas recopier de donnée du pilote ni du callback dans un journal.
                with self._lock:
                    if not self._stop.is_set():
                        self._state = "error"
                return
