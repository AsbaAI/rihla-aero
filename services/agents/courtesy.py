"""Courtoisies reconnues sans envoyer les mots du voyageur à un modèle."""
import re

_HELLO = (
    r"bonjour|bonsoir|coucou|salut|bienvenue(?: au maroc)?|"
    r"hello(?: there)?|hi|good (?:morning|afternoon|evening)|welcome(?: to morocco)?|"
    r"hola|buenos dias|buenas (?:tardes|noches)|bienvenid[oa]s? a marruecos|"
    r"salam(?: (?:3likom|alaykoum))?|مرحبا(?: بكم في المغرب| بيك فالمغرب| بكم| بك| بيك)?|"
    r"(?:ال)?سلام(?: عليكم(?: ورحمة الله(?: وبركاته)?)?)?|اهلا(?: وسهلا)?"
)
_THANKS = (
    r"(?:(?:un grand )?merci(?: beaucoup| bien| infiniment)?|je (?:vous|te) remercie)"
    r"(?: pour (?:tout|votre aide|ton aide)| a vous)?|"
    r"(?:vous etes|tu es|c est) (?:tres |vraiment )?(?:gentil(?:le)?|sympa|aimable|adorable)(?: de votre part| de ta part)?|"
    r"(?:thank you|thanks)(?: very much| so much| a lot)?(?: for your help)?|"
    r"(?:muchas )?gracias(?: por (?:todo|tu ayuda))?|شكرا(?: لك| لكم| جزيلا| بزاف)?|"
    r"بارك الله فيك|الله يعطيك الصحة|الله يرحم الوالدين|chou?kran"
)
_HOW = (
    r"comment (?:ca va|vas tu|allez vous|tu vas|vous allez|va la vie)|"
    r"(?:est ce que )?(?:ca va|tout va bien|tu vas bien|vous allez bien)|"
    r"(?:vous passez|tu passes) une bonne journee|(?:tu es|vous etes) en forme|"
    r"comment (?:se passe|va) (?:votre|ta) journee|how s your day(?: going)?|"
    r"how (?:are you(?: doing)?|is it going|s it going|do you do)|"
    r"como (?:estas|esta usted|te va)|que tal|كيف (?:حالك|حالكم|الحال|داير|دايرة)|"
    r"كيدايرة?|(?:واش )?لاباس(?: عليك)?|اش خبارك|labas(?: 3lik)?|ki ?dayra?"
)
_RECIPROCAL = r"et (?:toi|vous)|and you|y tu|y usted|و ?(?:انت|انتم|نتا|نتي)"
_WELL = (
    r"je vais (?:tres )?bien|(?:ca va )?(?:tres )?bien|tout va (?:tres )?bien|ca va merci|"
    r"(?:(?:mon|le) voyage|tout|ca) se passe (?:tres )?bien|"
    r"(?:i m|i am) (?:good|great|fine|well|okay)|fine|(?:estoy )?(?:muy )?bien|"
    r"(?:(?:my|the) trip|it)(?: is| s) going (?:very )?(?:well|great)|"
    r"(?:(?:mi|el) viaje|todo) va (?:muy )?bien|رحلتي (?:تسير بخير|جيدة)|الرحلة (?:دايزة مزيان|زوينة)|"
    r"(?:انا )?بخير|الحمد ?لله|لاباس الحمد ?لله"
)
_BYE = (
    r"au revoir|a (?:bientot|la prochaine|plus tard)|bonne (?:journee|soiree|route)|bon voyage|"
    r"good ?bye|bye(?: bye)?|see you(?: soon| later)?|have a nice day|"
    r"adios|hasta (?:luego|pronto)|buen viaje|و?الى اللقاء|مع السلامة|بسلامة|بالسلامة|bslama"
)
_WISH = (
    r"bon courage|bonne chance|good luck|(?:mucha |buena )?suerte|animo|"
    r"بالتوفيق|حظا موفقا|الله يوفقك"
)
_HOST = r"(?:nour ?ia(?: aero)?|nourya|(?:يا )?نوريا|rihla(?: aero)?|يا رحلة)"
_NAME = rf"(?: (?:{_HOST}|monsieur|madame|sir|madam|senor|senora))?"
_AND = r"(?:(?:et|and|y|و) )?"
# Le contrôle d'une porte ou d'un numéro de vol reste strict une fois les
# politesses retirées. Les mots significatifs ne sont jamais ignorés.
_INTRO = re.compile(rf"(?:(?:{_HELLO}|{_THANKS}|{_HOW}|{_WELL}|{_WISH}){_NAME} |{_HOST} )")
_END = re.compile(rf" (?:{_THANKS}|{_BYE}|{_WISH}){_NAME}$")
_SOCIAL = (
    ("goodbye", re.compile(rf"(?:{_BYE}){_NAME}(?: {_AND}(?:{_THANKS}|{_BYE}|{_WISH}))?")),
    ("how_are_you", re.compile(
        rf"(?:(?:{_HOW})(?: aujourd hui| today| hoy| اليوم)?|{_RECIPROCAL}){_NAME}")),
    ("feeling_well", re.compile(rf"(?:{_WELL})(?: (?:{_THANKS}))?")),
    ("appreciation", re.compile(
        r"(?:(?:est ce que )?(?:vous (?:aimez|appreciez)|tu (?:aimes|apprecies))|"
        r"(?:aimez|appreciez) vous|(?:aimes|apprecies) tu)"
        r"(?: (?:ca|le maroc|l aeroport|votre travail|ton travail|aider les voyageurs))?|"
        r"que pensez vous du maroc|do you (?:like|enjoy|appreciate) (?:it|morocco|the airport|your job)|"
        r"(?:te|le) gusta (?:marruecos|el aeropuerto|tu trabajo)|"
        r"(?:هل (?:تحب|تحبين|يعجبك)|واش (?:كيعجبك|عجبك|كتعجبك)) (?:المغرب|المطار)")),
    ("morocco", re.compile(
        r"je decouvre le maroc|c est (?:ma premiere fois|mon premier voyage) au maroc|"
        r"(?:oui )?j (?:aime|adore|apprecie)(?: beaucoup| bien)? le maroc|"
        r"(?:yes )?i (?:really )?(?:like|love) morocco|(?:si )?me (?:gusta|encanta) marruecos|"
        r"(?:احب|اعجبني|عجبني|كنبغي) المغرب(?: بزاف)?")),
    ("encouragement", re.compile(
        rf"(?:{_WISH})|(?:souhaite|souhaitez) moi (?:bon courage|bonne chance)|"
        r"je suis (?:(?:un peu|tres|vraiment|assez) )?(?:stressee?|nerveu(?:x|se))|je stresse|j ai peur de l avion|"
        r"j ai (?:un peu )?le trac|prendre l avion m inquiete|je suis (?:un peu )?angoissee?|"
        r"i m (?:a little )?anxious|me da miedo volar|"
        r"wish me (?:good )?luck|(?:i am|i m) (?:a little )?nervous|"
        r"deseame (?:buena )?suerte|estoy nervios[oa]|تمن[ىي]? لي التوفيق|انا متوترة?|دعي معايا")),
    ("welcome", re.compile(rf"(?:{_HELLO}){_NAME}")),
    ("thanks", re.compile(rf"(?:{_THANKS}){_NAME}")),
)


def passenger_request(text: str) -> tuple[str, str | None]:
    """Distinguer les politesses seules des questions qui les accompagnent."""
    # Limiter les enchaînements sans accepter du texte libre comme politesse.
    for _ in range(5):
        for intent, pattern in _SOCIAL:
            if pattern.fullmatch(text):
                return text, intent
        if intro := _INTRO.match(text):
            text = text[intro.end():]
        elif connector := re.match(r"(?:et|and|y) ", text):
            text = text[connector.end():]
        elif end := _END.search(text):
            # « Non merci » conserve son sens de refus d'une offre.
            if text[:end.start()].split()[-1] in {"non", "no", "لا"}:
                break
            text = text[:end.start()]
        else:
            break
    return text, None
