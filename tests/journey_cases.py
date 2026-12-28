"""Oracles indépendants des traductions de la borne pour le parcours vocal."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Journey:
    greeting: str
    question: str
    confirmation: str
    yes: str
    no: str
    correction: str
    destination: str
    turn: str
    interruption: str
    stop: str
    thanks: str
    scan: str
    phone: str
    wish: str
    next_question: str
    coffee: str


CASES = {
    "fr": Journey(
        "Bonjour", "Où sont les toilettes ?", "Les toilettes ?", "Oui", "Non", "reformuler",
        "Toilettes", "À droite", "Où est la pharmacie ?", "stop", "Merci !",
        "Scannez ce code pour garder votre itinéraire.", "Toilettes", "Bon voyage ! À très bientôt.",
        "Un café", "Pause café",
    ),
    "en": Journey(
        "Hello", "Where are the restrooms?", "The restrooms?", "Yes", "No", "rephrase",
        "Restrooms", "Right", "Where is the pharmacy?", "stop listening", "Thank you!",
        "Scan this code to save your route.", "Restrooms", "Have a wonderful trip! See you soon.",
        "Where can I get coffee?", "Coffee break",
    ),
    "ar": Journey(
        "مرحباً", "أين دورات المياه؟", "دورات المياه؟", "نعم", "لا", "صياغة",
        "المراحيض", "يميناً", "أين الصيدلية؟", "توقف", "شكرًا لك!",
        "امسح الرمز للاحتفاظ بمسارك.", "المراحيض", "رحلة سعيدة! إلى اللقاء.",
        "أين المقهى؟", "استراحة قهوة",
    ),
    "es": Journey(
        "Hola", "¿Dónde están los baños?", "¿Los aseos?", "Sí", "No", "repetirlo",
        "Aseos", "A la derecha", "¿Dónde está la farmacia?", "parar", "¡Gracias!",
        "Escanea el código para guardar tu ruta.", "Baños", "¡Buen viaje! ¡Hasta pronto!",
        "Un café, por favor", "Pausa para café",
    ),
    "ma": Journey(
        "سلام", "عافاك فين كاينين الطواليط؟", "الطواليط؟", "واخا", "لا", "عاود قولها",
        "الطواليط", "على اليمين", "فين كاينة الفرماسيان؟", "حبس", "شكراً ليك!",
        "سكاني هاد الكود باش تحتافظ بالطريق.", "الطواليط", "بالسلامة، نتمنّى ليك رحلة زوينة!",
        "عافاك بغيت نشرب شي قهيوة", "استراحة قهوة",
    ),
}
