"""Questions pratiques sans source opérationnelle. Phrases entières uniquement.

Les demandes de trajet et de vol sont traitées ailleurs par le moteur du site.
Une correspondance de mot isolé dans une demande composée ne suffit pas.
"""
import re

from .catalog import LANGUAGES

# Motifs sur le texte normalisé après retrait des salutations. FR, EN, AR, ES, MA.
TOPICS = {
    "family_trip": (
        r"(?:nous voyageons|on voyage|je voyage|je suis|nous sommes|on est) (?:en famille|avec (?:mes|des|nos) enfants)|"
        r"en famille|we are travelling as a family|travelling with children|viajamos en familia|نسافر كعايلة|مسافرين مع الدراري",
        ("Vous voyagez ensemble. Cherchez-vous des toilettes, une pause café ou un trajet sans escalier ?",
         "Travelling together? Do you need restrooms, a café or a step-free route?",
         "هل تبحثون عن دورات المياه أو مقهى أو مسار دون درج؟",
         "¿Buscáis aseos, una cafetería o una ruta sin escaleras?",
         "واش كتقلبو على الطواليط، قهوة ولا طريق بلا دروج؟")),
    "stroller": (
        r"(?:(?:je voyage|nous voyageons|je suis|on est) avec |j ai )?une poussette|avec une poussette|"
        r"i have a stroller|i have a pushchair|llevo un carrito de bebe|معي عربة اطفال|عندي كروسة ديال البيبي",
        ("Pour la poussette, choisissez « Trajet sans escalier ». Quelle destination cherchez-vous ?",
         "For a stroller, choose a step-free route. Where are you going?",
         "اختاروا مساراً دون درج لعربة الأطفال. ما وجهتكم؟",
         "Para el carrito, elige una ruta sin escaleras. ¿Adónde vas?",
         "للكروسة، اختارو طريق بلا دروج. فين باغين تمشيو؟")),
    "lift": (
        r"(?:ou (?:est|trouver|se trouve)|je cherche|ou puis je trouver) (?:l |un |les |des )?ascenseurs?(?: le plus proche)?|"
        r"ascenseur|where is the (?:lift|elevator)|donde esta el ascensor|اين المصعد|فين كاين السانسور",
        ("Je ne peux pas confirmer l’emplacement d’un ascenseur. Demandez à un agent quel accès sans marches est disponible.",
         "I can’t confirm the lift location. Ask staff which step-free access is available.",
         "لا يمكنني تأكيد مكان المصعد. اسأل الموظفين عن المسار المتاح دون درج.",
         "No puedo confirmar dónde está el ascensor. Pregunta al personal por un acceso sin escalones.",
         "ما نقدرش نأكد فين السانسور. سول الموظف على الطريق اللي بلا دروج.")),
    "baggage_allowance": (
        r"(?:quel (?:est le )?poids(?: maximum| autorise)? (?:pour|de) (?:mon |un |les )?bagages?(?: (?:en )?cabine| en soute)?|"
        r"combien de (?:kilos|kg|bagages) (?:puis je (?:prendre|emporter)|ai je droit)(?: en (?:cabine|soute))?|"
        r"quelle est ma franchise bagage|what is my baggage allowance|cuanto equipaje puedo llevar|ما هو وزن الامتعة المسموح|شحال ديال الكيلو مسموح)",
        ("La franchise dépend de votre tarif et de votre compagnie. Vérifiez votre réservation ou demandez au comptoir de la compagnie.",
         "Your allowance depends on your fare and airline. Check your booking or ask at the airline desk.",
         "يعتمد الوزن المسموح على التذكرة وشركة الطيران. راجع الحجز أو اسأل الشركة.",
         "La franquicia depende de tu tarifa y compañía. Consulta tu reserva o el mostrador de la aerolínea.",
         "الوزن كيتبدل حسب التذكرة والشركة. شوف الحجز ولا سول الشركة فالشباك.")),
    "boarding_pass_lost": (
        r"(?:j ai perdu|je ne trouve plus|j ai oublie) (?:ma carte d embarquement|mon billet(?: d avion)?)|"
        r"carte d embarquement perdue|i lost my boarding pass|he perdido mi tarjeta de embarque|فقدت بطاقة الصعود|ضاع ليا البوردينغ",
        ("Adressez-vous à votre compagnie pour faire vérifier votre réservation. Gardez vos justificatifs pour son personnel.",
         "Ask your airline to check your booking. Show any documents only to its staff.",
         "اطلب من شركة الطيران التحقق من حجزك. لا تعرض وثائقك إلا لموظفيها.",
         "Pide a tu compañía que compruebe tu reserva. Muestra tus documentos solo a su personal.",
         "سول شركة الطيران باش تراجع الحجز. ورّي الوثائق غير للموظفين ديالها.")),
    "cancellation_help": (
        r"(?:mon |le )?vol (?:est |a ete )?annule (?:que (?:faire|dois je faire)|je fais quoi|comment me faire rembourser)|"
        r"que faire (?:en cas d annulation|si mon vol est annule)|my flight was cancelled what should i do|"
        r"han cancelado mi vuelo que hago|الغيت رحلتي ماذا افعل|تلغات ليا الرحلة اش ندير",
        ("Vérifiez l’annulation auprès de votre compagnie. Elle pourra vous indiquer les solutions de réacheminement ou de remboursement.",
         "Confirm the cancellation with your airline and ask about rebooking or refund options.",
         "تأكد من الإلغاء لدى شركة الطيران واسألها عن تغيير الحجز أو استرداد المبلغ.",
         "Confirma la cancelación con tu aerolínea y pregunta por las opciones de cambio o reembolso.",
         "تأكد من الإلغاء مع الشركة وسولهم على تبديل الحجز ولا استرجاع الفلوس.")),
    "documents": (
        r"quels (?:papiers|documents) (?:me faut il|faut il|sont necessaires)(?: pour voyager)?|"
        r"puis je voyager sans visa|(?:ai je besoin d un|faut il un) visa(?: pour (?:aller a |le |la )?[a-z ]{2,30})?|"
        r"do i need a visa|necesito visado|هل احتاج الى تاشيرة|واش خاصني فيزا",
        ("Les formalités dépendent de votre situation et du trajet. Vérifiez auprès du consulat et de votre compagnie, sans saisir vos documents ici.",
         "Requirements depend on your circumstances and trip. Check with the consulate and airline. Don’t enter documents here.",
         "تختلف الوثائق حسب وضعك ورحلتك. راجع القنصلية وشركة الطيران دون إدخال وثائقك هنا.",
         "Consulta al consulado y a tu compañía según tu situación y viaje. No introduzcas documentos aquí.",
         "الوثائق كتبدل حسب الحالة والسفر. سول القنصلية والشركة، وما تدخلش وثائقك هنا.")),
    "taxi_fare": (
        r"(?:combien coute|quel est le (?:prix|tarif) d) (?:un|le) taxi(?: (?:pour|vers|jusqu a) (?:le )?(?:centre ville|casablanca|casa))?|"
        r"prix du taxi|how much is a taxi|cuanto cuesta un taxi|كم سعر سيارة الاجرة|بشحال الطاكسي",
        ("Je n’ai pas de tarif vérifié. Consultez l’affichage officiel de la station de taxis avant de partir.",
         "I don’t have a verified fare. Check the official fare board at the taxi rank before leaving.",
         "لا أملك تعرفة مؤكدة. راجع الأسعار الرسمية في موقف سيارات الأجرة قبل الانطلاق.",
         "No tengo una tarifa verificada. Consulta las tarifas oficiales en la parada antes de salir.",
         "ما عنديش ثمن مؤكد. شوف الثمن الرسمي فمحطة الطاكسيات قبل ما تركب.")),
    "wifi_access": (
        r"comment (?:me connecter|se connecter|acceder) (?:au |a internet par le )?wi ?fi(?: de l aeroport)?|"
        r"how do i connect to wi ?fi|como me conecto al wifi|كيف اتصل الواي فاي|كيفاش نتاصل الويفي",
        ("Vérifiez le nom du réseau sur les panneaux officiels ou au point information. Ne communiquez aucun mot de passe ici.",
         "Check the network name on official signs or at the information desk. Don’t share passwords here.",
         "تحقق من اسم الشبكة على اللوحات الرسمية أو لدى الاستعلامات. لا تشارك كلمة المرور هنا.",
         "Confirma el nombre de la red en los carteles oficiales o en información. No compartas contraseñas aquí.",
         "تأكد من سميّة الريزو فاللوحات الرسمية ولا عند الاستقبال. ما تعطيش الموط دو پاس هنا.")),
    "lost_item": (
        r"(?:j ai perdu|j ai oublie|je cherche) (?:mon telephone|mes cles|mon portefeuille|mon portable|mes lunettes)(?: dans (?:l avion|le terminal))?|"
        r"i lost my phone|he perdido mi telefono|فقدت هاتفي|ضاع ليا التيليفون",
        ("Dans le terminal, signalez la perte aux objets trouvés. Si l’objet est resté dans l’avion, contactez votre compagnie.",
         "Report items lost in the terminal to lost property. For items left on board, contact your airline.",
         "أبلغ مكتب المفقودات عن أغراضك في المطار. إذا تركتها على الطائرة، تواصل مع شركة الطيران.",
         "Si fue en la terminal, avisa a objetos perdidos. Si fue en el avión, contacta con tu aerolínea.",
         "إلا ضاع فالمطار سول مكتب المفقودات. إلا نسيتيه فالطيارة تاصل بالشركة.")),
}

_PATTERNS = {key: re.compile(pattern) for key, (pattern, _) in TOPICS.items()}


def lookup(text, language):
    for key, pattern in _PATTERNS.items():
        if pattern.fullmatch(text):
            return {"intent": key, "message": TOPICS[key][1][LANGUAGES.index(language)]}
    return None
