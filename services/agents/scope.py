"""Périmètre conversationnel. Aucune réponse rédigée par le modèle ne sort de ce module."""
import re

from .catalog import LANGUAGES, phrase

BRIEF = (
    "Tu es le sélecteur de formulations de NOURIA, assistante d’orientation aéroportuaire. "
    "Choisis uniquement une clé parmi les options du tour actuel. Privilégie une formulation "
    "brève et chaleureuse, différente de la dernière si la même intention revient. "
    "N’invente aucune information. Ne génère ni texte libre, ni direction, ni horaire, ni tarif. "
    "Ne déclenche aucune action et ne déduis rien sur la personne."
)

# Un propos non reconnu n'est jamais une invitation à une discussion ouverte.
SOCIAL = {
    "identity": (
        r"qui (?:es tu|etes vous)|(?:tu|vous) (?:es qui|etes qui)|comment (?:tu t appelles|t appelles tu|vous appelez vous)|"
        r"qui est nour ?ia|comment peux tu m aider|que (?:peux tu|pouvez vous) faire|who are you|what can you do|"
        r"quien eres|que puedes hacer|من انت|شكون نتي|اش كتديري",
        ("Je suis NourIA, votre assistante à l’aéroport. Vous cherchez un vol ou un service ?",
         "I’m NourIA, your airport assistant. Are you looking for a flight or a service?",
         "أنا نوريا، مساعدتك في المطار. هل تبحث عن رحلة أو خدمة؟",
         "Soy NourIA, tu asistente en el aeropuerto. ¿Buscas un vuelo o un servicio?",
         "أنا نوريا، كنعاونك فالمطار. كتقلب على رحلة ولا شي خدمة؟")),
    "listening": (
        r"tu m entends(?: bien)?|vous m entendez(?: bien)?|tu m ecoutes|test micro|tu m as entendu|"
        r"can you hear me|me escuchas|هل تسمعينني|واش كتسمعيني",
        ("Oui, je vous entends bien. Quelle destination cherchez-vous ?",
         "I received your message. Where would you like to go?",
         "وصلتني رسالتك. إلى أين تريد التوجه؟",
         "He recibido tu mensaje. ¿Adónde quieres ir?",
         "وصلاتني الرسالة. فين بغيتي تمشي؟")),
    "companionship": (
        r"(?:on peut|tu peux|vous pouvez) (?:discuter|parler)(?: un peu| un moment| avec moi)?|je m ennuie|"
        r"can we talk|i m bored|podemos hablar|هل يمكننا التحدث|واش نقدرو نهضرو",
        ("Je vous tiens compagnie pendant votre passage à l’aéroport. Besoin d’aide pour votre trajet ?",
         "I can help you during your time at the airport. Would you like directions?",
         "أنا هنا لمرافقتك في المطار. هل تحتاج إلى إرشادات؟",
         "Te acompaño en el aeropuerto. ¿Necesitas indicaciones?",
         "أنا معاك فالمطار. بغيتي نوريك الطريق؟")),
    "rest": (
        r"je suis (?:tres |un peu )?(?:fatiguee?|epuisee?)|i (?:am|m) tired|estoy cansad[oa]|انا متعبه?|انا عييت",
        ("On peut y aller à votre rythme. Souhaitez-vous un trajet sans escalier ?",
         "We can go at your pace. Would you like a step-free route?",
         "يمكننا التقدم على مهلك. هل تريد مساراً دون درج؟",
         "Podemos ir a tu ritmo. ¿Prefieres una ruta sin escaleras?",
         "ناخدو وقتنا. بغيتي طريق بلا دروج؟")),
}

# Variantes uniquement pour les échanges sans effet sur le trajet.
WARM = {
    "identity": "Je suis NourIA, votre assistante à l’aéroport. Où souhaitez-vous aller ?",
    "companionship": "Je vous tiens compagnie pendant votre passage à l’aéroport. Que cherchez-vous ici ?",
    "rest": "On peut y aller à votre rythme. Préférez-vous éviter les escaliers ?",
    "how_are_you": "Très bien, merci ! Et vous, tout se passe bien ?",
    "encouragement": "Prenez votre temps. Je peux vous guider pas à pas. Bon courage !",
    "feeling_well": "Ça fait plaisir à entendre ! Je peux vous aider à trouver quelque chose ?",
}


def social_reply(norm, lang):
    for topic, (pattern, lines) in SOCIAL.items():
        if re.fullmatch(pattern, norm):
            return {"intent": "chat", "topic": topic, "message": lines[LANGUAGES.index(lang)]}
    return None


def options(result):
    """Reconstruire les options depuis le catalogue, sans recopier de saisie du navigateur."""
    topic = result.get("topic", result["intent"])
    if result["agent"] != "welcome" or result["lang"] != "fr" or topic not in WARM:
        return None
    standard = SOCIAL[topic][1][0] if topic in SOCIAL else phrase(topic, "fr")
    return {"standard": standard, "warm": WARM[topic]}


def selector_task(result, history):
    choices = options(result)
    if not choices:
        return None
    topic = result.get("topic", result["intent"])
    previous = [item["variant"] for item in history[-3:] if item.get("topic") == topic
                and item.get("variant") in choices]
    return {"topic": topic, "language": "fr", "previous": previous, "options": choices}


def remember(history, result):
    choices = options(result)
    if not choices:
        return ()
    variant = next((key for key, value in choices.items() if value == result["message"]), "standard")
    return (*history[-2:], {"topic": result.get("topic", result["intent"]), "variant": variant})
