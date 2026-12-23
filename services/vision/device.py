"""Sous-processus du pilote. stdout transporte les compteurs et un éventuel signal de confort."""
import json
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
    try:
        engine = Engine(role, model, int(threshold))
        mobility = Mobility.configured() if role == "kiosk" else None
        sample_stream(video, engine, lambda event: print(json.dumps(event), flush=True),
                      float(idle), float(active), Event(), mobility=mobility)
    finally:
        video.release()


if __name__ == "__main__":
    main(*sys.argv[1:])
