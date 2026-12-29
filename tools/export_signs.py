"""Recréer les références LSM, LSF et ASL avec le moteur local de la borne."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen

import cv2
from playwright.sync_api import sync_playwright

TERMINAL = Path(__file__).resolve().parents[1] / "apps/terminal"
MANIFEST = Path(__file__).with_name("sign_sources.json")
BASE = "https://raw.githubusercontent.com/soufianeboulahcen/Multimodal-Moroccan-SLG/"
REVISION = "0f24da323f9708e9ce024ad7eae1c634989218f5"
EXTRACT = """async ({frames, fps}) => {
  const { openModel } = await import('/sign-worker.js');
  const model = await openModel(new AbortController().signal);
  try {
    const result = [];
    for (const frame of frames) {
      const image = new Image();
      image.src = 'data:image/jpeg;base64,' + frame;
      await image.decode();
      const hands = model.recognize(image, (result.length + 1) * 1000 / fps);
      result.push(hands.map(h => h.points.map(p => [p.x, p.y])));
    }
    return result;
  } finally {
    model.close();
  }
}"""


def serve_local(route):
    # Seul le moteur embarqué est accessible au navigateur, sans serveur externe.
    path = route.request.url.removeprefix("http://localhost/")
    if path == "":
        route.fulfill(content_type="text/html", body="<!doctype html>")
    elif path in ("sign-worker.js", "vendor/signs/vision.js", "vendor/signs/loader.js",
                  "vendor/signs/gesture.task.gz", "vendor/signs/vision.wasm.gz"):
        mime = "text/javascript" if path.endswith(".js") else "application/octet-stream"
        route.fulfill(content_type=mime, path=TERMINAL / path)
    else:
        route.abort()


def source(item, args, folder):
    name = str(item["index"]) + Path(item["path"]).suffix
    if args.download:
        url = item.get("url") or BASE + REVISION + "/" + quote(item["path"])
        with urlopen(url, timeout=30) as response:
            data = response.read(16 * 1024 * 1024)
        video = folder / name
        video.write_bytes(data)
    else:
        video = args.sources / item["path"]
        if not video.is_file():
            video = args.sources / name
    if sha256(video.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError(f"Empreinte invalide pour {name}")
    return video


def hand(points):
    if len(points) != 21 or not .08 < sum(y for x, y in points) / 21 < .86:
        return None  # Mains au repos en bas du cadre
    if not all(-.02 <= v <= 1.02 for pt in points for v in pt):
        return None
    return [[max(0, min(1, round(v, 4))) for v in pt] for pt in points]


def export_example(page, video, item, *, alternate=False):
    reader = cv2.VideoCapture(str(video))
    frames = []
    try:
        source_fps = reader.get(cv2.CAP_PROP_FPS)
        fps = 15 if alternate else source_fps / 2
        if source_fps <= 0:
            raise ValueError(f"Vidéo illisible {video}")
        if "url" in item:
            fps = min(source_fps, 12 if alternate else 15)
        first, end = item.get("range", [0, None])
        while True:
            ok, image = reader.read()
            if not ok:
                break
            # Le second échantillonnage part de l’image suivante et approche
            # la cadence du Worker de la borne. Chaque passe recrée le modèle.
            target = first + int(alternate) + round(len(frames) * source_fps / fps)
            if end is not None and target >= end:
                break
            if int(reader.get(cv2.CAP_PROP_POS_FRAMES)) - 1 == target:
                if "crop" in item:
                    x, y, w, h = item["crop"]
                    image = image[y:y+h, x:x+w]
                if alternate:
                    # Cadrage horizontal de webcam, miroir et marge symétrique.
                    image = cv2.copyMakeBorder(cv2.flip(image, 1), 10, 10, 90, 90, cv2.BORDER_REPLICATE)
                height, width = image.shape[:2]
                if "url" in item and max(height, width) > 480:
                    scale = 480 / max(height, width)
                    width, height = round(width * scale), round(height * scale)
                    image = cv2.resize(image, (width, height))
                jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
                frames.append(b64encode(jpeg).decode("ascii"))
    finally:
        reader.release()
    if not frames or fps <= 0:
        raise ValueError(f"Vidéo illisible {video}")
    sequence = []
    for detected in page.evaluate(EXTRACT, {"frames": frames, "fps": fps}):
        hands = sorted(filter(None, map(hand, detected)), key=lambda points: points[0][0])
        sequence.append((hands + [None, None])[:2])
    active = [i for i, frame in enumerate(sequence) if any(frame)]
    if not active:
        raise ValueError(f"Aucune main pour {video}")
    sequence = sequence[active[0]:active[-1] + 1]
    print(item["id"], item["index"], width, height, fps, len(sequence), len(active),
          sum(all(frame) for frame in sequence), flush=True)
    return dict(id=item["id"], label=item["label"], width=width, height=height, fps=fps, frames=sequence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--sources", type=Path, help="Dossier des vidéos du corpus")
    source_group.add_argument("--download", action="store_true", help="Télécharger uniquement les vidéos du manifeste")
    parser.add_argument("--language", choices=["mosl", "lsf", "asl"], default="mosl")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = MANIFEST if args.language == "mosl" else MANIFEST.with_name(f"sign_sources_{args.language}.json")
    items = json.loads(manifest.read_text(encoding="utf-8"))
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"),
                                     args=["--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])
        page = browser.new_page(service_workers="block")
        page.route("**/*", serve_local)
        page.goto("http://localhost/")
        signs = []
        for item in items:
            video = source(item, args, Path(temp))
            signs.append(export_example(page, video, item))
            if item.get("alternate"):
                signs.append(export_example(page, video, item, alternate=True))
        browser.close()
    library = {"version": 1, "signs": signs}
    if args.language != "mosl":
        library["language"] = args.language
    text = json.dumps(library, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    output = args.output or TERMINAL / f"vendor/signs/{args.language}.json"
    output.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
