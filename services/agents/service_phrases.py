"""Expressions du voyageur et réponses pour les services absents du plan."""

import re

from .catalog import LANGUAGES


def _words(pattern: str) -> re.Pattern:
    return re.compile(r"\b(?:" + pattern + r")\b")


# Les synonymes restent attachés à un seul service connu. Le routeur conserve
# ainsi l'ordre des demandes multiples et applique les réglages de la borne.
_TOILET = (
    r"petit coin|toiletes?|etoilettes?|ouaters?|ve ce|pipi|lavabos?|vespasiennes?|water closets?|les cabinets|petits coins|"
    r"toi lett?es?|(?:me |se |nous )?laver les mains|double (?:ve|v) (?:ce|se|c)|"
    r"me repoudrer|faire pipi|freshen up|loo|wash (?:my|our) hands|lavarme las manos|"
    r"بيت الماء|بيت الما|بيت الراحة|دار الراحة|الطواليطات|طواليطات|الطواليت|طواليت|twailet|twallet|twalet"
)
_PRAYER = (
    r"(?:faire )?(?:mes |ses |les |des )?ablutions?|me recueillir|salle de recueillement|"
    r"salle de culte|salate|salates|mousalla|moussala|msala|wudu|wudhu|"
    r"abluciones|(?:ال)?وضوء|نتوضا|اتوضا|نصليو|لمصلي|(?:ان|اين|يمكنني|اريد) اصلي"
)
_PHARMACY = (
    r"medicaments?|pharmaciens?|pharmaciennes?|acheter (?:des |un )?pansements?|"
    r"pharmacist|medicines?|medication|medicamentos?|medicinas?|"
    r"(?:ال)?(?:دواء|ادوية|دوا|فرماسيان|فارماسيان|فارماسي)"
)
_CAFE = (
    r"grignoter|casser la croute|casse croute|me restaurer|se restaurer|boissons?(?: chaudes?| froides?)?|"
    r"restauration|sandwichs?|encas|viennoiseries?|(?:du|un|le) (?:petit |bon )?the(?: a la menthe)?|the a la menthe|"
    r"(?:un )?verre d eau|(?:une )?bouteille d eau|"
    r"expresso|chocolat chaud|croissants?|rien avale depuis (?:ce matin|hier)|manger un morceau|"
    r"something (?:warm|hot) to drink|una taza de te|كاس ديال اتاي|"
    r"petit creux|(?:grab|have) a bite|a cup of tea|breakfast|lunch|"
    r"desayunar|desayuno|almorzar|tengo hambre|tengo sed|(?:ال)?وجبة|جوعان|جيعان|عطشان|نتغدي"
)
# « Je cherche un médicament pour ma fille » ne signale pas une disparition.
# Le routeur enlève seulement le groupe « cherche un médicament » de ce test.
FAMILY_SERVICE = "|".join((_TOILET, _PRAYER, _PHARMACY, _CAFE, "table a langer|espace bebe"))

_ALIASES = (
    (_words(_TOILET), "toilettes"),
    (_words(_PRAYER), "priere"),
    (_words(_PHARMACY), "pharmacie"),
    (_words(_CAFE), "cafe"),
    (_words(r"faire (?:mon |le )?check in|faire enregistrer (?:mes |ma |mon )?"
            r"(?:valises?|bagages?)|(?:confier|remettre|mettre en soute|faire partir en soute) "
            r"(?:mes |ma |mon |les |la |le )?(?:valises?|bagages?)|"
            r"(?:drop off|check) (?:my |our |a )?(?:luggage|baggage|suitcases?|bags?)|"
            r"(?:تسليم|ندفع|نسلم) (?:ال)?(?:امتعة|حقايب|حقائب|باگاج|باݣاج)"), "enregistrement"),
    (_words(r"tapis (?:roulant )?(?:a |des? |pour les )?(?:bagages?|valises?)|"
            r"carrousel (?:des? |a )?(?:bagages?|valises?)|"
            r"(?:bag(?:gage)?|luggage) (?:reclaim|carousel|belt)|cinta de (?:maletas|equipajes?)|"
            r"(?:سير|حزام) (?:ال)?(?:حقايب|حقائب|امتعة)"), "livraison bagages"),
    (_words(r"(?:chercher|reprendre|reprends|recupere|recuperons|ramasser) "
            r"(?:mes|ma|mon|les|la|le|nos) (?:bagages?|valises?)"), "recuperer bagages"),
    (_words(r"changer d avion|changement d avion|deuxieme avion|change planes|cambiar de avion|نبدل الطيارة"),
     "correspondance"),
    (_words(r"rejoindre le centre ville|aller (?:au|en) centre ville|aller en ville|"
            r"get (?:downtown|to (?:the )?city cent(?:re|er))|ir al centro|نمشي لوسط المدينة"), "transport"),
    (_words(r"guichet d orientation|point d orientation|comptoir d aide|information desk|mostrador de ayuda"),
     "information"),
    (_words(r"(?:je ne peux pas|je peux pas|je n arrive pas a|j ai du mal a) (?:monter|prendre|utiliser) "
            r"(?:les |des |d )?(?:escaliers?|marches?)|sans montee d escalier|"
            r"i (?:cannot|can t) (?:climb|use|take) (?:the )?stairs|no puedo subir escaleras|"
            r"ما نقدرش نطلع الدروج"), "sans marches"),
)

