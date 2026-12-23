"""Vérifier les liens du résumé et les preuves citées par la revue et les user stories."""

import ast
from pathlib import Path
import re
import unittest
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


class Documentation(unittest.TestCase):
    def test_stories_and_references(self):
        functions = set()
        for test in (ROOT / "tests").glob("*.py"):
            tree = ast.parse(test.read_text(encoding="utf-8"))
            functions.update(
                n.name
                for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            )
        for page in (ROOT / "README.md", *(ROOT / "docs").glob("*.md")):
            content = page.read_text(encoding="utf-8")
            for ref in re.findall(r"\]\(([^)]+)\)", content):
                target = ref.split("#")[0]
                if target and "://" not in target:
                    self.assertTrue(
                        (page.parent / unquote(target)).exists(), (page, ref)
                    )
            if page.name == "revue.md":
                for name in re.findall(r"`((?:test_|exercise)\w+)`", content):
                    self.assertIn(name, functions)
        stories = (ROOT / "docs/user-stories.md").read_text(encoding="utf-8")
        rows = [line for line in stories.splitlines() if line.startswith("| US")]
        self.assertEqual(
            [line.split("|")[1].strip() for line in rows],
            [f"US{n:02}" for n in range(1, 40)],
        )
        for line in rows[:28] + rows[34:]:
            reference = line.split("|")[-2].strip().strip("`")
            self.assertIn(reference, functions, line)
