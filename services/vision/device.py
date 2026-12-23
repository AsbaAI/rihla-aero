"""Sous-processus du pilote. stdout transporte les compteurs et les signaux d’accueil."""
import json
import os
import sys
from threading import Event

import cv2 as cv

from .capture import configured_device, sample_stream
from .engine import Engine
from .mobility import Mobility


def main(source, role, model, threshold, idle, active):
    device = configured_device(source)
    if source == "rtsp":
        video = cv.VideoCapture(device, cv.CAP_FFMPEG, [
            cv.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000, cv.CAP_PROP_READ_TIMEOUT_MSEC, 5000])
    else:
        video = cv.VideoCapture(device)
        video.set(cv.CAP_PROP_FRAME_WIDTH, 640)
        video.set(cv.CAP_PROP_FRAME_HEIGHT, 360)
    jersey = None
    try:
        engine = Engine(role, model, int(threshold))
        mobility = Mobility.configured() if role == "kiosk" else None
        if role == "kiosk" and os.getenv("RIHLA_JERSEY_PIPE") == "1":
            from .jersey import JerseyWorker

            try:
                jersey = JerseyWorker()
                jersey.listen()
            except (OSError, RuntimeError):
                jersey = None
        sample_stream(video, engine, lambda event: print(json.dumps(event), flush=True),
                      float(idle), float(active), Event(), mobility=mobility, jersey=jersey)
    finally:
        video.release()
        if jersey:
            jersey.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
