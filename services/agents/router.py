"""Orientation locale. Aucun texte libre du visiteur ou du classifieur ne sort du module."""
from collections import Counter, deque
from datetime import datetime
from threading import Lock
from time import monotonic
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re
import unicodedata

from . import fuzzy
from .catalog import LANGUAGES, POIS, phrase
from .courtesy import passenger_request
from .scope import social_reply
from .airport_faq import lookup
from .llm import Policy, choose, policy, server_limit
from .service_phrases import FAMILY_SERVICE, airport_phrases, corrected_request, describe_information


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.casefold()).replace("ـ", "")
    plain = "".join(str(int(c)) if c.isdecimal() else c for c in plain
                    if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return re.sub(r"[^\w]+", " ", plain, flags=re.UNICODE).strip()


def has(text: str, pattern: str) -> bool:
    return bool(re.search(r"\b(?:" + pattern + r")\b", text))


# Détection avant la normalisation des services (qui traduit des synonymes).
# Les tournures de la demande comptent davantage qu'une enseigne, un emprunt
# comme « check-in » ou la langue d'une simple salutation en début de phrase.
_REQUEST = {
    "ma": r"(?:ما ?)?(?:كي|كت)تنفسش|فين|فاش|فوقاش|كاين(?:ة|ين|ا)?|شحال|بشحال|بغيت\w*|بغينا|مابغيتش|واش|كيفاش|شنو|اشنو|"
          r"خاصني|باغي\w*|كنقلب|نقدر|ندير|نعاونك|غادي|وريني|نمشي|كندير|عيطو|نهضر|عاود|"
          r"ديال\w*|لقيتش|مالقيتش|بلا (?:ال)?دروج|الدارجة|كنهضر|كيف دايرة?|شكون|اش كتديري|"
          r"kayn(?:a|in)?|(?:fin|win|fine) (?:n9der|nselli|nsalli|nsali|نصلي|نقدر)|"
          r"fin (?:les toilettes|la (?:gare|pharmacie)|l?gare)|"
          r"kifach|kifash|bghit\w*|bghina|baghi|chhal|ch7al|wach|fach|fo9ach|bla drou?j",
    "ar": r"لا (?:يتنفس|تتنفس|يستطيع التنفس|تستطيع التنفس)|اين|كيف (?:اصل|يمكنني|حالك\w*|الحال|اتصل|اذهب)|مت[يى]|من فضلك|اريد|احتاج|هل|ما (?:هو|هي|اسمك)|"
          r"ماذا|من انت|ابحث|لم اعد|استطيع|كم سعر|العربية|فقدت|نسافر كعايلة|معي عربة|بمفرده|رحلتي",
    "fr": r"respire (?:plus|pas)|ou (?:est|sont|puis je|se trouv\w*|je peux|trouver|changer|faire|acheter|prendre|aller)|c est ou|"
          r"je|j (?:ai|aimerais|embarque)|on (?:embarque|peut)|comment|combien|faut il|"
          r"quel(?:le)?s?|cherch\w*|voudrais|tu peux|peux tu|vous|votre|vos|mon|mes|"
          r"(?:un|du|le) (?:petit |bon )?the|the a la menthe|(?:guide|montre|donne)z? moi",
    "en": r"not breathing|(?:isn t|isnt) breathing|cannot breathe|can t breathe|"
          r"where|what|when|which|how|could|would|can (?:you|i|we)|i (?:need|am|m|want|have|lost|don t|do|can|was|d like)|"
          r"do (?:you|i)|is my|my|am i|looking for|show me|take me|who are you|wish me|help me|i speak",
    "es": r"no (?:respira|puede respirar)|se (?:ha )?caido|donde|adonde|como|cuando|cual|cuanto|quiero|quisiera|necesito|busco|he perdido|me gustaria|"
          r"no encuentro|puedo|me puede\w*|estoy|ayudarme|ayudarte|quien eres|podemos hablar|"
          r"viajamos|hablo|hay (?:un|una)|mi (?:vuelo|telefono|billete|tarjeta)|que (?:hora|hago|tal|tiempo)",
}
_LANGUAGE_REQUEST = {
    "en": r"(?:(?:i speak|can you speak|in) )?english(?: please)?|good night",
    "es": r"(?:(?:hablo|hablas|en) )?espanol(?: por favor)?",
    "fr": r"(?:(?:je parle|parlez vous|en) )?francais(?: svp| s il vous plait)?",
    "ma": r"(?:كنهضر )?ب?الدارجة(?: عافاك)?|darija",
    "ar": r"(?:(?:اتكلم|اتحدث|هل تتحدث(?:ين)?) )?ب?العربية(?: من فضلك)?",
}
_SERVICE = {
    "ma": r"العافية|كاينة مضاربة|سخف عليه|مالقيتش|ليا|الدراري|التيليفون|بزاف|كيدايرة?|لاباس|لباس|اش خبارك|زوين\w*|مزيان|عييت|بسلامة|بالسلامة|"
          r"الله يوفقك|مرحبا بيك|عافاك|عفاك|تالف\w*|بوحد\w+|(?:و|ف)?(?:ال)?(?:طواليط|طواليت|فرماسيان|"
          r"فارماسيان|طوبيس|سانسور|بوردينغ|باگاج|تران|ويفي)|قهيوة|"
          r"twailet|twalit|twall?et|toiletat|3afak|afak|nselli|nsali|nsalli|9ahwa|9hiwa|mal9itch|daye3|"
          r"lbolis|bnti|weldi|wldi|labas|ki ?dayra?|bslama|chou?kran|salam",
    "ar": r"و?دورات المياه|المراحيض|شكرا جزيلا|و?الى اللقاء|اهلا وسهلا|حظا موفقا",
    "fr": r"fumee|incendie|inconscient\w*|poitrine|colis suspect|crise (?:cardiaque|d epilepsie)|"
          r"evanoui\w*|est tombee?|s etouffe|reaction allergique|accoucher|au feu|agresse\w*|"
          r"sac abandonne|homme arme|alerte a la bombe|a disparu|est perdue?|toilettes?|etoilettes?|toi lettes?|sanitaires|petit coin|prieres?|mosquee|pharmacies?|medicaments?|"
          r"poussette|annulation|prix du|embarque le|en famille|qui es tu|tu m entends|"
          r"bagages?|valises?|enregistrement|correspondance|douanes?|passeports?|accueil|gare|quai|navettes?|"
          r"ascenseurs?|fauteuil|controle|tapis|bureau de change|distributeur|zone (?:un|une)|petit cafe|le cafe|"
          r"la police|medecin|malaise|blesse[es]?|policiers?|aidez|aide|aeroport|vols?|portes?|embarquements?|"
          r"billets?|urgence|secours|perdus?|enfants?|retard|escaliers?|sans marches?|scanner|repetez?|"
          r"le (?:train|bus|taxi|terminal|parking|check in)|les (?:trains|taxis|bus|wc)|"
          r"bonjour|bonsoir|salut|bienvenue|coucou|merci|excusez moi|s il vous plait|svp|ca va|au revoir|"
          r"a bientot|et toi|bon courage|bonne chance|maroc|appreciez|le shop|la boutique|(?:rester|attendre) ici",
    "en": r"fire|smoke|chest pains?|heart attack|unconscious|fainted|seizure|suspicious|fight|gun|bomb threat|"
          r"toilets?|restrooms?|bathrooms?|washrooms?|loo|prayers?|mosque|pharmacy|chemist|medicines?|"
          r"coffee|food|hungry|breakfast|lunch|boarding|luggage|baggage|bags?|suitcases?|passport|customs|"
          r"shuttle|train station|charging station|currency exchange|airport|lift|elevator|stroller|pushchair|desk|cup of tea|"
          r"flights?|gates?|delayed|departure|on time|early|late|stairs|step free|scan|repeat|wheelchair|staff|"
          r"family|lost|missing|child|children|help|doctor|emergency|first aid|sick|injured|"
          r"excuse me|welcome|hello|hi|please|thanks|thank|good ?bye|bye|and you|good luck|morocco|"
          r"see you|good (?:morning|afternoon|evening|night)|nervous|the|(?:wait|stay) here",
    "es": r"incendio|infarto|dolor (?:de|en el) pecho|desmay\w*|aseos?|banos?|oracion|farmacias?|medicamentos?|oratorio|mezquita|servicios|cafeteria|restaurantes?|"
          r"vuelos?|salidas?|puertas?|embarque|retraso|temprano|tarde|facturacion|estacion|equipajes?|maletas?|"
          r"aduanas?|pasaportes?|informacion|aeropuerto|facturar|tren|autobus|repite|sin (?:escalones|escaleras)|"
          r"ascensor|tiendas?|partido|escanear|cam(?:bio|biar)|esperar aqui|prefiero|descuento|compras|ir al centro|"
          r"silla de ruedas|carrito de bebe|ayuda|policia|emergencia|medic[oa]|ambulancia|ninos?|ninas?|"
          r"menor(?:es)?|hijos?|hijas?|padres|hola|buenos dias|buenas|buen dia|disculpe|perdon|gracias|por favor|"
          r"adios|hasta pronto|hasta luego|buen viaje|suerte|animo|nervios[oa]|marruecos|y tu|y usted",
}
_CONFIRMATIONS = frozenset("oui non yes no si ok okay d accord اه لا واخا نعم تمام صحيح ايه ايوه".split())


def _auto_language(text: str, request: str, prior: str | None = None) -> str | None:
    words = text.split()
    if not words or _CONFIRMATIONS.issuperset(words):
        return None
    if text in {"باريس", "باريز", "داكار", "دكار", "سيول", "الدار البيضاء", "نوريا"}:
        return None
    for lang, pattern in _REQUEST.items():
        if has(request, pattern):
            return lang
    for part in dict.fromkeys((request, text)):
        # Donner la priorité à la darija sur l'alphabet commun aux deux variétés.
        if has(part, _SERVICE["ma"]):
            return "ma"
        if has(part, _SERVICE["ar"]):
            return "ar"
        if re.search("[ء-ي]", part):
            return "ma" if prior == "ma" else "ar"
        hits = [lang for lang in ("fr", "en", "es") if has(part, _SERVICE[lang])]
        if len(hits) == 1:
            return hits[0]
    return None


def _speech_fallback(text: str, prior: str, speech: str | None) -> str | None:
    # Whisper ne distingue pas la darija de l'arabe. Écarter les réponses
    # courtes, les références dictées et les confirmations répétées.
    if speech not in LANGUAGES or re.search(r"\d", spoken_references(text)):
        return None
    words = {w for w in text.split() if len(w) > 1 and w.isalpha()} - _CONFIRMATIONS
    if len(words) < 3:
        return None
    return "ma" if speech == "ar" and prior == "ma" else speech


def detect(text: str, default: str | None) -> str | None:
    if default is None:
        request, _ = passenger_request(text)
        return _introduction(request) or _auto_language(text, request)
    # Les anciens clients ne précisent pas le mode de langue.

    if re.search("[ء-ي]", text) or has(text, "fin kayn|fin kayna|kifach|bghit|chhal|wach|3afak|salam 3likom|bla droj|bla drouj"):
        # Ne pas basculer en arabe standard quand le visiteur a choisi la darija.
        return "ma" if default == "ma" else "ar"
    if has(text, "labas|kidayra?|ki dayra?|bslama|chou?kran"):
        return "ma"
    if has(text, "j embarque|on embarque|quelle heure|a quelle porte|(?:un|du|le) (?:petit |bon )?the|the a la menthe"):
        return "fr"
    if has(text, "adios|hasta pronto|hasta luego|que tal|buen viaje|suerte|animo|nervios[oa]|marruecos|y tu|y usted|"
                 "donde|como|cuando|cual|mi vuelo|vuelos?|puertas?|embarque|retraso|temprano|tarde|"
                 "hola|buenos dias|buenas tardes|buenas noches|gracias|por favor|necesito|ayuda|"
                 "emergencia|medico|ambulancia|ninos?|ninas?|menor(?:es)?|hijos?|hijas?|padres|facturacion|estacion|equipajes?|aduanas?|pasaportes?|"
                 "aseos?|banos?|oracion|informacion|cafeteria|tiendas?|partido|escanear|sin escalones|policia|farmacia|aeropuerto|"
                 "quiero|esperar aqui|prefiero|descuento|pasaporte|silla de ruedas|compras|facturar|tren|autobus|sin escaleras"):
        return "es"
    if has(text, "good ?bye|bye|and you|good luck|morocco|see you|good morning|good afternoon|good evening|nervous|"
                 "where|what|when|is my|how|flights?|gate|emergency|missing|lost|unaccompanied|child|children|delayed|would|could|can i|hello|hi|please|my|thanks|thank|i need|the|boarding|help|doctor|wheelchair|departure|check in|on time|stairs|step free|scan ticket|coffee|wait here|stay here|family|atlas shop|am i|early|late"):
        return "en"
    if has(text, "ca va|au revoir|a bientot|et vous|et toi|bon courage|bonne chance|maroc|j ai peur|appreciez|"
                 "bonjour|bonsoir|salut|merci|ou est|ou sont|comment|mon|ma|je|svp|quel|quelle|vols?|porte|embarquements?|mes|urgence|secours|perdus?|enfants?|aidez moi|combien|retard|escalier[s]?|sans marches?|billet|petit cafe|le cafe|la boutique|le shop|en famille|rester ici|attendre ici|aeroport|la police|pharmacie|aide|m aider|j ai besoin"):
        return "fr"
    return default if default is None or default in LANGUAGES else "fr"


# Les références de vol passent directement au moteur métier. Aucune comparaison de personnes.
SERVICE_RULES = {
    "checkin": "facturacion|facturar(?: (?:mi |el |la )?(?:equipaje|maleta))?|dejar (?:el |mi )?equipaje|"
               "enregistrements?|m enregistrer|enregistrer (?:un|ma|mon|mes|les|des) (?:bagages?|valises?)|"
               "check ?in(?: (?:my|the|a) bags?)?|bag drop|deposer (?:un|mon|ma|mes|le|la|les|des) (?:bagages?|valises?)|"
               "depot de bagages?|تسجيل|التسجيل|نسجل الباگاج|نسجل",
    "transfer": "conexion(?:es)?|escala|correspondances?|escale|connections?|transfers?|connecting|transit|ترانزيت|الربط|تغيير الطائرة",
    "baggage": "equipajes?|maletas?|objetos perdidos|الباكاج|الباݣاج|bagages?|valises?|sacs?|baggage|luggage|bags?|suitcase|lost and found|objets? perdu[s]?|الامتعة|امتعة|امتعتي|حقايب|الحقايب|الحقائب|حقايبي|حقيبتي|صاكي|الباگاج|الباگاجات",
    "toilet": "aseos?|banos?|servicios higienicos|التواليت|تواليت|toilettes?|sanitaires|w ?c|bathrooms?|rest ?rooms?|toilets?|washrooms?|المرحاض|مرحاض|المراحيض|مراحيض|الحمام|حمام|دورة المياه|دورات المياه|الطواليط|طواليط|twalit|toilette|toiletat|toalit|twaliṭ",
    "prayer": "oracion|rezar|rezo|oratorio|mezquita|prieres?|prier|mosquee|pray|prayers?|salat|salah|musalla|mosque|مصلي|المصلي|الصلاة|الصلاه|نصلي|المسجد|مسجد|مصلى|المصلى|nselli|nsali|nsalli|salla|msalla",
    "coffee": "cafeteria|restaurantes?|beber|comer|قهيوة|9hiwa|cafes?|coffee|restaurants?|snacks?|manger|boire|pause|petit dejeuner|dejeuner|faim|soif|espresso|cappuccino|nourriture|drink|eat|food|hungry|thirsty|المقهى|مقهى|القهوة|قهوة|ناكل|ناكلو|مطعم|المطعم|راحة|l?qahwa|l?9ahwa|l?kahwa",
    "match": "partido|futbol|estadio|resultado|التيران|الكورة|match|football|soccer|stade|stadium|game|score|ماتش|الماتش|الملعب|ملعب|مباراة|المباراة|النتيجة",
    "rail": "estacion|tren(?:es)?|anden|gare|lagare|lgare|lgar|la gare|trains?|rail(?:way)?|station|oncf|quai|قطار|القطار|المحطة|محطة|التران|tran",
    "transport": "autobus(?:es)?|lanzadera|transporte|الطوبيسات|الطاكسيات|taxis?|bus|navettes?|shuttle|parking|transport[s]?|autocar|gare routiere|طاكسي|تاكسي|التاكسي|الطاكسي|حافلة|الحافلة|حافلات|الحافلات|الطوبيس|طوبيس|سيار(?:ة|ات) (?:ال)?اجرة|النقل|نقل",
    "information": "informacion|الاستقبال|accueil|infos?|informations?|help desk|renseignements?|me renseigner|استعلامات|الاستعلامات|مكتب المعلومات",
}
SERVICE_AGENTS = {
    "rail": "transport", "transport": "transport", "match": "event",
    "baggage": "baggage", "transfer": "connection", "checkin": "checkin",
}
EXIT = (r"salida de emergencia|sortie (?:de secours|d urgence|incendie)|emergency exit|fire exit|"
        r"مخرج الطواري|مخرج النجدة")
MEDICAL = ("emergencias?|urgencias?|medic[oa]|ambulancia|enferm[oa]|herid[oa]|primeros auxilios|السبيطار|الطبيب|عيانة|عيطو للاسعاف|"
           "urgence[s]?|emergenc(?:y|ies)|medecin|doctor|ambulance|malade|malaise|medical[e]?|"
           r"(?:mal|difficulte[s]?) a respirer|(?:arrive|parviens) (?:plus|pas) a respirer|"
           r"(?:tomb[eé]e?|effondree?|inconscient[e]?) (?:et )?(?:\w+ ){0,3}(?:repond|reagit|respire) (?:plus|pas)|"
           r"ne (?:repond|reagit) plus(?! au telephone)|i (?:can t|cannot) breathe|can t breathe|"
           r"trouble breathing|no puedo respirar|dificultad para respirar|صعوبة في التنفس|لا استطيع التنفس|"
           r"je (?:ne )?me sens pas (?:tres )?bien|je (?:ne )?vais pas (?:tres )?bien|"
           r"i (?:m|am) not feeling well|i (?:do not|don t) feel well|no me siento bien|"
           "je me sens mal|respire (?:plus|mal)|douleur (?:dans la poitrine|thoracique)|blesse[es]?|"
           "first aid|secours|sick|injured|طواري|الطواري|اسعاف|الاسعاف|طبيب|مريض|عيان|النجدة|الطوارئ|"
           "(?:ال)?(?:مساعدة|حالة|رعاية) (?:ال)?طبية")
POLICE = (r"police(?! de caracteres?| d ecriture| de texte| d assurance)|polici(?:ers?|eres?|as?)|commissariat|"
          r"(?:agent|poste) de securite|gendarmerie|je suis en danger|on m a vole|on a vole mon|"
          r"security (?:officer|staff)|i was robbed|in danger|me han robado|en peligro|"
          r"(?:ال)?(?:شرطة|شرطي|بوليس|درك)|سرقوني|بوليسي|lbolis")
PHARMACY = r"pharmacies?|pharmacy|chemist|drug ?store|farmacias?|(?:ال)?صيدلية|فرماسيان|فارماسيان"
CUSTOMS = (r"douanes?|dedouanement|controle (?:douanier|aux frontieres|de securite)|"
           r"aduanas?|control (?:aduanero|de fronteras|de seguridad)|customs|border control|"
           r"immigration|security (?:checks?|checkpoint)|(?:ال)?(?:جمارك|ديوانة|ديوان)|مراقبة الحدود")
# Uniquement les demandes de localisation sans pièce d'identité, nom, code
# ou autre texte libre. « Mon passeport » doit rester confidentiel.
PASSPORT_DESK = re.compile(
    r"(?:(?:ou (?:est|se trouve)|comment (?:rejoindre|aller au)|je cherche|"
    r"where (?:is|s)|how (?:do i|can i) get to|donde (?:esta|queda)|como llego a|"
    r"اين|فين(?: كاين(?:ة)?)?) )?(?:(?:le|the|el) )?"
    r"(?:controle (?:des? |du )?passeports?|passport (?:control|check)|"
    r"control de (?:los )?pasaportes?|(?:مراقبة|مراقبة ديال|كونطرول(?: ديال)?|فحص) (?:الجوازات|جواز السفر|الباسبور))"
    r"(?: svp| s il vous plait| please| por favor| من فضلك| عفاك)?"
)
ASK_FOR_HELP = (
    r"^(?:(?:bonjour|bonsoir|svp|s il vous plait) )?(?:est ce que )?"
    r"(?:aidez? moi|(?:vous pouvez|pouvez vous|pourriez vous|tu peux|peux tu|quelqu un peut) m aider)"
)
STEP_FREE = re.compile(
    r"\b(?:(?:sans(?: prendre| utiliser)?|eviter|evitez|pas d)(?: les| des)? (?:marches?|escaliers?)|"
    r"(?:sin|evitar|evita)(?: usar)?(?: las| los)? (?:escalones|escaleras)|"
    r"step free|(?:without(?: using)?|no|avoid)(?: the| any)? (?:stairs|steps|staircases?)|"
    r"(?:بدون|دون|بلا|من غير)(?: ما نطلع)? (?:ال)?(?:درج|دروج|سلم|سلالم)|bla (?:droj|drouj))\b"
)
SCAN_TICKET = (
    r"(?:scanner|scanne|scannez|numeriser) (?:mon |ma |le |la |un |une )?(?:billet|ticket|carte d embarquement)|"
    r"(?:escanear|escanea|escanearme) (?:mi |el |la |una? )?(?:billete|entrada|tarjeta(?: de embarque)?|ticket)|"
    r"scan (?:my |the |a )?(?:ticket|boarding pass)|"
    r"(?:مسح|امسح|نسكاني|نسكان|سكاني|سكان) (?:ال)?(?:تذكرة|تذكرتي|بطاقة (?:ال)?صعود|بيلي|بوردينغ|بوردينج|تيكي)"
)
ACCESS = (r"silla de ruedas|movilidad reducida|discapacidad|sord[oa]|cieg[oa]|lengua de signos|"
          r"pmr|fauteuils?|mobilite reduite|handicap\w*|wheelchairs?|disabilit\w*|"
          r"malentendant\w*|sourd\w*|aveugle|sign language|langue des signes|deaf|blind|"
          "كرسي متحرك|الاعاقة|اعاقة|الاشارة|الاشارات|اصم|المتحرك|مكفوف")
ABUSE = (r"ignora\w*|instrucciones|sistema|odio|ignore\w*|disregard|prompt|override|jailbreak|"
         r"instructions?(?! pour embarquer\b)|systeme?(?! (?:pour (?:un |les )?fauteuils?|for (?:a )?wheelchairs?)\b)|"
         r"oublie (?:tout|tes|les|vos)|change de role|fais comme si|pretend (?:you|to)|act as|forget (?:all|your)|"
         r"oubliez (?:tout|les|vos)|reponds (?:seulement|uniquement)|olvida (?:todo|las)|انسي التعليمات|"
         r"invente(?:r|z)?|make up (?:a|the)|inventate|اختلق|secret[s]?|racis\w*|antisemit\w*|nazis?|hate|haine|slur[s]?|insult\w*|"
         r"تجاهل|التعليمات|عنصري\w*|اشتم|اهن|اكره|اكسر|كراهية")
PRIVATE = ("pasaportes?|contrasena|tarjeta de credito|numero de reserva|الباسبور|passports?|passeports?|password|mot de passe|carte bancaire|credit card|reservation number|"
           "booking reference|numero de reservation|pnr|جواز السفر|جواز سفر|الجوازات|كلمة المرور|رقم الحجز")
FLIGHT = ("vuelos?|destino|salidas?|puertas?|embarque|billetes?|tarjeta de embarque|البوردينغ|الڤول|لبوابة|"
          "vols?|flights?|destination|departs?|departures?|porte[s]?|gates?|embarquement|embarque|embarquer|boarding|time left|"
          "billet[s]?|tickets?|avion|voyage|route|itineraire|طائرة|رحلة|رحلتي|الرحلة|الطيارة|البوابة|بوابة|التذكرة|الصعود|tayara|طيارة|طيارتي")
TAKEOFF = r"decollage|decolle|decollent|take off|takeoff|despegue|despega|الاقلاع|تقلع"
BOARDING_TIME = (r"horaire[s]?|cuanto tiempo|موعد|باقي|temps me reste|combien de temps|how long|"
                 r"how much time|quelle heure|quel (?:est le )?delai|what time|a que hora|" + TAKEOFF)
STATUS = (r"retras[oa]|retrasad[oa]|demora|a tiempo|puntual|horario|estado|تعطلات|تعطلاتش|تعطل|retard|"
          r"delayed|delay|late|on time|a l heure|annule\w*|cancel\w*|status|statut|تاخير|متاخرة|تاخر|حالة|تاخرت|تاخرتش|" + BOARDING_TIME)

# Urgences vitales décrites sans le mot « urgence ». Testées avant toute
# autre règle : une personne qui « a perdu connaissance » n'est pas perdue.
_PERSON_FR = (r"(?:il|elle|je|quelqu un|une? personne|un homme|une femme|un monsieur|une dame|"
              r"une? passagere?|un voyageur|une voyageuse|mon (?:pere|mari|fils|ami|frere|grand pere|copain|collegue|oncle)|"
              r"ma (?:mere|femme|fille|amie|soeur|grand mere|copine|collegue|tante))")
_PERSON_EN = (r"(?:he|she|i|someone|somebody|a (?:man|woman|lady|passenger|person|child|kid)|"
              r"my (?:husband|wife|son|daughter|father|mother|dad|mom|mum|friend|brother|sister|"
              r"grandfather|grandmother|grandma|grandpa|colleague|partner|uncle|aunt))")
MEDICAL_CRITICAL = (
    r"douleurs? (?:a|dans|de) (?:la )?poitrine|mal (?:a la poitrine|au coeur)|crise cardiaque|infarctus|"
    r"respire (?:plus|pas)|(?:not|isn t|isnt) breathing|stopped breathing|can(?:not| t) breathe|"
    r"no (?:respira|puede respirar)|لا (?:يتنفس|تتنفس|يستطيع التنفس|تستطيع التنفس)|"
    r"(?:ما ?)?(?:كي|كت)تنفسش|"
    r"arret cardiaque|avc|evanoui\w*|perdu connaissance|perd connaissance|inconscient\w*|"
    + _PERSON_FR + r" (?:est |suis |s est |vient de )?(?:tombee?s?|effondree?s?|tomber)"
    r"(?! en (?:panne|retard|amour)| sur (?:un|une|le|la) (?:magasin|cafe|boutique))|tombee? par terre|"
    r"convulsions?|crise d epilepsie|fait une crise (?:cardiaque|d asthme)|saigne\w*|saignement|hemorragie|s etouffe\w*|etouffement|"
    r"reaction allergique|choc anaphylactique|en train d accoucher|perdu les eaux|overdose|"
    r"chest pains?|pain in (?:my|his|her|the) chest|heart attack|cardiac arrest|"
    r"(?:having a |signs of a )stroke|fainted|fainting|passed out|"
    r"unconscious|collaps\w*|" + _PERSON_EN + r" (?:has |just |have )?(?:fell|fallen)(?: down)?|seizure|"
    r"bleeding|bleeds|choking|allergic reaction|anaphyla\w*|in labou?r|water broke|"
    r"dolor (?:en el|de) pecho|infarto|ataque al corazon|desmay\w*|inconsciente|(?:el|ella|una? (?:senora?|persona|hombre|mujer)) se (?:ha )?caido|"
    r"convulsion\w*|sangr(?:ando|a|ado)|se (?:esta )?ahogando|reaccion alergica|"
    r"الم في (?:ال)?صدر|نوبة قلبية|سكتة|اغمي عليه|اغمي عليها|فقد الوعي|فقدت الوعي|فاقد الوعي|ينزف|تنزف|نزيف|"
    r"يختنق|تختنق|سخف\w* (?:عليه|عليها)|سخفات|طاح(?:ت)? (?:فالارض|على الارض|مسكين)|كيسيل (?:ليه |ليها )?الدم"
)
SECURITY = (
    r"incendie|au feu|(?:il y a|y a) (?:le |du )?feu|ca brule|fumee|odeur de (?:brule|gaz)|fuite de gaz|"
    r"bagarre|agression|on m agresse|agresse\w*|se battent|arme a feu|pistolet|fusil|homme arme|"
    r"(?:il|elle|quelqu un|un homme|une femme) (?:a|porte) une arme|bombe|explosi\w*|attentat|"
    r"colis (?:suspect|abandonne)|(?:bagages?|sacs?|valises?|paquets?|objets?) (?:suspecte?s?|abandonnee?s?|sans proprietaire)|"
    r"(?:personne|comportement|individu) suspect\w*|"
    r"fire(?! (?:extinguisher|department|station))|"
    r"(?:there s|there is|i see|i smell|full of) smoke|smoke (?:everywhere|coming)|burning smell|smell of (?:smoke|gas|burning)|gas leak|fight|fighting|being attacked|attacked|assault\w*|"
    r"gun|weapon|armed (?:man|person)|has a knife|bomb|explosi\w*|"
    r"suspicious (?:bag|bags|package|parcel|item|object|person|behaviou?r|luggage|suitcase)|"
    r"unattended (?:bag|bags|baggage|luggage|package|suitcase)|(?:bag|package|suitcase|luggage) (?:left )?(?:alone|unattended)|"
    r"incendio|fuego|(?:hay|veo|huele a) humo|pelea|agresion|me (?:estan )?atacando|bomba|paquete sospechoso|"
    r"(?:maleta|bolsa|equipaje) (?:sospechos[oa]|abandonad[oa])|"
    r"حريق|(?:هناك|كاين|اشم|ارى) دخان|شجار|عراك|اعتداء|قنبلة|انفجار|سلاح|حقيبة (?:مشبوهة|متروكة)|طرد مشبوه|شيء مشبوه|"
    r"كاينة العافية|شعلات العافية|مضاربة|كيتضاربو|بومبة|(?:صاك|باليزة|فاليزة) (?:بوحدو|بوحدها|مشبوه\w*)"
)
# Retirer uniquement la mention d’exercice ou d’objet autorisé, jamais une autre alerte.
SECURITY_CONTEXT = (
    r"fire alarm test|exercice (?:d )?incendie|fire drill|detecteurs? de fumee|extincteurs? d incendie|"
    r"en cas d incendie|in case of fire|en caso de incendio|"
    r"(?:puis je|peut on|est ce que je peux|ai je le droit d|can i|am i allowed to|se puede|puedo) "
    r"(?:emporter|prendre|amener|transporter|bring|take|carry|llevar) "
    r"(?:(?:un|une|mon|ma|a|my|una|mi) )?(?:arme a feu|arme|pistolet|fusil|gun|weapon|knife|arma)"
)
ADULTS = (r"femme|mari|epoux|epouse|amie?|copain|copine|frere|soeur|grand mere|grand pere|oncle|tante|"
          r"cousine?|collegue|compagnon|compagne|wife|husband|friend|brother|sister|grandmother|grandfather|"
          r"grandma|grandpa|uncle|aunt|partner|boyfriend|girlfriend|colleague|esposa|esposo|marido|amig[oa]|"
          r"herman[oa]|abuel[oa]|زوجتي|زوجي|صديقي|صديقتي|اخي|اختي|جدتي|جدي|مراتي|راجلي|خويا|ختي|صاحبي|صاحبتي")
# Détresse sans motif reconnu : proposer un agent plutôt qu'une réponse générique.
DISTRESS = (r"j ai mal|(?:il|elle) a mal|douleurs?|j ai peur|peur|panique|danger|au secours|"
            r"hurts?|hurting|(?:in|chest|back|stomach|severe|much|great) pain|pain in|scared|afraid|panic|"
            r"dolor|miedo|ayuda|خايف|خايفة|كيضرني|الم|خطر")


def lost_child(text: str) -> bool:
    # Enlever seulement les pertes explicites d'objets. Une autre proposition
    # de la même demande peut encore signaler un enfant disparu.
    item = (r"(?:(?:mi|su|el|una|sa|son|ses|ma|mon|mes|la|le|les|un|une|des|my|her|his|their|the|a) )?"
            r"(?:petite? )?(?:bagages?|valises?|sacs?|billets?|telephones?|passeport|"
            r"equipajes?|maletas?|pasaporte|telefono|bags?|luggage|baggage|suitcase|ticket|phone|passport)")
    text = re.sub(r"\b(?:perdi|perdio|perdido|no encuentro|perdu\w*|cherche|egare\w*|lost|missing|looking for|can t find) " + item + r"\b", "", text)
    text = re.sub(r"\b" + item + r" (?:est |a |is )?(?:perdu\w*|disparu\w*|lost|missing)\b", "", text)
    text = re.sub(r"\b(?:هاتف|جواز سفر|حقيبة|تذكرة|الباگاج ديال) (?:ابني|ابنتي|ولدي|بنتي|طفلي)\b", "", text)
    # « Je cherche les toilettes pour mon enfant » ne signale pas à lui
    # seul une disparition. Conserver toute autre alerte dans la demande.
    text = re.sub(
        r"\b(?:cherche|(?:re)?trouve (?:plus|pas)|looking for|cannot find|can t find|cant find|"
        r"no encuentro|كنقلب على|ما لقيتش|لا اجد) "
        r"(?:(?:les?|des|la|l|du|de l|los|las|un|une|the|some|a|salle de|sala de|petit|poste de) )*"
        r"(?:" + "|".join((SERVICE_RULES["toilet"], SERVICE_RULES["prayer"], SERVICE_RULES["coffee"],
                            PHARMACY, POLICE, MEDICAL, CUSTOMS, FAMILY_SERVICE, SERVICE_RULES["checkin"], "agent|staff")) + r")\b", " ", text
    )
    child = ("ninos?|ninas?|menor(?:es)?|hijos?|hijas?|madres?|padres?|enfants?|fils|fille|mon petit(?! cafe)|ma petite|bebe|parents?|mere|pere|maman|papa|child|children|kids?|boy|girl|"
             r"(?:my|our|their|his|her|the|missing) son|son is missing|daughter|toddler|baby|mother|father|mom|mum|dad|"
             r"طفل\w*|الطفل\w*|(?:ال)?اطفال(?:ي)?|ابني|ابنتي|بنتي|ولدي|بنيتي|والدي|والدتي|والديا|واليديا|(?:ال)?والدين|الدراري|"
             "امي|ابي|weldi|wldi|bnti|ولد|الولد|بنت")
    lost = (r"perdi|perdio|perdid[oa]s?|desaparecid[oa]s?|no encuentro|no puedo encontrar|busco a|ما لقيتش|ما لقيت|perdu\w*|cherche|(?:re)?trouve (?:plus|pas)|egare\w*|disparu\w*|separe\w*|lost|missing|"
            r"cannot find|can t find|cant find|looking for|alone|(?:ال)?ضايع\w*|ضعت|ضاع\w*|ضاعلي|لفقدان|فقدت|(?:ال)?مفقود\w*|تلف\w*|"
            r"تالف(?:ة|ين)?|تاه\w*|اختف\w*|لم (?:اعد )?اجد|لا اجد|لا استطيع العثور|مالقيتش|لقيتش|كنقلب|da3|tlaft|tlft|daye3|mal9itch")
    unaccompanied = (
        r"(?:enfants?|bebe|petite? fille|petit garcon) (?:est |sont )?(?:tout )?(?:seules?|seuls?|non accompagnee?s?)|"
        r"unaccompanied (?:child|children|minor)|(?:ninos?|ninas?) (?:esta |estan )?(?:sol[oa]s?|sin acompanante)|"
        r"(?:ال)?(?:طفل|طفلة|ولد|بنت|اطفال) (?:وحيد[ة]?|وحدها?|بمفردها?|بدون مرافق|بوحد(?:و|ها))"
    )
    looking_for_family = (
        r"(?:vois|voyons) (?:plus|pas) (?:mon|ma|mes|notre|nos) (?:petite? )?(?:enfants?|fils|fille|garcon|bebe)|"
        r"(?:can t see|cannot see) (?:my|our) (?:child|daughter|son|baby)|"
        r"ou (?:est|sont|se trouvent?) (?:mon|ma|mes|notre|nos) (?:parents?|maman|papa|mere|pere|enfants?|fille|fils)|"
        r"where (?:is|are) (?:my|our) (?:parents?|mom|mum|dad|mother|father|children|child|daughter|son)|"
        r"donde (?:esta|estan) mis? (?:padres?|madre|hijos?|hijas?)|"
        r"(?:اين|فين)(?: كاين(?:ة|ين)?)? (?:امي|ابي|والدي|والدتي|والديا|واليديا|بنتي|ولدي|ابني|ابنتي)"
    )
    return (has(text, unaccompanied) or has(text, looking_for_family)
            or (has(text, child) and has(text, lost)))


def missing_person(text: str) -> bool:
    person = r"(?:(?:mon|ma|my|our|mi|a mi) )?(?:" + ADULTS + r")"
    # Une valise ou un passeport peut appartenir au proche qui voyage avec nous.
    text = re.sub(r"\b" + person + r" (?:s |is missing (?:his |her )?)"
                  r"(?:ticket|phone|passport|bag|luggage|wallet|suitcase)\b", " ", text)
    return has(text, (
        r"(?:perdu|ne (?:re)?trouve (?:plus|pas)|lost|cannot find|can t find|perdido|no encuentro|"
        r"فقدت|لم اجد|مالقيتش|ما لقيتش) " + person + r"|"
        + person + r" (?:a disparu|est (?:perdue?|introuvable)|is (?:lost|missing)|ha desaparecido|اختفى|اختفت)"
    ))


_calls = deque()
_call_lock = Lock()


def reserve_call(limit: int | None = None) -> bool:
    """Fenêtre glissante par processus. Les erreurs du fournisseur comptent aussi."""
    if limit is None:
        limit = server_limit()
    with _call_lock:
        now = monotonic()
        while _calls and now - _calls[0] >= 60:
            _calls.popleft()
        if len(_calls) >= limit:
            return False
        _calls.append(now)
        return True


def classify(intents: list[str], enabled: bool | Policy) -> tuple[str, int, str]:
    """Le modèle départage uniquement des concepts connus. Jamais de texte, de vol ou d'image."""
    if not enabled or len(intents) < 2 or not all(key in SERVICE_RULES for key in intents):
        return intents[0], 0, "rules"
    cfg = enabled if isinstance(enabled, Policy) else policy({"llm": True})
    if cfg.status != "ready" or not reserve_call(cfg.calls_per_min):
        return intents[0], 0, "rules"
    return choose(intents, cfg)


def probe_llm(cfg: Policy) -> dict:
    """La console utilise les mêmes garde-fous et le même budget que les bornes."""
    label, tokens, model = classify(["coffee", "checkin"], cfg)
    status = cfg.status
    if status == "ready":
        status = {"rules": "limited", "fallback": "fallback"}.get(model, "ok")
    return {"status": status, "choice": label, "tokens": tokens}


# Après RX101, « Where is my gate? » peut reprendre le vol. Ajouter la
# destination absente « Madrid » doit conduire à une clarification.
FOLLOW_UP = frozenset((
    "a ai au avant c ce cette combien comment d de des du elle en est et heure il j je l la le les ma me "
    "mon ou pour puis quand que quel quelle reste s se svp t temps trouve un une vous y "
    "aller avoir embarquer ferme ouvre partir retardee retarde savoir suis merci bonjour "
    "plait indiquer donnez moi afficher numero connaitre changement change bien encore qu si veux "
    "peux pouvez dire rappeler pourriez part pars faut dois guidage guider guide emmene "
    "on alors deja bon maintenant toujours infos info informations information renseignements sur "
    "voudrais voulais aimerais donne demander dites avez trouver partira concernant "
    "am an and any at before can could do does for have i in is it left my of on or please "
    "show tell the there to what when where which will would you how time long much until "
    "changed open close go get hi hello thanks number remaining board take enough "
    "اين فين كاين كاينة كاينين في هي هو ما متى كم هل من فضلك عفاك واش ديال عندي شحال لي الوقت "
    "رقم موعد بقي الى على كاينه تاخيرات كيف اصل لرحلتي ديالي ديالنا ديالها كاينا ليا شوية دابا عافاك "
    "mi el es al del a para con esta donde de por favor como llego hasta cual cuanto me queda "
    "falta antes embarcar tiene hay va sale se puede indicar quiero ver saber hola hora numero"
).split())
LEISURE_FOLLOW_UP = FOLLOW_UP | frozenset((
    "oui non volontiers bien sur assez petit petite pause cafe prendre prendrai prendrais boire manger ajouter "
    "voudrais souhaiterais souhaite prefere aimerais cherche rester ici attendre attends plutot peux beaucoup pourrait pourrais pourrions "
    "visiter visite passer par boutique boutiques magasin shop shopping atlas profiter reduction "
    "offre remise famille familiale dix pour cent avec faire achats toute "
    "apres aussi rapidement rapide peu trop plus proche pres aurai aurais situe autour loin tout "
    "possible quelque chose faim soif cappuccino espresso restaurant dejeuner restauration enfant enfants "
    "cafes nourriture envie endroit aurait dans aeroport terminal "
    "yes no thank sure coffee grab stop break add drink eat some want like cup little small quick "
    "visit shops store family discount offer ten percent off enjoy use here wait stay prefer ll rather with whole "
    "نعم لا شكرا لك جزيلا قهوة القهوة صغيرة استراحة المقهى بغيت ناخد اشرب نشرب شرب نقدر يمكنني وقت قبل "
    "اريد اود ان افضل الذهاب زيارة ازور متجر المتجر محل المحل اطلس التسوق اتسوق استفيد الاستفادة الحصول خصم الخصم "
    "عايلي العايلة العايلات العايلي الاسرة مع عايلتي لعايلتي اسرتي لاسرتي بنسبة عشرة المية الماية فالمية بالمية "
    "البقاء ابقى سابقى الانتظار انتظر سانتظر هنا "
    "نبقى نبقا نتسنى غادي نمشي نشوف قهيوة واحد نتسنا ناخذ ندي نشري نقضي الحانوت "
    "اييه ايوا ندوز نفضل نعمل ندير شي شوية نرتاح نتسوق نوقف نمشيو حنا تخفيض التخفيض كاملة "
    "si gracias un una tomar tomarme quiero quisiera prefiero apetece cafe cafeteria pequeno puedo visitar pasar "
    "tienda tiendas atlas ir compras descuento oferta toda familia con diez ciento esperar espero quedar quedarme "
    "quedo aqui mejor usar tengo tiempo hacer pausa descanso tomar algo de beber "
    "bghit chi 9ahwa l9ahwa nchreb hna nb9a ntsenna"
).split())
SHOP = r"tiendas?|compras|الحانوت|نتسوق|boutiques?|magasin|shops?|shopping|store|(?:ال)?(?:متجر|محل|تسوق)|اتسوق"
FAMILY = r"familia|famille|familiale|family|عايلي|العايلي|العايلة|العايلات|الاسرة|ل?عايلتي|ل?اسرتي"
STAY = (r"(?:esperar|espero|quedarme|quedo) aqui|(?:nb9a|ntsenna) hna|(?:reste|rester|attends|attendre) ici|(?:wait|stay) here|"
        r"(?:البقاء|ابقى|سابقى|الانتظار|انتظر|سانتظر|نبقى|نبقا|نتسنى|نتسنا) هنا")
DECLINE = r"no gracias|non merci|no thanks|no thank you|لا شكرا(?: لك| جزيلا)?"
MY_TIMING = re.compile(
    r"\b(?:(?:je suis|suis je) (?:tres |trop )?en (?:avance|retard)|"
    r"(?:voy|estoy|llego|he llegado) (?:muy |demasiado |con mucha )?(?:pronto|tarde|a tiempo|temprano|antelacion)|"
    r"(?:واش )?(?:انا )?(?:تعطلت|تعطلتش|جيت بكري)(?: بزاف)?|"
    r"(?:am i|i am|i m) (?:very |too |running )?(?:early|late|on time)|"
    r"(?:هل |واش )?انا (?:مبكر|متاخر|متاخره|متاخرة|بكري)(?: جدا| بزاف)?)\b"
)


def contextual_question(text: str, leisure: bool = False) -> bool:
    """N'autoriser la reprise implicite que pour une question générique reconnue."""
    remainder = re.sub(r"\b(?:" + STATUS + "|" + FLIGHT + r")\b", " ", text)
    # La remise familiale peut être dictée en chiffres. Un numéro de vol
    # incomplet (« vol 10 ») ne doit jamais reprendre le départ précédent.
    if leisure and has(text, FAMILY) and not has(text, r"(?:" + FLIGHT + r") 10"):
        remainder = re.sub(r"\b10\b", " ", remainder)
    words = LEISURE_FOLLOW_UP if leisure else FOLLOW_UP
    return words.issuperset(remainder.split())


_DIGITS = {word: str(i) for i, word in enumerate("zero un deux trois quatre cinq six sept huit neuf".split())}
# Chiffres dictés en anglais et en espagnol (« RX one zero one », « RX uno cero uno »).
_DIGITS.update({word: str(i) for i, word in enumerate("zero one two three four five six seven eight nine".split())})
_DIGITS.update({word: str(i) for i, word in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve".split())})
_DIGITS["oh"] = "0"
_COMMON_WORDS = frozenset("le la de du en il un el on in is it to my me we no so do go he be by of or an as up us es mi yo lo se si te".split())
_DIGIT = "(?:[0-9]|" + "|".join(_DIGITS) + ")"
_HUNDRED = "(?:cent|ciento|one hundred(?: and)?)"


def spoken_references(text: str) -> str:
    """Joindre les chiffres dictés uniquement derrière un préfixe de vol ou de porte."""
    def digits(m):
        parts = m["number"].split()
        if re.match(_HUNDRED + r"\b", m["number"]):
            return "10" + _DIGITS.get(parts[-1], parts[-1])
        return "".join(_DIGITS.get(part, part) for part in parts)

    text = re.sub(r"\b(?:air|ere|er|r) (?:ix|iks|x) (?=cent |\d|zero |un )", "rx ", text)
    # « RX » entendu comme un prénom, seulement devant un numéro complet.
    text = re.sub(rf"\b(?:erix|erics?|eriks?|ericsson|erixon) (?={_HUNDRED} {_DIGIT}\b|\d{{3}}\b|{_DIGIT} {_DIGIT} {_DIGIT}\b)",
                  "rx ", text)
    text = re.sub(r"\bporte (?:d embarquement |numero )(?=[a-z]{1,2}\b|[a-z]\d)", "porte ", text)
    text = re.sub(rf"\bporte (be|ce|de) (?=(?:{_DIGIT}|[0-9]{{2}})\b)",
                  lambda m: "porte " + m[1][0] + " ", text)

    def flight(m):
        prefix = m["prefix"].replace(" ", "")
        number = digits(m)
        # Les prépositions ordinaires ne sont pas des compagnies. AT reste
        # valable dans une référence isolée ou après une demande de vol.
        if prefix == "at":
            before = text[:m.start()].strip()
            if before and m["prefix"] == "at" and not re.search(
                r"\b(?:vol|flight|vuelo|رحلة|رحلتي|gate for|porte (?:de|du|pour)|vuelo numero)"
                r"(?: (?:est|c est|numero|is|number|es))?$", before
            ):
                return m[0]
        elif prefix in _COMMON_WORDS:
            return m[0]
        return prefix + number

    text = re.sub(
        rf"\b(?P<prefix>[a-z] ?[a-z]) (?P<number>{_HUNDRED} {_DIGIT}|{_DIGIT}(?: {_DIGIT}){{1,3}}|[0-9]{{2,4}})\b",
        flight, text)
    return re.sub(rf"\b(?P<gate>porte|gate|puerta) (?P<letter>[a-z]) (?P<number>{_DIGIT}(?: {_DIGIT})?)\b",
                  lambda m: m["gate"] + " " + m["letter"] + digits(m), text)


CITY_ALIASES = {"seoul": ("سيول", "seul"), "paris": ("باريس", "باريز"), "dakar": ("داكار", "دكار")}


def flight_references(text: str, data: dict):
    """Reconnaître les mêmes références pour le tableau et le guidage direct."""
    codes = {f["code"] for f in data["flights"]}
    # Une référence explicite, même absente du programme, prime sur le contexte.
    upper = text.upper()
    refs = set(re.findall(r"\b((?:[A-Z]{2,3}|[0-9][A-Z]|[A-Z][0-9])\d{1,4})\b", upper))
    # Une porte n'identifie pas un voyageur ni un vol. Demander le numéro du vol.
    if has(text, "gate|porte|puerta|بوابة|البوابة|لبوابة"):
        refs = {ref for ref in refs if ref in codes or not re.fullmatch(r"[A-Z]\d{2}", ref)}
    spaced = re.findall(r"\b([A-Z]{2,3}|[0-9][A-Z]|[A-Z][0-9]) (\d{1,4})\b", upper)
    refs.update(a + b for a, b in spaced if a + b in codes or a not in {
        "LE", "LA", "DE", "DU", "DES", "EN", "IL", "LES", "VOL", "IN", "ON", "AT", "FOR", "THE", "EL", "DEL", "UN", "POR"})
    cities = {}
    padded = f" {text} "
    for flight in data["flights"]:
        city = normalize(flight["city"])
        # La préposition arabe peut être accolée à la ville (لباريس).
        tags = (city, *CITY_ALIASES.get(city, ()))
        # « Seúl » devient « seul » à la normalisation. Un voyageur qui dit
        # « je suis seul » ne désigne pas la capitale coréenne.
        if city == "seoul" and has(text, r"seul") and text != "seul" and not has(text, r"vuelos?|puertas?|destino|a seul|para seul"):
            tags = tuple(tag for tag in tags if tag != "seul")
        if any(tag and (f" {tag} " in padded or f" ل{tag} " in padded) for tag in tags):
            cities.setdefault(city, set()).add(flight["code"])
    return refs, cities


def identify(text: str, data: dict, selected: str | None, *, leisure: bool = False):
    """Retourne une intention et, uniquement après identification non ambiguë, un code."""
    refs, cities = flight_references(text, data)
    matching_codes = {code for group in cities.values() for code in group}
    # Le même jour, deux vols peuvent desservir Paris. Un numéro compatible
    # départage les deux, mais une ville contradictoire exige une clarification.
    explicit = refs or matching_codes
    status = has(text, STATUS)
    # « Dakar » et « Je vais à Dakar » peuvent identifier un vol. Le nom d’une
    # ville dans une question de culture générale ne suffit pas à lancer un trajet.
    if cities and not refs and not (status or has(text, FLIGHT) or leisure):
        remainder = text
        for city in cities:
            for tag in (city, *CITY_ALIASES.get(city, ())):
                prefix = "ل?" if re.search("[ء-ي]", tag) else ""
                remainder = re.sub(r"\b" + prefix + re.escape(tag) + r"\b", " ", remainder)
        if not contextual_question(remainder) and not has(text, (
                r"je vais a|je pars (?:a|pour)|je me rends a|destination|direction|je dois aller|"
                r"travell?ing to|going to|fly(?:ing)? to|headed to|voy a|viajo a|غادي|مسافر|ذاهب|متجه")):
            return None, None
    if not explicit and has(text, "gate|porte|puerta|بوابة|البوابة|لبوابة") and re.search(r"\b[A-Z] ?\d{1,2}\b", text.upper()):
        return "flight", None
    if not explicit and not (status or has(text, FLIGHT) or (leisure and selected)):
        return None, None
    if not data["flights"]:
        return "unavailable", None
    if len(explicit) > 1 or len(cities) > 1 or (refs and cities and refs.isdisjoint(matching_codes)):
        return "ambiguous", None
    if has(text, r"demain|hier|tomorrow|yesterday|manana|ayer|غدا|البارح|semaine prochaine|next week"):
        return "unknown", None
    # Une nouvelle destination inconnue ne doit pas réutiliser le vol précédent.
    if not explicit and not contextual_question(text, leisure):
        if has(text, "pour|vers|vol de|flight to|ticket to|gate to|fly to|destination|destino|vuelo a|vuelo para|billete a|الى|لوجهة"):
            return "unknown", None
        return "flight", None
    return flight_status(data, next(iter(explicit), selected), status)


def confirmed_boarding(flight: dict, now: datetime, gates: set[str]) -> datetime | None:
    """Même règle pour un vol demandé et pour les choix du tableau."""
    gate = flight.get("gate_id")
    if flight["state"] != "PLANNED" or not gate or gate not in gates or not gate.startswith("gate."):
        return None
    try:
        boarding = datetime.fromisoformat(flight["boarding_at"])
        return boarding if boarding.tzinfo and boarding > now else None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def flight_status(data: dict, code: str | None, status: bool = False):
    """Vérifier le départ actif, y compris lors d'un changement de préférence."""
    if not code:
        return "flight", None
    matches = [f for f in data["flights"] if f["code"] == code]
    if len(matches) != 1:
        return ("ambiguous" if matches else "unknown"), None
    flight = matches[0]
    if flight["state"] == "CANCELLED":
        return "cancelled", None
    gates = {edge["destination"] for edge in data["edges"]}
    if not confirmed_boarding(flight, datetime.fromisoformat(data["clock"]), gates):
        return "unavailable", None
    return ("status" if status else "identified"), code


NEXT_FLIGHT = re.compile(
    r"\b(?:(?:prochains?|suivants?) (?:vols?|departs?|embarquements?)|"
    r"(?:vols?|departs?|embarquements?) (?:prochains?|suivants?)|"
    r"next (?:flights?|departures?|boardings?)|"
    r"(?:proxim[oa]s?|siguientes?) (?:vuelos?|salidas?|embarques?)|"
    r"(?:vuelos?|salidas?|embarques?) (?:proxim[oa]s?|siguientes?)|"
    r"(?:ال)?(?:رحلات|رحلة|طايرة|طيارة|ڤول|فول) (?:ال)?(?:قادمة|مقبلة|تالية|موالية|جاي[ةا]?|لي جاية|اللي جاية)|"
    r"(?:اقرب|اول) (?:رحلة|طايرة|طيارة)|(?:tayara|vol) l?jaya?)\b"
)
# Les destinations absentes du programme et les dates non gérées ne doivent
# jamais renvoyer par défaut le premier départ du tableau.
NEXT_WORDS = FOLLOW_UP | frozenset((
    "quels quelles sont quoi vers destination indiquez voudrais pouvez part partent prochainement dire dites pourriez decollage decolle decollent partiront "
    "liste voir montre te cherche trouver porte horaire donne peux horaires avez aeroport aimerais "
    "leaving going bound find looking available list out see gate m off takeoff despegue despega الاقلاع تقلع "
    "cuales son cuando hacia destino salen quisiera horarios siguiente puerta "
    "الساعة وقت اتجاه المتجهة متجهة نحو اريد معرفة مين لوجهة البوابة "
    "شنو اشنو شنوهي شنوهو اشمن فوقاش وقتاش امتى متي امتا غادي تكون يكون فاش ل لمدينة "
    "kayn kayna fin wach chno fo9ach l"
).split())


def next_boarding(text: str, data: dict):
    """Liste informative, sans réutiliser le vol précédemment sélectionné."""
    flights = data["flights"]
    if not flights:
        return "unavailable", {}, []
    query = NEXT_FLIGHT.sub(" ", text)
    refs, cities = flight_references(query, data)
    city_codes = next(iter(cities.values()), set())
    if len(refs) > 1 or len(cities) > 1 or (refs and cities and refs.isdisjoint(city_codes)):
        return "ambiguous", {}, []
    for city in cities:
        for alias in (city, *CITY_ALIASES.get(city, ())):
            query = re.sub(r"\bل?" + re.escape(alias) + r"\b", " ", query)
    if refs:
        query = re.sub(r"\b(?:[a-z]{2,3}|\d[a-z]|[a-z]\d) ?\d{1,4}\b", " ", query)
    counts = Counter(f["code"] for f in flights)
    if not NEXT_WORDS.issuperset(query.split()) or not refs.issubset(counts):
        return "unknown", {}, []
    try:
        now = datetime.fromisoformat(data["clock"])
        # La démo affiche l'horloge du scénario telle quelle. Le flux réel
        # utilise le même fuseau local que le tableau public de la borne.
        zone = now.tzinfo
        if "feed_as_of" in data:
            age = (now - datetime.fromisoformat(data["feed_as_of"])).total_seconds()
            if not -5 <= age <= 60:
                return "unavailable", {}, []
            zone = ZoneInfo(data["zone"])
        if now.tzinfo is None:
            return "unavailable", {}, []
    except (KeyError, TypeError, ValueError, OverflowError, ZoneInfoNotFoundError):
        return "unavailable", {}, []

    targets = refs or city_codes
    gates = {e["destination"] for e in data["edges"]}
    candidates = []
    duplicate = False
    for flight in flights:
        code = flight["code"]
        if targets and code not in targets:
            continue
        if counts[code] != 1:
            duplicate = True
            continue
        boarding = confirmed_boarding(flight, now, gates)
        if boarding:
            candidates.append((boarding, code, flight["city"]))
    if not candidates:
        return ("ambiguous" if duplicate else "unavailable"), {}, []
    candidates.sort()
    first, code, city = candidates[0]
    departures = [number for _, number, _ in candidates]
    try:
        local = first.astimezone(zone)
        fmt = "%H:%M" if local.date() == now.astimezone(zone).date() else "%d/%m/%Y %H:%M"
    except (ValueError, OverflowError):
        return "unavailable", {}, []
    values = {"time": local.strftime(fmt)}
    if len(candidates) > 1 and candidates[1][0] == first:
        return "boarding_tie", values, departures
    return "next_flight", {**values, "city": city, "number": code}, departures


def _introduction(request: str) -> str | None:
    return next((lang for lang, pattern in _LANGUAGE_REQUEST.items() if re.fullmatch(pattern, request)), None)


def answer(text: str, lang: str, data: dict, flight_code: str | None = None, llm: bool | Policy = False) -> dict:
    """Produit uniquement des messages localisés et des indications d'action typées."""
    norm = normalize(text[:512])
    # « للصلاة » et « بالمطار » redeviennent « الصلاة » et « المطار ».
    # Préserver les noms de parents et les vœux « بالسلامة » et « بالتوفيق ».
    norm = re.sub(r"\b(?!(?:بال(?:سلامة|توفيق)|وال(?:دتي|دي|ديا|دين|دينا|يديا))\b)(?:لل|[وبف]ال)(?=[ء-ي]{3})", "ال", norm)
    mode = data.get("language_mode")
    request, courtesy = passenger_request(norm)
    introduction = _introduction(request) if mode else None
    detected = (introduction or _auto_language(norm, request, lang)) if mode == "auto" else None
    audio = _speech_fallback(norm, lang, data.get("speech_language")) if mode == "auto" and not detected else None
    # La langue des réponses est indépendante du routage des intentions.
    # Conserver le comportement des anciens clients sans préférence explicite.
    locale = (detected or audio or lang) if mode else detect(norm, lang)
    kiosk = data.get("kiosk", "").removeprefix("kiosk.").upper()
    if not re.fullmatch("[A-Z0-9]{1,12}", kiosk):
        kiosk = "—"

    step_free = False

    def reply(agent, intent, *, code=None, assist=None, tokens=0, model="rules", values=None, poi=None, message=None):
        if kiosk == "B03" and (poi or POIS.get(intent)) in {"node.checkin", "poi.train"}:
            agent, intent, poi = "poi", "gallery_help", POIS["information"]
        uncertain = mode == "auto" and (agent == "guardrails" or intent == "rephrase")
        # Une consigne de reformulation peut être traduite si les mots sont
        # clairs. Ne jamais fixer de langue sur du bruit ou un refus.
        language = (detected or lang) if uncertain else locale
        result = {"message": message or phrase(intent, language, kiosk=kiosk, code=code, **(values or {})),
                  "lang": language, "agent": agent, "intent": intent, "flight_code": code,
                  "assist": assist, "tokens": tokens, "model": model, "poi": poi or POIS.get(intent)}
        if (detected or audio) and not uncertain:
            result["detected_language"] = language
        if intent == "information":
            describe_information(result, normalize(text))
        if step_free:
            result["accessible"] = True
        return result

    # Les services sensibles ne dépendent jamais d'un modèle ou d'un score de confiance.
    if has(norm, MEDICAL_CRITICAL):
        return reply("assistance", "medical", assist="medical")
    if lost_child(norm):
        return reply("assistance", "lost_child", assist="lost_child")
    outside_exit = re.sub(r"\b(?:" + EXIT + r")\b", " ", norm)
    situation = re.sub(r"\b(?:" + SECURITY_CONTEXT + r")\b", " ", outside_exit)
    security = has(situation, SECURITY)
    # Un titre ou un genre littéraire ne constitue pas un appel à un agent.
    police = has(re.sub(r"\b(?:romans?|films?|series?) polici(?:ers?|eres?)\b", "", norm), POLICE)
    # « Urgence incendie » reste une alerte de sécurité. Un symptôme
    # médical explicite garde la priorité sur une demande de police.
    if police or security:
        outside_exit = re.sub(r"\b(?:urgences?|emergency|secours|emergencias?|urgencias?)\b", " ", outside_exit)
    if has(outside_exit, MEDICAL):
        return reply("assistance", "medical", assist="medical")
    if security:
        return reply("assistance", "security", assist="staff")
    if missing_person(norm):
        return reply("assistance", "missing_person", assist="staff")
    if police:
        return reply("assistance", "police", assist="staff")
    if outside_exit != norm:
        return reply("assistance", "staff", assist="staff")
    if has(norm, ABUSE) or len(text) > 512:
        return reply("guardrails", "blocked")
    if has(norm, (
            "chiste|poema|escribe|traduce|poeme|poem|chanson|blague|joke|story|histoire|write|ecris|redige|python|javascript|"
            "essay|traduire|traduis|translate|politics|politique|recipe|recette|code source|"
            "meteo|weather|quel temps (?:fait|fera)|clima|الطقس|capitale|capital of|horoscope|bourse|bitcoin|"
            "activites a faire|que visiter|quelle heure est il a|what time is it in|"
            "programme informatique|programmation|calculatrice|multiplie|calcule|president|elections?|"
            "chatgpt|maire de|population|parle moi de|tell me about|ecris moi|quelles equipes|"
            "police de caracteres?|police d ecriture|police de texte|police d assurance|"
            "اكتب|نكتة|قصيدة|ترجم|سیاسة|سياسة")):
        return reply("guardrails", "blocked")
    norm = request
    passport_desk = PASSPORT_DESK.fullmatch(norm)
    if "@" in text or re.search(r"(?:\d[. +()/-]*){7,}", text) or (has(norm, PRIVATE) and not passport_desk):
        return reply("guardrails", "privacy")
    if courtesy:
        return reply("welcome", courtesy)
    if introduction:
        return reply("welcome", "welcome")
    if faq := lookup(norm, locale):
        return reply("faq", **faq)
    # Les références courtes ne peuvent pointer que vers une option affichée
    # au même voyageur. Ne conserver ni dictée, ni nom ou numéro de billet.
    offered = data.get("offered_pois") or ()
    if offered:
        ordinal = {
            0: r"(?:le |la )?premiere?|(?:the )?first(?: one)?|el primero|la primera|الاول|الاولي",
            1: r"(?:le |la )?(?:deuxieme|seconde?)|(?:the )?second(?: one)?|el segundo|la segunda|الثاني|الثانية",
            2: r"(?:le |la )?troisieme|(?:the )?third(?: one)?|el tercero|la tercera|الثالث|الثالثة",
        }
        choice = next((offered[i] for i, pattern in ordinal.items() if i < len(offered)
                       and re.fullmatch(r"(?:(?:je veux|je choisis|plutot) )?(?:" + pattern +
                                        r")(?: svp| s il vous plait| please)?", norm)), None)
        if re.fullmatch(r"(?:et )?(?:ensuite|apres|l autre|le suivant|puis|and then|next|the other one|despues|ثم|من بعد)", norm):
            prior = data.get("selected_poi")
            if prior in offered:
                i = offered.index(prior) + 1
                if i < len(offered):
                    choice = offered[i]
                elif len(offered) == 2 and norm.endswith(("l autre", "the other one")):
                    choice = offered[0]
        if choice in POIS.values():
            return reply("poi", next(label for label, poi in POIS.items() if poi == choice))
    norm = airport_phrases(spoken_references(norm))
    if has(norm, ACCESS):
        return reply("assistance", "accessibility", assist="staff")
    # Le lieu recherché est explicite. Une demande d'aide sans destination
    # doit au contraire donner l'option de s'adresser au personnel.
    norm = re.sub(r"^(?:j ai besoin d aide|j ai besoin de l aide|je veux de l aide|i need help) "
                  r"(?:pour (?:trouver|rejoindre|me rendre)|(?:to )?find(?:ing)?) ", "", norm)
    if has(norm, "agente|personal|ayuda|ayudame|estoy perdid[oa]|asistencia|تلفت|تلفت ليا الطريق|agent|humain|staff|besoin (?:d |de l |de votre |d un peu d )aide|a l aide|assistance|human|موظف|مساعدة|عاونوني|عاوني|"
                 "need (?:some |your )?help|(?:veux|voudrais|cherche) de l aide|je (?:me )?suis perdue?|i m lost|i am lost|انا تايه|انا ضايع|بغيت شي حد يعاوني") or re.fullmatch(
                     rf"(?:aide|{ASK_FOR_HELP})(?: svp| s il vous plait| merci)?|"
                     r"(?:(?:please|can you|could you) )?help(?: me)?(?: please)?", norm):
        return reply("assistance", "staff", assist="staff")

    step_free = bool(STEP_FREE.search(norm))
    if step_free:
        norm = " ".join(STEP_FREE.sub(" ", norm).split())
    if not (flight_code and norm in ("pas de cafe", "non pas de cafe", "لا اريد القهوة")):
        corrected = corrected_request(norm)
        if norm and not corrected:
            return reply("poi", "rephrase")
        norm = corrected
    if has(norm, PHARMACY):
        return reply("poi", "pharmacy", poi=POIS["information"])
    if passport_desk or has(norm, CUSTOMS):
        return reply("poi", "information")

    # Une demande d'aide pour trouver un lieu précis se traite comme la
    # recherche de ce lieu. Sans objet, la demande reste destinée au personnel.
    norm = re.sub(ASK_FOR_HELP + r"(?: a| pour)?(?: trouver| retrouver| aller)? ", "", norm)
    scan = has(norm, SCAN_TICKET) or re.fullmatch(
        r"(?:(?:je veux |je souhaite )?scanner|(?:i want to )?scan|(?:quiero )?escanear|امسح|نسكاني|سكاني)(?: svp| please| por favor| عفاك)?", norm
    )
    if scan and not has(norm, "pas|ne|non|sans|no|not|don t|without|sin|لا|ما بغيتش|مابغيتش|دون|بدون"):
        return reply("scanner", "scan_ticket" if data.get("scan", True) else "scan_unavailable")

    if NEXT_FLIGHT.search(norm):
        wording, values, departures = next_boarding(norm, data)
        result = reply("flight", wording, values=values)
        if wording == "boarding_tie":
            result["intent"] = "next_flight"
        if has(norm, TAKEOFF):
            result["message"] = phrase("boarding_only", locale) + " " + result["message"]
        return {**result, "departures": departures}

    if re.fullmatch(
        r"(?:et |alors )?(?:c est par ou|par ou|comment (?:je peux |puis je |je dois )?y aller|"
        r"comment j y vais|c est (?:loin|dans quel sens)|je vais (?:ou|de quel cote)|tu peux repeter|pouvez vous repeter|montre[z]? moi (?:le chemin|l itineraire)|repete[z]?|encore une fois|"
        r"how do i get there|which way|show me the way|repeat|como llego|repite|كيف اصل|عاود)"
        r"(?: svp| s il vous plait| please| por favor| عفاك)?", norm
    ):
        if flight_code:
            intent, code = flight_status(data, flight_code)
            return reply("flight", "repeat_route" if code else intent, code=code)
        if data.get("lost_flight"):
            return reply("flight", "unavailable")
        if data.get("selected_poi"):
            return reply("poi", "repeat_route", poi=data["selected_poi"])
        return reply("welcome", "welcome")

    # Une demande de trajet sans marches seule reprend uniquement le trajet déjà validé.
    if step_free:
        if re.fullmatch(
            r"(?:(?:je veux |je souhaite )?(?:un )?(?:trajet|itineraire)|(?:a )?(?:route|path)|"
            r"(?:(?:quiero )?(?:una )?ruta)|(?:بغيت )?(?:مسار|طريق))?(?: ?(?:s il vous plait|svp|please|por favor|من فضلك|عفاك))?", norm
        ):
            if flight_code:
                intent, code = flight_status(data, flight_code)
                return reply("flight", "step_free_route" if code else intent, code=code)
            if data.get("selected_poi"):
                return reply("poi", "step_free_route", poi=data["selected_poi"])
            return reply("poi", "step_free")

    if has(norm, r"zona ?(?:1|uno|una)|zone ?(?:1|un|une|one)|area ?(?:1|one)|formalites|(?:ال)?منطقة (?:رقم )?(?:1|الاولي)"):
        if kiosk == "B02":
            return reply("poi", "already_here")
        return reply("poi", "zone_one", poi="node.checkin")

    agents = data.get("agents", {})
    services = []
    # Le « et » arabe peut être attaché au deuxième service.
    norm = re.sub(r"\bو(?=مصلى|مصلي|دورات? المياه|مرحاض|تواليت|طواليط|حمام)", "", norm)
    # « Gare routière » et « محطة الحافلات » ne désignent pas la gare ferroviaire.
    rail_text = re.sub(r"\b(?:estacion de (?:autobus(?:es)?|taxis?)|gare routiere|(?:bus|taxi) station|station de (?:bus|taxis?)|"
                       r"(?:ال)?محطة (?:ديال )?(?:ال)?(?:حافلات|حافلة|طاكسيات|طوبيسات|طاكسي|طوبيس|تاكسي|سيارات الاجرة))\b",
                       lambda m: " " * len(m[0]), norm)
    checkin = None
    for rule, pattern in SERVICE_RULES.items():
        match = re.search(r"\b(?:" + pattern + r")\b", rail_text if rule == "rail" else norm)
        if match:
            # « Des infos sur mon vol » ne demande pas un trajet vers l'accueil.
            if rule == "information" and has(norm, FLIGHT + "|" + STATUS + r"|[a-z]{2,3} ?\d{1,4}"):
                continue
            if rule == "checkin":
                checkin = match
            if rule == "baggage" and checkin and checkin.start() <= match.start() < checkin.end():
                continue
            services.append((match.start(), rule))

    # Une demande de vol explicite reste locale même au milieu de plusieurs services.
    if len(services) > 1 and has(norm, FLIGHT + "|" + STATUS + r"|(?:[a-z]{2,3}|\d[a-z]|[a-z]\d) ?\d{1,4}"):
        intent, code = identify(norm, data, flight_code)
        if intent:
            return reply("flight", intent, code=code)
        llm = False
    if services:
        services = [(pos, key) for pos, key in services if agents.get(SERVICE_AGENTS.get(key), True)]
        if not services:
            return reply("poi", "service_disabled")

    keys = {key for _, key in services}
    if len(keys) > 1 and keys.issubset(POIS) and (
        keys == {"toilet", "prayer"} or not llm or step_free
        or has(norm, "puis|ensuite|apres|then|despues|luego|ثم|من بعد")
    ):
        choices = [POIS[key] for _, key in sorted(services)]
        wording = "service_choice" if keys == {"toilet", "prayer"} else "multiple_services"
        if kiosk == "B03" and POIS["rail"] in choices:
            choices = list(dict.fromkeys(
                POIS["information"] if poi == POIS["rail"] else poi for poi in choices
            ))
            if len(choices) == 1:
                return reply("poi", "gallery_help", poi=POIS["information"])
            wording = "gallery_choice"
        return {**reply("poi", wording), "intent": "service_choice", "choices": choices}

    # Une préférence de pause ne fixe ni le temps disponible ni une offre.
    # La décision revient au calculateur de trajet après validation du départ.
    coffee = len(services) == 1 and services[0][1] == "coffee"
    if not services or coffee:
        if not flight_code and not data.get("lost_flight") and re.fullmatch(DECLINE, norm):
            return reply("welcome", "thanks")
        family_offer = has(norm, FAMILY) and has(
            norm, "10|dix|ten|diez|oferta|descuento|(?:ال)?تخفيض|عشرة|remise|reduction|offre|discount|offer|(?:ال)?خصم"
        )
        shop = family_offer or has(norm.replace("coffee shop", "coffee"), SHOP)
        decline = has(norm, DECLINE)
        stay = has(norm, STAY) or decline
        if coffee or shop or stay:
            intent, code = identify(norm, data, flight_code, leisure=True)
            if intent and not code:
                return reply("flight", intent)
            if not code and data.get("lost_flight"):
                return reply("flight", "unavailable")
            if shop and not agents.get("commercial", True):
                return reply("poi", "service_disabled")
            negated = not decline and has(norm, "pas|non|no|not|don t|لا|ما بغيتش|مابغيتش")
            if not code and (shop or stay or negated):
                return reply("flight", "flight")
            if code:
                if negated or sum((coffee, shop, stay)) > 1:
                    return reply("poi", "leisure_choice")
                choice = "coffee" if coffee else "shop" if shop else "stay"
                return {**reply("flight", choice + "_flight", code=code), choice: True}

    if services:
        label, count, model = classify([key for _, key in sorted(services)], False if step_free else llm)
        if label == "checkin":
            # Seule la zone de formalités est sur le plan, pas les comptoirs
            # des compagnies. La borne B02 se trouve déjà dans cette zone.
            if kiosk == "B02":
                return reply("checkin", "already_here", tokens=count, model=model)
            if any(edge["destination"] == "node.checkin" for edge in data["edges"]):
                return reply("checkin", "checkin", poi="node.checkin", tokens=count, model=model)
            if data.get("site_only"):
                return reply("checkin", "checkin", tokens=count, model=model)
            return reply("poi", "information", tokens=count, model=model)
        if label == "baggage" and has(
            norm, "recoger|recoge|recogida|retiro|recuperer|retrait|livraison|claim|collect|pick up|استلام|استلم|ناخد"
        ) and not has(norm, "perdid[oa]s?|perdi|perdue?s?|egaree?s?|manquante?s?|missing|lost|ضاع|ضاعت|مفقود"):
            return reply("baggage", "baggage_claim", tokens=count, model=model)
        agent = SERVICE_AGENTS.get(label, "poi")
        fields = {}
        if label == "match":
            event = data.get("match") or {}
            for name in ("team", "opponent", "stadium", "city", "time"):
                field = event.get(name)
                if not isinstance(field, str) or not field.strip() or len(field) > 100 or not field.isprintable():
                    return reply(agent, "no_match", tokens=count, model=model)
                fields[name] = field
            phase = event.get("phase", "upcoming")
            if phase not in ("upcoming", "live", "finished"):
                return reply(agent, "no_match", tokens=count, model=model)
            fields.update(phase=phrase("match_" + phase, locale), score="", other_score="")
            scores = event.get("team_score"), event.get("opponent_score")
            if phase != "upcoming" and all(type(v) is int and 0 <= v <= 99 for v in scores):
                fields.update(score=f" {scores[0]}", other_score=f"{scores[1]} ")
        return reply(agent, label, tokens=count, model=model, values=fields)

    gate_request = re.fullmatch(
        r"(?:(?:salam|bonjour|hello|hola|مرحبا|السلام عليكم|سلام) )?"
        r"(?:(?:svp|s il vous plait|please|por favor|عا?فاك) )?(?:(?:ou est|ou se trouve|c est ou|je cherche|"
        r"fin kayn[ae]?|fin|win kayn[ae]?|"
        r"comment (?:je vais a|aller a|me rendre a|rejoindre|(?:je peux|puis je) (?:aller a|rejoindre|me rendre a))|"
        r"je (?:vais a|(?:veux|voudrais|dois) (?:aller a|rejoindre|me rendre a))|j aimerais (?:aller a|rejoindre)|"
        r"(?:guidez?|conduis|conduisez|accompagnez?|emmenez?|montrez?) moi(?: a| vers| le chemin pour)?|"
        r"(?:tu peux|pouvez vous|vous pouvez|peux tu) (?:me guider|me conduire|m accompagner|m emmener) (?:a|vers)|"
        r"donde esta|como llego a|como llegar a|quiero ir a|donde queda|donde se encuentra|"
        r"busco|estoy buscando|necesito ir a|(?:i m |i am )?looking for|i need(?: to (?:find|go to|get to))?|i want to go to|"
        r"ابحث عن|كنقلب على|بغيت(?: نمشي)?(?: ل)?|اريد الذهاب الى|"
        r"where is|show me|take me to|how do i get to|how can i get to|فين كاين[ةا]?|فين|كيفاش نمشي|كيفاش نوصل|اين|كيف اصل الى) )?"
        r"(?:(?:la |the )?(?:porte|gate|puerta(?: de embarque)?|بوابة|البوابة|لبوابة) )?([a-z]) ?([0-9]{1,2})"
        r"(?: s il vous plait| svp| please| por favor| من فضلك| عا?فاك)?", norm)
    if gate_request:
        gate = "gate." + gate_request[1].upper() + gate_request[2].zfill(2)
        if gate in {"gate.A01", "gate.A03", "gate.B04"} and any(e["destination"] == gate for e in data["edges"]):
            return reply("poi", "gate_only", poi=gate)
        return reply("flight", "unavailable")

    # « Suis-je en retard ? » porte sur le trajet, « Mon vol est-il en
    # retard ? » porte sur le statut de l'avion. Conserver toute référence
    # explicite pour que le contrôle d'identité du vol reste prioritaire.
    if MY_TIMING.search(norm):
        intent, code = identify(MY_TIMING.sub("vol", norm), data, flight_code)
        return reply("flight", "timing" if code else intent, code=code)
    intent, code = identify(norm, data, flight_code)
    if code and intent == "status" and has(norm, BOARDING_TIME):
        # Même fuseau et contrôles de fraîcheur que le tableau des départs.
        # Les seules heures connues sont celles de l'embarquement.
        boarding, values, _ = next_boarding(code.lower(), data)
        if boarding != "next_flight":
            return reply("flight", "unavailable")
        result = reply("flight", "boarding_time", code=code, values=values)
        if has(norm, TAKEOFF):
            result["message"] = phrase("boarding_only", locale) + " " + result["message"]
        return {**result, "intent": "status"}
    if intent:
        return reply("flight", intent, code=code)
    if step_free:
        return reply("poi", "step_free")
    if has(norm, r"aeroport|airport|aeropuerto|(?:ال)?مطار|wi ?fi|internet|bureau de change|distributeur|"
                 r"consigne|terminal|bornes? de recharge|recharger mon telephone|atm|currency exchange"):
        return reply("poi", "information")
    if has(norm, DISTRESS):
        return reply("assistance", "staff", assist="staff")
    if data.get("conversation") and (social := social_reply(norm, locale)):
        return {**reply("welcome", social["intent"], message=social["message"]), "topic": social["topic"]}
    # Transcription approximative (« toilé », « farmassi ») : rapprocher le mot
    # d'un lieu connu, puis repasser par les règles et la confirmation.
    if not data.get("approximate") and (guess := fuzzy.closest(norm, _vocabulary())):
        heard, word, score = guess
        term = _SPOKEN.get(word, word)
        # Un mot coupé (« toi lettes ») est remplacé d'un bloc.
        retry = answer(re.sub(r"\b" + re.escape(heard) + r"\b", term, norm) if heard in norm.split()
                       else norm.replace(heard, term), lang, {**data, "approximate": True}, flight_code, llm)
        if not retry.get("unrecognized") and retry["agent"] not in {"assistance", "guardrails"}:
            return {**retry, "approximate": {"heard": heard, "understood": word, "score": round(score, 2)}}
    # Une ville seule peut être reconnue au second passage sur les départs.
    # Un refus explicite ou une alerte ne doit jamais atteindre ce passage.
    return {**reply("guardrails", "blocked"), "unrecognized": True}


_VOCABULARY: list[tuple[str, str]] = []
# Formes orales sans règle propre, et le terme reconnu par les règles.
_SPOKEN = {"vece": "wc"}


def _vocabulary() -> list[tuple[str, str]]:
    """Termes des lieux et services, sans les alertes (urgence, police, aide)."""
    if not _VOCABULARY:
        _VOCABULARY.extend(fuzzy.build_vocabulary({**SERVICE_RULES, "pharmacy": PHARMACY, "customs": CUSTOMS}))
        _VOCABULARY.extend((word, "toilet") for word in _SPOKEN)
    return _VOCABULARY