# Ne réduire une correction orale que si elle désigne un lieu ou une
# référence explicite. « Je ne trouve pas les toilettes » est une recherche.
_PLACE = (
    r"(?:(?:la|le|les|l|de|du|des|un|une|au|aux) )?"
    r"(?:gare|toilettes?|w ?c|sanitaires|(?:salle de )?prieres?|mosquee|cafes?|pharmacies?|"
    r"restrooms?|washrooms?|bathrooms?|toilets?|coffee|pharmacy|prayer room|train station|"
    r"aseos?|banos?|cafeteria|farmacia|sala de oracion|estacion de tren|"
    r"الحمام|المراحيض|دورات المياه|الصيدلية|المصلي|المصلى|المقهي|المقهى|القهوة|الطواليط|الفرماسيان|"
    r"enregistrement|accueil|porte [a-z] ?\d{1,2}|vol [a-z]{2} ?\d{2,4})\b"
)
_REFUSAL = re.compile(
    r"^(?:euh )?(?:non )?(?:pas|je (?:ne )?(?:veux|voulais|cherche|cherchais|souhaite|vais) (?:pas|plus)|"
    r"(?:j ai|je n ai) (?:pas|plus) (?:dit|demande|besoin)|c est pas|ce n est pas) "
    r"(?:aller a |aller |a |rejoindre |trouver |de |d |d aller a )?" + _PLACE
)
_CHANGE = re.compile(
    r"\b" + _PLACE + r" (?:(?:euh|uh|um) )?(?:(?P<no>non|no|لا|ماشي)(?: plutot)?|"
    r"je voulais dire|plutot|i meant|i mean|rather|mejor dicho|quise decir|اقصد|قصدي)(?: |$)"
)
_EXCLUSION = re.compile(r" (?:et |mais )?(?:pas|et non) " + _PLACE + r"(?: merci| svp| s il vous plait)?$")
_PLACE_MENTION = re.compile(r"\b" + _PLACE)


def corrected_request(norm: str) -> str:
    """Garder la demande corrigée, ou demander une reformulation si elle manque."""
    # Ne pas envoyer le voyageur vers le lieu qu'il vient de refuser.
    if re.match(r"^(?:i (?:don t|do not) (?:want|need)|no (?:quiero|necesito)|"
                r"لا (?:اريد|احتاج)|ما ?بغيتش|ma ?bghitch)\b", norm):
        correction = re.split(r"\b(?:but|instead i want|pero|sino|لكن|بل|ولكن)\b", norm, maxsplit=1)
        return correction[1].strip() if len(correction) == 2 else ""
    # « La pharmacie, non, plutôt les toilettes ». Le dernier lieu doit être
    # explicite, sinon « un café plutôt chaud » perdrait son seul lieu.
    for change in _CHANGE.finditer(norm):
        rest = change.string[change.end():]
        if re.match(r"^(?:no (?:quiero|necesito)|لا (?:اريد|احتاج)|ما ?بغيتش|not |pas )", rest):
            return ""
        if _PLACE_MENTION.search(rest):
            norm = rest
        elif change["no"]:
            return ""
    if re.fullmatch(r"j ai (?:deja )?trouve " + _PLACE, norm):
        return ""
    if refused := _REFUSAL.match(norm):
        rest = norm[refused.end():].strip()
        norm = re.sub(r"^(?:(?:mais|plutot|je voulais dire|je veux) )+", "", rest)
        if norm in {"merci", "svp", "s il vous plait", "non", "du tout"} or _REFUSAL.match(norm):
            return ""
    if exclusion := _EXCLUSION.search(norm):
        before = norm[:exclusion.start()]
        if _PLACE_MENTION.search(before):
            return before
    return norm


