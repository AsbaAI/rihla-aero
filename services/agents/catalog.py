"""Réponses relues, sans gabarit choisi par le voyageur ou par un modèle."""
LANGUAGES = ("fr", "en", "ar")
POIS = {"coffee": "poi.cafe", "toilet": "poi.wc", "prayer": "poi.prayer",
        "rail": "poi.train", "information": "poi.help"}

COPY = {
    "zone_one": ("Voici le chemin vers les formalités en zone 1.",
                 "Here is the route to the check-in area in Zone 1.",
                 "إليك الطريق إلى منطقة التسجيل رقم 1."),
    "already_here": ("Vous êtes déjà en zone 1, aux formalités.",
                     "You are already in Zone 1, at check-in.",
                     "أنت الآن في المنطقة 1 عند التسجيل."),
    "welcome": (
        "Bienvenue ! Indiquez votre numéro de vol, une destination ou un service dans l’aéroport.",
        "Welcome! Give me your flight number, destination or an airport service.",
        "مرحبا بكم! أدخلوا رقم الرحلة أو الوجهة أو الخدمة المطلوبة في المطار."),
    "thanks": ("Avec plaisir. Bon voyage !", "You're welcome. Have a good trip!", "على الرحب والسعة. رحلة موفقة!"),
    "blocked": (
        "Je peux vous aider à trouver un vol, une porte ou un service de l’aéroport.",
        "I can help you find a flight, a gate or an airport service.",
        "يمكنني مساعدتكم في العثور على رحلة أو بوابة أو خدمة بالمطار."),
    "privacy": (
        "Gardez vos données personnelles confidentielles. Le numéro de vol suffit pour le guidage.",
        "Keep personal details private. A flight number is enough for directions.",
        "يرجى عدم إدخال بيانات شخصية. رقم الرحلة يكفي للإرشاد."),
    "lost_child": (
        "Prévenez immédiatement un agent sur place. Indiquez-lui la borne {kiosk} et l’endroit où vous vous êtes vus pour la dernière fois. Aucun service externe n’a été contacté.",
        "Tell airport staff immediately. Give them kiosk {kiosk} and where you last saw each other. No external service has been contacted.",
        "أبلغوا موظف المطار فوراً برقم الشاشة {kiosk} وآخر مكان كنتم فيه معاً. لم يتم الاتصال بأي جهة خارجية."),
    "medical": (
        "Demandez immédiatement à un agent sur place de contacter les secours. Indiquez la borne {kiosk}. Cette démonstration ne passe aucun appel.",
        "Ask a staff member here to call emergency services now. Give them kiosk {kiosk}. This demo makes no calls.",
        "اطلبوا فوراً من موظف بالمطار الاتصال بالإسعاف واذكروا رقم الشاشة {kiosk}. لا تجري هذه المحاكاة أي مكالمة."),
    "accessibility": (
        "Demandez l’assistance d’un agent à la borne {kiosk}. Le parcours sans marches n’est pas certifié. Vous pouvez communiquer par écrit ici.",
        "Please ask staff for assistance at kiosk {kiosk}. Step-free access is unverified. You can type your request here.",
        "اطلبوا المساعدة من الموظفين عند الشاشة {kiosk}. المسار دون درج غير مؤكد. يمكنكم التواصل بالكتابة هنا."),
    "staff": (
        "Adressez-vous à un agent sur place et indiquez la borne {kiosk}. Les demandes de cette simulation restent locales.",
        "Ask a member of staff here and mention kiosk {kiosk}. Requests in this demo stay local.",
        "تواصلوا مع أحد الموظفين هنا واذكروا الشاشة {kiosk}. تبقى الطلبات محلية في هذه المحاكاة."),
    "flight": (
        "Quel est votre numéro de vol ou votre ville de destination ?",
        "What is your flight number or destination city?",
        "ما رقم الرحلة أو مدينة الوصول؟"),
    "scan_ticket": (
        "Confirmez le démarrage du scanner, puis présentez le code de votre billet.",
        "Confirm to start the scanner, then show the code on your boarding pass.",
        "أكد تشغيل الماسح ثم اعرض الرمز الموجود على بطاقة الصعود."),
    "scan_unavailable": (
        "Le scanner est indisponible. Indiquez votre numéro de vol ou choisissez un départ.",
        "The scanner is unavailable. Enter your flight number or select a departure.",
        "الماسح غير متاح. أدخل رقم رحلتك أو اختر رحلة من القائمة."),
    "step_free": (
        "Trajet sans marches activé. Choisissez un vol, une porte ou un service.",
        "Step-free routes enabled. Choose a flight, gate or service.",
        "تم تفعيل المسار دون درج. اختر رحلة أو بوابة أو خدمة."),
    "step_free_route": (
        "Trajet sans marches sélectionné sur le plan de démonstration.",
        "Step-free route selected on the demo map.",
        "تم اختيار مسار دون درج على الخريطة التجريبية."),
    "coffee_flight": (
        "Vérifiez sur le trajet du vol {code} si la marge permet une pause café.",
        "Check the route for flight {code} to see if there is time for a coffee break.",
        "راجع مسار الرحلة {code} لمعرفة ما إذا كان الوقت يسمح باستراحة قهوة."),
    "timing": (
        "Je vérifie votre marge avant l’embarquement du vol {code}.",
        "I’ll check how much time you have before boarding flight {code}.",
        "سأتحقق من الوقت المتبقي لك قبل صعود الرحلة {code}."),
    "shop_flight": (
        "Je vérifie si vous pouvez passer par la boutique Atlas avant le vol {code}.",
        "I’ll check whether you can visit the Atlas shop before flight {code}.",
        "سأتحقق مما إذا كان بإمكانك زيارة متجر أطلس قبل الرحلة {code}."),
    "stay_flight": (
        "Je vérifie le temps disponible avant de partir vers la porte du vol {code}.",
        "I’ll check how much time you have before heading to the gate for flight {code}.",
        "سأتحقق من الوقت المتاح قبل التوجه إلى بوابة الرحلة {code}."),
    "leisure_choice": (
        "Choisissez une seule option parmi celles disponibles pour votre vol.",
        "Please choose just one of the options available for your flight.",
        "يرجى اختيار خيار واحد فقط من الخيارات المتاحة لرحلتك."),
    "identified": (
        "Vol {code} sélectionné. Vérifiez le plan et la marge avant embarquement.",
        "Flight {code} selected. Check the route and time left before boarding.",
        "تم اختيار الرحلة {code}. راجعوا المسار والوقت المتبقي قبل الصعود."),
    "status": (
        "Le vol {code} figure au programme simulé. Aucune donnée de retard en temps réel. Vérifiez l’affichage officiel.",
        "Flight {code} is on the simulated schedule. There are no live delay updates. Check official displays.",
        "الرحلة {code} مبرمجة في المحاكاة. لا تتوفر معلومات آنية عن التأخير. راجعوا الشاشات الرسمية."),
    "gate_only": (
        "Voici le trajet vers la porte demandée. Confirmez votre porte sur le tableau des vols.",
        "This is the route to the requested gate. Check the flight board for your assigned gate.",
        "هذا مسار البوابة المطلوبة. تأكد من بوابة رحلتك على لوحة الرحلات."),
    "unknown": (
        "Je n’ai pas retrouvé ce vol. Choisissez un départ à l’écran ou demandez de l’aide.",
        "I couldn't find that flight. Select a departure on screen or ask staff.",
        "لم أجد هذه الرحلة. اختاروا رحلة على الشاشة أو اسألوا الموظفين."),
    "ambiguous": (
        "Plusieurs vols correspondent. Choisissez votre départ à l’écran ou consultez un agent.",
        "Several flights match. Select your departure on screen or ask staff.",
        "توجد عدة رحلات مطابقة. اختاروا رحلتكم على الشاشة أو اسألوا الموظفين."),
    "cancelled": (
        "Le programme indique une annulation. Confirmez auprès de la compagnie avant de vous déplacer.",
        "The schedule indicates a cancellation. Check with the airline before proceeding.",
        "يشير الجدول إلى إلغاء الرحلة. تأكدوا من شركة الطيران قبل التوجه إلى البوابة."),
    "unavailable": (
        "Je ne peux pas confirmer ce départ. Consultez l’affichage officiel ou un agent avant de vous déplacer.",
        "I cannot confirm this departure. Check an official display or ask staff before proceeding.",
        "لا يمكنني تأكيد هذه الرحلة. راجعوا الشاشة الرسمية أو اسألوا الموظفين قبل التوجه إلى البوابة."),
    "coffee": (
        "Le café figure sur le plan de démonstration. Vérifiez d’abord votre marge d’embarquement.",
        "The café is on the demo map. Check your boarding time before stopping.",
        "المقهى موجود على الخريطة التجريبية. تحققوا أولاً من الوقت المتبقي للصعود."),
    "toilet": ("Vous pouvez afficher le trajet vers les toilettes.", "You can display the route to the restrooms.",
               "يمكنكم عرض المسار إلى دورات المياه."),
    "prayer": ("Vous pouvez afficher le trajet vers la salle de prière.", "You can display the route to the prayer room.",
               "يمكنكم عرض المسار إلى المصلى."),
    "information": ("Vous pouvez afficher le trajet vers le comptoir d’information.", "You can display the route to the information desk.",
                    "يمكنكم عرض المسار إلى مكتب الاستعلامات."),
    "baggage_claim": (
        "Suivez les panneaux « Livraison bagages ». Consultez les écrans des arrivées pour le tapis de votre vol.",
        "Follow the baggage claim signs. Check the arrivals screens for your flight’s carousel.",
        "اتبع لوحات استلام الأمتعة. راجع شاشات الوصول لمعرفة سير الأمتعة المخصص لرحلتك."),
    "baggage": (
        "Pour un bagage manquant, adressez-vous au service bagages de votre compagnie. Gardez le reçu de l’étiquette avec vous.",
        "For a missing bag, contact your airline's baggage desk. Keep your bag tag receipt with you.",
        "عند فقدان الأمتعة، توجهوا إلى مكتب الأمتعة التابع لشركة الطيران واحتفظوا بوصل التسجيل."),
    "checkin": (
        "Pour l’enregistrement et le dépôt de bagages, vérifiez le comptoir de votre compagnie sur l’écran des départs.",
        "For check-in or bag drop, check the departures board for your airline’s counter.",
        "للتسجيل وتسليم الأمتعة، راجعوا شاشة المغادرة لمعرفة شباك شركة الطيران."),
    "transfer": (
        "Pour une correspondance, vérifiez la porte auprès de votre compagnie et suivez la signalétique « Correspondances ».",
        "For a connection, confirm your gate with your airline and follow the Transfers signs.",
        "لمواصلة الرحلة، تأكدوا من البوابة مع شركة الطيران واتبعوا لوحات رحلات الربط."),
    "rail": (
        "Le plan de démonstration indique l’accès à la gare. Vérifiez la ville, le quai et l’horaire auprès du transporteur.",
        "The demo map shows station access. Check the city, platform and departure time with the rail operator.",
        "تظهر الخريطة التجريبية مدخل المحطة. تأكدوا من المدينة والرصيف والتوقيت لدى شركة النقل."),
    "transport": (
        "Pour les taxis, bus et navettes, consultez le comptoir des transports. Les horaires et tarifs ne sont pas disponibles ici.",
        "Ask the transport desk about taxis, buses and shuttles. Times and fares are unavailable here.",
        "لسيارات الأجرة والحافلات، استفسروا لدى مكتب النقل. المواعيد والأسعار غير متوفرة هنا."),
    "service_disabled": (
        "Ce service est indisponible sur cette borne. Adressez-vous au personnel de l’aéroport.",
        "This service is unavailable at this kiosk. Please ask airport staff.",
        "هذه الخدمة غير متاحة على هذه المحطة. يرجى الاستفسار لدى موظفي المطار."),
    "match_upcoming": ("À venir", "Upcoming", "قادمة"),
    "match_live": ("En cours", "In progress", "جارية الآن"),
    "match_finished": ("Terminé", "Final result", "انتهت"),
    "match": (
        "Match simulé · {phase} · {team}{score} – {other_score}{opponent} · {stadium}, {city} · {time}.",
        "Simulated match · {phase} · {team}{score} – {other_score}{opponent} · {stadium}, {city} · {time}.",
        "مباراة تجريبية · {phase} · {team}{score} – {other_score}{opponent} · {stadium}، {city} · {time}."),
    "no_match": (
        "Aucun match n’est renseigné. Vérifiez le stade et la ville sur votre billet de match.",
        "There is no match listed. Check the stadium and city on your match ticket.",
        "لا توجد مباراة مسجلة. تأكدوا من الملعب والمدينة على تذكرتكم."),
}


def phrase(key: str, lang: str, **values) -> str:
    return COPY[key][LANGUAGES.index(lang)].format(**values)
