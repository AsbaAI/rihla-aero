"""Vérification hors réseau du dossier d’installation et de ses gabarits."""

import csv
import json
from pathlib import Path
import re
import unittest
from urllib.parse import unquote
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GUIDES = DOCS / "deploiement"
DEPLOY = ROOT / "deploy"


class Dossier(unittest.TestCase):
    def test_internal_links_and_index(self):
        pages = [ROOT / "README.md", *DOCS.rglob("*.md")]
        seen = set()
        for page in pages:
            for ref in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                path, _, anchor = unquote(ref).partition("#")
                if "://" in path or path.startswith("mailto:"):
                    continue
                target = (page.parent / path).resolve() if path else page
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (page, ref))
                if page == DOCS / "README.md":
                    seen.add(target)
                if anchor and target.suffix == ".md" and target.is_relative_to(GUIDES):
                    headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                    self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                           for h in headings], (page, ref))
        for page in pages:
            if page != DOCS / "README.md" and not page.is_relative_to(GUIDES):
                self.assertIn(page, seen)

    def test_schema_sources_and_renders(self):
        sources = list((GUIDES / "schemas").glob("*.dot"))
        self.assertGreaterEqual(len(sources), 4)
        content = "\n".join(p.read_text(encoding="utf-8") for p in GUIDES.glob("*.md"))
        for dot in sources:
            svg = dot.with_suffix(".svg")
            self.assertIn(f"(schemas/{dot.name})", content)
            self.assertIn(f"(schemas/{svg.name})", content)
            graph = ElementTree.parse(svg).getroot()
            self.assertIn("viewBox", graph.attrib)
            self.assertTrue(graph.findall(".//{*}text"))
            self.assertFalse(graph.findall(".//{*}script"))

    def test_csv_and_profiles(self):
        for path in (GUIDES / "modeles").glob("*.csv"):
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertTrue(rows)
            for row in rows:
                self.assertNotIn(None, row, path)
                self.assertNotIn(None, row.values(), path)
            if path.name == "recette.csv":
                self.assertEqual(len({r["id"] for r in rows}), len(rows))
                self.assertTrue(all(r["resultat"] == "NON_TESTE" for r in rows))
                self.assertTrue({"fr", "en", "ar", "es", "ma"} <= {r["langue"] for r in rows})
        site = json.loads((DEPLOY / "site-exemple.json").read_text(encoding="utf-8"))
        self.assertFalse(site["flights"])
        for profile in ("borne", "plan"):
            file = DEPLOY / f"{profile}.env.example"
            env = dict(row.split("=", 1) for row in file.read_text(encoding="utf-8").splitlines()
                       if row and not row.startswith("#"))
            self.assertIn(env["NOURIA_KIOSK_ID"], site["kiosks"])
            self.assertEqual(env["RIHLA_LLM_CALLS_PER_MIN"], "0")
            unit = (DEPLOY / f"nouria-{profile}.service").read_text(encoding="utf-8")
            self.assertIn(f"EnvironmentFile=/etc/nouria/{profile}.env", unit)
            self.assertIn("User=nouria", unit)
            self.assertIn("ExecStartPre=", unit)
        for path in DEPLOY.glob("*.env.example"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?m)^[A-Z_]*(TOKEN|PASSWORD|KEY)=.+")