# Un service non localisé mène au comptoir d'information. Les seules chaînes
# qui pourront être affichées ou prononcées viennent de cette table.
_UNMAPPED = (
    (_words(r"wi ?fi(?: connection)?|internet(?: connection)?|connexion sans fil|acces au reseau|"
            r"me connecter (?:au reseau|en ligne)|(?:ال)?(?:واي فاي|ويفي|وايفاي|انترنت|انترنيت)"),
     ("Le Wi-Fi", "Wi-Fi access", "الواي فاي", "El wifi", "الويفي")),
    (_words(r"(?:bureau|taux) de change|faire du change|(?:changer|echanger|convertir) "
            r"(?:(?:de l|des|du|mes|les|mon|nos|ses|\d{1,6}) )?(?:argent|devises|euros?|dollars?|dirhams?)|"
            r"(?:currency|money) exchange|exchange (?:cash|money|euros)|cambio de (?:divisas|moneda)|"
            r"cambiar dinero|(?:مكتب )?(?:الصرف|صرف العملات)|نبدل الفلوس"),
     ("Bureau de change", "Currency exchange", "مكتب الصرف", "Cambio de moneda", "مكتب الصرف")),
    (_words(r"distributeur (?:automatique de billets|de billets|automatique)|"
            r"retirer (?:de l argent|du liquide|du cash|des especes|des dirhams)|"
            r"guichet automatique|dab|atm|cash machine|withdraw cash|cajero automatico|(?:ال)?صراف (?:ال)?الي"),
     ("Retrait d’argent", "Cash withdrawal", "سحب المال", "Sacar dinero", "نسحب الفلوس")),
    (_words(r"(?:borne|station|point) de recharge|(?:re)?charger (?:mon|un|le) (?:portable|telephone|mobile)|"
            r"(?:plus|peu) de batterie|(?:batterie|telephone|portable) (?:est )?(?:a plat|vide)|"
            r"prises? (?:electriques?|usb|pour (?:mon |le )?(?:telephone|chargeur))|"
            r"charging (?:point|station)|charge my phone|cargar (?:mi |el )?(?:movil|telefono)|"
            r"شحن (?:ال)?هاتف|نشارجي (?:ال)?تليفون"),
     ("Recharge du téléphone", "Phone charging", "شحن الهاتف", "Cargar el móvil", "شحن التليفون")),
    (_words(r"consignes? (?:a |de |pour les )?(?:bagages?|valises?)|consigne(?: svp| s il vous plait| merci)?$|"
            r"(?:laisser|garder|stocker) (?:ma|mes|mon|les) (?:valises?|bagages?) (?:quelques heures|en consigne)|"
            r"(?:luggage|baggage) (?:lockers?|storage)|left luggage|consigna de equipajes?|حفظ الامتعة"),
     ("Consigne à bagages", "Luggage storage", "حفظ الأمتعة", "Consigna de equipaje", "حفظ الباگاج")),
    (_words(r"table a langer|espace bebe|changer (?:la couche|mon bebe|le bebe)|"
            r"baby changing (?:room|table)|cambiador de bebes|تغيير الحفاضات"),
     ("Espace bébé", "Baby changing", "غرفة تغيير الحفاضات", "Cambiador de bebés", "تبديل الحفاظة")),
    (_words(r"salon (?:vip|d affaires|business)|(?:airport |business |vip )?lounge|sala vip|(?:صالة|قاعة) كبار الشخصيات"),
     ("Salon voyageurs", "Airport lounge", "صالة المسافرين", "Sala de pasajeros", "صالون المسافرين")),
)
_INFO = (
    "Je n’ai pas les détails de ce service. Voici le trajet vers le comptoir d’information.",
    "I’ll show you the information desk where you can ask about this service.",
    "سأرشدك إلى مكتب الاستعلامات للسؤال عن هذه الخدمة.",
    "Te indico el camino al mostrador de información para que preguntes por este servicio.",
    "نورّيك فين كاين مكتب الاستعلامات باش تسوّل على هاد الخدمة.",
)


def airport_phrases(norm: str) -> str:
    """Appliquer les variantes après détection des alertes et données sensibles."""
    for expression, replacement in _ALIASES:
        norm = expression.sub(replacement, norm)
    # Un lieu explicite après « en fauteuil » demande un trajet accessible.
    # Toute demande d'assistance conserve la priorité dans le routeur.
    if re.search(r"\b(?:toilettes?|wc|pharmacie|priere|cafe|gare|porte [a-z] ?\d{1,2})\b", norm):
        norm = re.sub(r"\b(?:je suis |je me deplace )?en fauteuil(?: roulant)?\b", "sans marches", norm)
    # Un distributeur de billets ne désigne pas un vol. Une consigne à
    # bagages ne signale pas une perte de valise.
    for expression, _ in _UNMAPPED:
        norm, matches = expression.subn("information", norm)
        if matches:
            # « Avant mon vol » en incise n'est pas une demande d'horaire.
            # On conserve les numéros, les villes et les demandes explicites.
            norm = re.sub(r"^(?:avant mon vol|avant d embarquer) | (?:avant mon vol|avant d embarquer)$", "", norm)
    return norm


def describe_information(result: dict, norm: str) -> None:
    """Associer au repli une reformulation courte dans la langue du voyageur."""
    index = LANGUAGES.index(result["lang"])
    matches = [(match.start(), labels[index]) for expression, labels in _UNMAPPED
               if (match := expression.search(norm))]
    if matches:
        _, label = min(matches)
        result["service_label"] = label
        result["message"] = f"{label}. {_INFO[index]}"
