"""Rapprocher un mot mal transcrit d'un lieu ou d'un service connu de la borne.

N'intervient que si aucune règle n'a reconnu la demande. Le mot retenu est
remplacé par le terme du vocabulaire, puis la demande repasse par les règles
habituelles et la carte de confirmation (« Toilettes ? »). Les alertes
(urgence, police, enfant perdu) ne sont jamais devinées : elles restent
réservées aux formulations explicites.
"""
from difflib import SequenceMatcher
import re

# Ressemblance minimale, orthographe ou prononciation : 60 % pour un mot
# d'au moins cinq lettres, davantage pour un mot court, plus ambigu.
THRESHOLD = 0.60
SHORT_THRESHOLD = 0.75
# Écart minimal avec le deuxième service le plus proche, sinon on ne devine pas.
MARGIN = 0.08
# Ressemblance minimale exigée à la fois sur l'écrit et sur le son.
FLOOR = 0.55

# Mots courants de la demande, jamais pris pour un lieu.
_STOPWORDS = frozenset("""
bonjour bonsoir salut merci aller trouver cherche chercher voudrais voulais veux pouvez
pourriez besoin comment plait avec dans pour sont quelle quels quelles quand alors aussi
encore toujours juste vraiment voila oui non madame monsieur hello please thanks thank where
would could there which about going want need find looking hola gracias donde quiero
necesito favor esta estan para buenos buenas como salam kayn kayna bghit fin
premier premiere deuxieme troisieme quatrieme dernier derniere suivant suivante precedent
precedente autre autres encore chose choses celle celui ceux celles contenu bruit rien
first second third fourth last next previous other another thing nothing
musique music musica
primero primera segundo segunda tercero tercera ultimo ultima siguiente otro otra cosa nada
""".split())

# Termes des règles qui ne désignent pas un lieu, ou trop courts pour être
# devinés sans risque (« soleil » n'est pas « soif », « femme » n'est pas « faim »).
_NOT_PLACES = frozenset("""
faim soif boire manger pause beber comer drink food hungry thirsty dejeuner nourriture
petit dejeuner snacks prier pray rezar game score lagare lgare lgar tran salla nsali
nselli nsalli
""".split()) | {"petit dejeuner"}

# Une longue phrase sans aucune tournure de demande vient plutôt d'une
# conversation ou d'une télévision : « on se retrouve » n'est pas « restroom ».
_REQUEST = re.compile(
    r"\b(?:ou|aller|cherche|chercher|trouver|trouve|veux|voudrais|besoin|comment|direction|montre[rz]?|"
    r"indique[rz]?|emmene[rz]?|where|find|looking|need|want|go|show|donde|busco|quiero|necesito|ir|"
    r"fin|fayn|bghit|nemchi|kayn|kayna)\b|[\u0600-\u06ff]")
SPEECH_WORDS, SPEECH_THRESHOLD = 7, 0.85

_PLAIN = re.compile(r"^[^\W\d_]+(?: [^\W\d_]+)*$")


def _alternatives(pattern: str) -> list[str]:
    """Les termes d'une règle (« toilettes|taxis?|rest ?rooms?|… ») sous leur forme simple."""
    words = []
    for part in pattern.split("|"):
        part = re.sub(r"\(\?:[^()]*\)\?", "", part.strip())  # compléments facultatifs
        part = part.replace(" ?", "")
        part = re.sub(r"(?:\[s\]\?|s\?|e\?)$", "", part).strip()
        if (_PLAIN.match(part) and len(part.replace(" ", "")) >= 4 and part not in words
                and part not in _NOT_PLACES):
            words.append(part)
    return words


def build_vocabulary(rules: dict[str, str]) -> list[tuple[str, str]]:
    """(terme, service) pour chaque terme littéral des règles fournies."""
    vocabulary = []
    for service, pattern in rules.items():
        for word in _alternatives(pattern):
            vocabulary.append((word, service))
    return vocabulary


def sound(word: str) -> str:
    """Clé phonétique approximative pour le français, l'anglais et l'espagnol."""
    w = word.replace(" ", "")
    if not w.isascii():
        # Arabe : l'article et les variantes de lettres ne distinguent pas deux lieux.
        w = re.sub(r"^ال(?=..)", "", w)
        return w.translate(str.maketrans("ةىأإآ", "هيااا"))
    for a, b in (("eau", "o"), ("ph", "f"), ("qu", "k"), ("ck", "k"), ("ch", "sh"),
                 ("oi", "wa"), ("ou", "u"), ("au", "o"), ("ai", "e"), ("ei", "e"),
                 ("y", "i"), ("z", "s"), ("x", "ks"), ("gn", "ni")):
        w = w.replace(a, b)
    w = re.sub(r"c(?=[eis])", "s", w)
    w = w.replace("c", "k")
    w = re.sub(r"(?<!s)h", "", w)
    w = re.sub(r"(.)\1+", r"\1", w)
    # Lettres finales muettes en français (« toilettes », « bagages »).
    w = re.sub(r"(?:es|e|s|t|x|d)$", "", w) or w
    return w


def similarity(heard: str, word: str) -> float:
    if not heard.isascii():
        return SequenceMatcher(None, sound(heard), sound(word)).ratio()
    raw = SequenceMatcher(None, heard, word).ratio()
    spoken = SequenceMatcher(None, sound(heard), sound(word)).ratio()
    # L'orthographe et la prononciation doivent toutes deux rester proches :
    # « autre » sonne un peu comme « autocar » mais ne s'écrit pas pareil.
    if min(raw, spoken) < FLOOR:
        return 0.0
    return max(raw, spoken)


def _candidates(norm: str) -> list[str]:
    tokens = [t for t in norm.split() if t not in _STOPWORDS and not t.isdigit()]
    # Un mot coupé en deux par la transcription (« toi lettes »).
    joined = [a + b for a, b in zip(tokens, tokens[1:]) if len(a) <= 4 or len(b) <= 4]
    return [t for t in tokens + joined if len(t) >= 4]


def closest(norm: str, vocabulary: list[tuple[str, str]]) -> tuple[str, str, float] | None:
    """(mot entendu, terme reconnu, score) si un seul service ressort nettement."""
    best: dict[str, tuple[float, str, str]] = {}
    strict = len(norm.split()) >= SPEECH_WORDS and not _REQUEST.search(norm)
    for heard in _candidates(norm):
        limit = SPEECH_THRESHOLD if strict else THRESHOLD if len(heard) >= 5 else SHORT_THRESHOLD
        for word, service in vocabulary:
            # Comparer des écritures comparables : latin avec latin, arabe avec arabe.
            if heard.isascii() != word.replace(" ", "").isascii():
                continue
            target = word.replace(" ", "")
            # Comme Soundex, garder le premier son : « voiture » n'est pas « nourriture ».
            if heard.isascii() and sound(heard)[:1] != sound(target)[:1]:
                continue
            score = similarity(heard, target)
            if score >= limit and score > best.get(service, (0,))[0]:
                best[service] = (score, heard, word)
    if not best:
        return None
    ranked = sorted(best.values(), reverse=True)
    others = [entry[0] for entry in ranked[1:]]
    score, heard, word = ranked[0]
    if others and score - others[0] < MARGIN:
        return None
    return heard, word, score
