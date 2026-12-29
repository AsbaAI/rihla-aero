"""Exporter le guide de recette hors ligne depuis un commit Git avec Pandoc 3."""

import argparse
import base64
import html
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
GUIDE = "docs/deploiement/"
CHAPTERS = {
    "README": "Choix du profil",
    "architecture": "Architecture",
    "sur-site": "Sur site",
    "plan": "Plan",
    "hybride": "Hybride",
    "qualification": "Qualification",
    "exploitation": "Exploitation",
    "adapter": "Autres secteurs",
    "verification": "Vérifications",
    "modeles/site": "Fiche site",
    "modeles/decision": "Décision",
    "modeles/livraison": "Livraison",
    "modeles/incident": "Incident",
}
STYLE = """
*{box-sizing:border-box}html{scroll-padding-top:1rem}
body{margin:0;color:#173737;background:#f6f7f3;font:17px/1.6 system-ui,sans-serif}
main,header{max-width:1080px;margin:auto;padding:1.2rem clamp(1rem,4vw,3rem)}
header{background:#063c34;color:white;padding-block:2rem}
header b{font-size:2rem;letter-spacing:.07em;color:#e5c478}
header p{font-size:1.5rem;font-weight:600;margin:.5rem 0}
nav{display:flex;flex-wrap:wrap;gap:.45rem;margin-top:1.3rem}
a{color:#006550;text-underline-offset:.2em;overflow-wrap:anywhere}
nav a{color:white;border:1px solid #60958e;border-radius:.35rem;padding:.3rem .6rem;font-size:.94rem}
section{padding:1.2rem 0 2rem;border-bottom:1px solid #b1c6be}
h1,h2,h3{line-height:1.24;color:#06463b}h1{font-size:clamp(1.7rem,4vw,2.4rem)}
h2{font-size:1.38rem;margin-top:2rem}img{display:block;max-width:100%;margin:auto}
table{width:100%;display:block;overflow:auto;border-collapse:collapse;font-size:.92em;background:white}
th,td{text-align:left;vertical-align:top;padding:.65rem;border:1px solid #cfdcd7;min-width:8rem}
th{background:#e2eee9}pre{padding:1rem;overflow:auto;background:#103b36;color:white;border-radius:.5rem}
code{font: .9em/1.55 ui-monospace,monospace}p code,td code,li code{overflow-wrap:anywhere}
li{margin:.4em 0}li pre code{overflow-wrap:normal}
@media print{body{font-size:10pt;background:white}header,header b,nav a,pre{background:white;color:black}
section{break-before:page;border:0}section>a{display:none}pre{white-space:pre-wrap;overflow-wrap:anywhere}
img,tr,pre{break-inside:avoid}h1,h2,h3{break-after:avoid}table{display:table;table-layout:fixed}td,th{overflow-wrap:anywhere;min-width:0}}
"""


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def render():
    commit = git("rev-parse", "HEAD").decode().strip()
    url = f"https://github.com/AsbaAI/rihla-aero/tree/{commit}/"
    ids = {GUIDE + name + ".md": name.replace("/", "-") for name in CHAPTERS}
    nav = []
    sections = []
    for path, key in ids.items():
        nav.append(f'<a href="#{key}">{CHAPTERS[path[len(GUIDE):-3]]}</a>')
        body = subprocess.check_output(
            ["pandoc", "-f", "gfm-raw_html", "-t", "html5", "--wrap=none", "--no-highlight"],
            input=git("show", f"{commit}:{path}"),
        ).decode()

        def rewrite(match, path=path):
            attr, ref = match.groups()
            parts = urlsplit(html.unescape(ref))
            if parts.scheme or parts.netloc:
                return match.group()
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(parts.path))) if parts.path else path
            if attr == "src":
                if not target.startswith(GUIDE + "schemas/") or not target.endswith(".svg"):
                    raise ValueError(target)
                data = base64.b64encode(git("show", f"{commit}:{target}")).decode()
                return f'src="data:image/svg+xml;base64,{data}"'
            if target in ids:
                suffix = "--" + unquote(parts.fragment) if parts.fragment else ""
                return f'href="#{ids[target]}{html.escape(suffix)}"'
            return f'href="{url}{quote(target)}{html.escape("#" + parts.fragment if parts.fragment else "")}"'

        body = re.sub(r'(href|src)="([^"]+)"', rewrite, body)
        body = body.replace(' id="', f' id="{key}--')
        sections.append(f'<section id="{key}">{body}<a href="#sommaire">Retour au sommaire ↑</a></section>')
    page = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>NOURIA · Déploiement et exploitation</title><style>{STYLE}</style></head>
<body><header id="sommaire"><b>NOURIA</b><p>Déploiement et exploitation</p>
Recette interne · révision {commit[:12]} · Les guides et schémas sont intégrés.
Les liens vers le code et les fichiers sources ouvrent GitHub.
<nav aria-label="Sommaire">{''.join(nav)}</nav></header><main>{''.join(sections)}</main></body></html>"""
    anchors = set(re.findall(r' id="([^"]+)"', page))
    missing = set(re.findall(r'href="#([^"]+)"', page)) - anchors
    if missing:
        raise ValueError(sorted(missing))
    return page


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    output = cli.parse_args().destination
    content = render()
    with output.open("x", encoding="utf-8") as file:
        file.write(content)
    print(output)
