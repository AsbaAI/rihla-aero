"""Prépare la démo autonome de NOURIA pour un poste sans accès réseau."""
import argparse
import base64
import html
import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "apps" / "terminal"
MODULES = {
    "fan-languages": "fanLanguages", "languages-extra": "extraLabel",
    "sign-labels": "signLabels", "labels": "label",
    "icons": "icon", "map": "renderMap", "portrait": "welcomePortrait",
}


def read(name):
    return (APP / name).read_text(encoding="utf-8")


def asset(name):
    path = APP / name.lstrip("/")
    mime = {".svg": "image/svg+xml", ".webp": "image/webp", ".woff2": "font/woff2"}[path.suffix]
    content = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{content}"


def script(name):
    # Les modules partagés ont uniquement des imports nommés sur une ligne.
    code = re.sub(r"^import .*?;$", "", read(name), flags=re.M)
    return re.sub(r"^export (?=function |const )", "", code, flags=re.M)


def export():
    css = read("portrait.css") + "\n" + read("demo/presentation.css")
    css = re.sub(r"url\((/[^)]+)\)", lambda m: f"url({asset(m[1])})", css)
    images = {p.stem: asset(str(p.relative_to(APP))) for p in sorted((APP / "portrait").glob("??.webp"))}
    parts = ["const assets = " + json.dumps(images) + ";"]
    for name, symbol in MODULES.items():
        parts.append(f"const {symbol} = (() => {{\n{script(name + '.js')}\nreturn {symbol};\n}})();")
    parts.append(script("demo/presentation.js"))
    js = "\n".join(parts).replace('"/portrait/" + number + ".webp"', "assets[number]")
    js = js.replace("/demo/pass.svg", asset("demo/pass.svg"))
    js = js.replace("scene(-1);\nif (location.hash", '$("localHome").onclick = reset;\nscene(-1);\nif (location.hash')
    doc = read("demo/index.html").replace("/emblem.svg", asset("emblem.svg")).replace("/portrait/01.webp", images["01"])
    doc = re.sub(r'<link rel="stylesheet".*?>|<script type="module".*?</script>', "", doc)
    doc = doc.replace('href="/" aria-label="Quitter la démonstration"',
                      'href="#accueil" id="localHome" aria-label="Retour au début"')
    doc = doc.replace("<span>Quitter</span>", "<span>Début</span>")
    licenses = "\n".join(html.escape(read(f"fonts/{font}.LICENSE")) for font in ("manrope", "fraunces"))
    doc = doc.replace("</head>", f"<style>{css}</style></head>")
    return doc.replace("</body>", f'<script type="module">{js}</script><template>{licenses}</template></body>')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.parse_args().output.write_text(export(), encoding="utf-8")
