"""Lecture locale, best effort. Aucun texte libre ne quitte ce module."""
import os
import re
import shutil
import subprocess

import numpy as np

try:
    import zxingcpp
except ImportError:
    zxingcpp = None

_CODE = re.compile(r"([A-Z][A-Z0-9]|[0-9][A-Z])\s?([0-9]{1,5})")
_LABEL = re.compile(r"\b(?:VOL|FLIGHT|FLT)\s*[:#-]?\s*(" + _CODE.pattern + r")\b")
_MATCH = re.compile(r"RIHLA:MATCH:([A-Z0-9]{2,16})")


def _normalize(value):
    match = _CODE.fullmatch(value.strip().upper())
    if not match:
        return None
    carrier, number = match.groups()
    return carrier + str(int(number)) if 0 < int(number) <= 9999 else None


def extract_code(text, *, ocr=False):
    """Code court, champ vol BCBP mono-tronçon ou ligne OCR non ambiguë."""
    if not isinstance(text, str) or len(text) > 4096:
        return None
    text = text.upper()
    if not ocr and len(text) >= 60 and text.startswith("M"):
        if (text[:2] != "M1" or not re.fullmatch("[A-Z]{6}", text[30:36])
                or not re.fullmatch("[0-9]{3}", text[44:47])):
            return None
        return _normalize(text[36:39].strip() + text[39:44].strip())
    if not ocr:
        return _normalize(text)
    labels = {_normalize(m[1]) for m in _LABEL.finditer(text)}
    lines = {_normalize(line.strip(" \t#*:-.\u201c\u201d")) for line in text.splitlines()}
    candidates = (labels | lines) - {None}
    return candidates.pop() if len(candidates) == 1 else None


def parse_ticket(text: str):
    """Même contrat pour lecteur USB et code 2D. Aucun contrôle de validité d'entrée."""
    if text.lstrip().upper().startswith("RIHLA:MATCH"):
        match = _MATCH.fullmatch(text)
        # Un marqueur incorrect ne doit jamais entraîner une recherche de vol par OCR.
        return (match[1] if match else None), "match"
    code = extract_code(text)
    return (code, "barcode") if code else (None, None)


def read_ticket(gray: np.ndarray, *, ocr=False):
    """Entrée en niveaux de gris, sortie limitée à un identifiant et sa méthode."""
    if zxingcpp is not None:
        try:
            codes = set()
            for barcode in zxingcpp.read_barcodes(gray):
                if not barcode.valid:
                    continue
                text = barcode.text
                code, method = parse_ticket(text)
                if code:
                    codes.add((code, method))
                elif method == "match":
                    return None, "match"
                elif len(text) >= 60 and re.match(r"^M[0-9]", text, re.IGNORECASE):
                    # Un BCBP multi-tronçon ou inexploitable impose le choix manuel.
                    # L'OCR d'une seule ligne ne peut pas trancher l'itinéraire.
                    return None, None
        except (ValueError, RuntimeError, UnicodeError):
            codes = set()
        if codes:
            return codes.pop() if len(codes) == 1 else (None, None)
    if not ocr or not shutil.which("tesseract"):
        return None, None
    h, w = gray.shape
    pgm = f"P5\n{w} {h}\n255\n".encode() + gray.tobytes()
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11"],
            input=pgm, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            # Éviter que l'OCR monopolise les cœurs utilisés par le rendu et les capteurs.
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            timeout=2, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None, None
    code = extract_code(result.stdout.decode("utf-8", errors="replace"), ocr=True)
    return (code, "ocr") if code else (None, None)
