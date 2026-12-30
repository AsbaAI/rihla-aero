"""Images intermédiaires de NourIA, calculées par flux optique entre ses poses.

Dépendances : opencv-python et numpy. Lancer `python tools/avatar_tweens.py`.
Aucune nouvelle prise de vue : seules les photos de apps/terminal/portrait servent.
"""
from pathlib import Path

import cv2 as cv
import numpy as np

FOLDER = Path(__file__).resolve().parents[1] / "apps/terminal/portrait"
# Départ, arrivée, nombre d'images entre les deux.
MOVES = [("17", "18", 5), ("18", "19", 6), ("19", "20", 5),
         ("01", "02", 3), ("01", "03", 3), ("01", "12", 3), ("01", "13", 3)]


def flows(a, b):
    solver = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
    solver.setFinestScale(1)
    solver.setPatchSize(12)
    first, second = (cv.cvtColor(x, cv.COLOR_BGR2GRAY) for x in (a, b))
    return solver.calc(first, second, None), solver.calc(second, first, None)


def warp(image, flow):
    height, width = image.shape[:2]
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    return cv.remap(image, x + flow[..., 0], y + flow[..., 1], cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)


def main():
    for start, end, count in MOVES:
        a, b = (cv.imread(str(FOLDER / f"{n}.webp")) for n in (start, end))
        there, back = flows(a, b)
        for i in range(1, count + 1):
            t = i / (count + 1)
            # Serrer le fondu autour du milieu : moins d'images avec deux mains visibles.
            mix = float(np.clip((t - .5) * 1.9 + .5, 0, 1))
            frame = cv.addWeighted(warp(a, -t * there), 1 - mix, warp(b, -(1 - t) * back), mix, 0)
            cv.imwrite(str(FOLDER / f"{start}-{end}-{i}.webp"), frame, [cv.IMWRITE_WEBP_QUALITY, 80])


if __name__ == "__main__":
    main()
