"""Render each synthetic route at a pace adapted to its landmarks from the local NourIA canvas."""

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
from time import monotonic
from playwright.sync_api import sync_playwright

FPS = 24
ROUTES = {
    "checkin_cafe": ("poi.cafe", "left"),
    **{
        f"{source}_{name}": ("poi." + name, direction)
        for source in ("b01", "checkin")
        for name, direction in (
            ("help", "straight"),
            ("wc", "right"),
            ("prayer", "left"),
            ("train", "right"),
        )
    },
    "central_in": ("node.central", "straight"),
    "central_out": ("node.checkin", "straight"),
    "east_in": ("node.east", "right"),
    "east_out": ("node.checkin", "left"),
    "cafe_in": ("poi.cafe", "left"),
    "cafe_out": ("node.checkin", "right"),
    "hall_a": ("node.hallA", "left"),
    "hall_b": ("node.hallB", "right"),
    "gate_a01": ("gate.A01", "left"),
    "gate_a03": ("gate.A03", "left"),
    "gate_b04": ("gate.B04", "right"),
}
VIA = {
    "direct": ["central_in", "central_out"],
    "east": ["east_in", "east_out"],
    "cafe": ["cafe_in", "cafe_out"],
}


def entries():
    def entry(source, target, mode, path):
        return dict(
            filename=f"{source}-{target}-{mode}.mp4",
            kiosk=source.upper(),
            origin="node.b01" if source == "b01" else "node.checkin",
            edge_ids=path,
            destination=ROUTES[path[-1]][0],
        )

    for source, mode in (
        ("b01", "direct"),
        ("b01", "east"),
        ("b01", "cafe"),
        ("b02", "direct"),
        ("b02", "cafe"),
    ):
        for target in ("a03", "a01", "zone1", "b04"):
            if target == "zone1" and source == "b02":
                continue
            path = (
                list(VIA[mode])
                if source == "b01"
                else (["checkin_cafe", "cafe_out"] if mode == "cafe" else [])
            )
            if target != "zone1":
                path.extend(["hall_" + target[0], "gate_" + target])
            yield entry(source, target, mode, path)
    for source, prefix in (("b01", "b01"), ("b02", "checkin")):
        for target in ("help", "wc", "prayer", "train", "cafe"):
            key = (
                "cafe_in"
                if source == "b01" and target == "cafe"
                else prefix + "_" + target
            )
            yield entry(source, target, "direct", [key])

    for via, mode in (("direct", "central"), ("east", "east")):
        yield entry("b01", "cafe", mode, VIA[via] + ["checkin_cafe"])

    for via, mode in (("direct", "central-cafe"), ("east", "east-cafe")):
        for target in ("a03", "a01", "b04"):
            path = VIA[via] + [
                "checkin_cafe",
                "cafe_out",
                "hall_" + target[0],
                "gate_" + target,
            ]
            yield entry("b01", target, mode, path)

    for via, mode in (("direct", "central"), ("east", "east"), ("cafe", "cafe")):
        for target in ("help", "wc", "prayer", "train"):
            yield entry("b01", target, mode, VIA[via] + ["checkin_" + target])


def prepare_js(tour):
    # Keep the same camera, signs and timing as the interactive tour.
    js = tour.read_text(encoding="utf-8").split("export function mountTour", 1)[0]
    return js + Path(__file__).with_name("footer.js").read_text(encoding="utf-8")


def legs(entry):
    return [dict(to=ROUTES[e][0], turn=ROUTES[e][1]) for e in entry["edge_ids"]]


def render(page, entry, folder, crf):
    filename = entry["filename"]
    p = folder / filename
    started = monotonic()
    count = page.evaluate("route => setRoute(route)", dict(**entry, fps=FPS, legs=legs(entry)))
    page.evaluate("() => Promise.all(scenes.map(scene => scene.ready))")
    parts = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "image2pipe",
        "-framerate",
        str(FPS),
        "-vcodec",
        "mjpeg",
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(crf),
        "-g",
        str(FPS * 2),
        "-threads",
        "3",
        "-movflags",
        "+faststart",
        str(p.with_suffix(".tmp.mp4")),
    ]
    cmd = subprocess.Popen(parts, stdin=subprocess.PIPE)
    try:
        for i in range(0, count, 8):
            frames = page.evaluate(
                "([i, n]) => Array.from({length: n}, (_, j) => paint(i+j))",
                [i, min(8, count - i)],
            )
            for f in frames:
                cmd.stdin.write(base64.b64decode(f.split(",")[1]))
        cmd.stdin.close()
        if cmd.wait():
            raise RuntimeError("ffmpeg")
    finally:
        if cmd.poll() is None:
            cmd.kill()
    p.with_suffix(".tmp.mp4").replace(p)
    print(filename, p.stat().st_size, f"{monotonic() - started:.1f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tour", type=Path, default=Path("apps/tour/tour.js"))
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--crf", type=int, default=30)
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("names", nargs="*")
    parser.add_argument(
        "--group", choices=("all", "base", "extra", "services"), default="all"
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    catalog = list(entries())
    routes = {
        "base": catalog[:30],
        "extra": catalog[30:36],
        "services": catalog[36:],
        "all": catalog,
    }[args.group]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            page = browser.new_page()
            # Exposer les mêmes textures que la borne, sans serveur ni réseau.
            folder = Path(__file__).resolve().parents[2] / "docs/references-3d/cmn"
            origin = "http://rihla.invalid/"
            page.route(origin, lambda route: route.fulfill(content_type="text/html", body="<!doctype html>"))
            for path in folder.glob("*.webp"):
                page.route(origin + "tour/cmn/" + path.name, lambda route, request, file=path: route.fulfill(path=file))
            page.goto(origin)
            page.add_script_tag(content=prepare_js(args.tour))
            for r in routes:
                r["duration_s"] = page.evaluate(
                    "([legs, fps]) => routeTimeline(legs, fps).total / fps", [legs(r), FPS]
                )
            (args.out / "manifest.json").write_text(
                json.dumps(routes, indent=2) + "\n", encoding="utf-8"
            )
            for r in routes:
                if args.names and r["filename"][:-4] not in args.names:
                    continue
                if args.skip_existing and (args.out / r["filename"]).exists():
                    continue
                render(page, r, args.out, args.crf)
        finally:
            browser.close()
