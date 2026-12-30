# NourIA sur iPhone et borne en aéroport

## Vérifier la prise de parole et les mots compris

Une même piste filtrée alimente le détecteur de parole, WebRTC et le repli Whisper. Les consignes de `gpt-live-transcribe` préservent les changements de langue, les codes de vol et les négations. La borne évite de dicter au modèle une liste de destinations qu’il pourrait réciter dans le bruit. Pour tester l’écoute, contrôler séparément le niveau reçu, les mots affichés, la destination proposée et la confirmation.

1. Tester sur téléphone avec le profil Realtime par défaut (`near_field`). Si le micro est intégré à une borne et éloigné du voyageur, comparer `RIHLA_MIC_PROFILE=far_field` sur les mêmes phrases et aux mêmes distances. Ces profils agissent sur la réduction du bruit. Avec GPT Live, le navigateur décide du début et de la fin de parole et le détecteur serveur est désactivé.
2. Avec des volontaires informés, faire varier les langues, les accents et les distances. Répéter au calme, pendant une annonce et devant des voix concurrentes. Inclure « toilettes », « non, la pharmacie », « oui », des numéros de vol et une demande d’aide. Rejouer chaque fond seul pour vérifier les faux départs.
3. Relever séparément le taux de paroles détectées, les faux départs par minute, le taux d’erreur sur les mots, les destinations correctes, les corrections ignorées et le délai entre fin de parole et reformulation (médiane et 95e centile). Vérifier aussi les refus et les coupures réseau. Ne pas conserver de voix de voyageurs dans les journaux.

Le test `node tests/microphone.test.mjs` porte sur des signaux synthétiques. Il ne mesure pas la précision des mots en aérogare. Le filtrage logiciel ne garantit pas l’isolement d’une voix parmi plusieurs. Prévoir un micro directionnel et un mode tactile dans le hall.

### Vérifier les décisions sur texte

Exécuter `python -B -m unittest tests.test_voice_orders tests.test_safety_corpus` avec les dépendances de développement. Ces tests injectent des textes déjà transcrits. Ils vérifient la décision du routeur indépendamment du bruit et du microphone.

- Sur le tableau fictif contenant AT103, « Mon vol AT cent trois » doit sélectionner AT103. Une heure mentionnée en anglais ne doit pas sélectionner un vol.
- « Il y a de la fumée dans les toilettes » doit afficher l’alerte de sécurité et le numéro de borne. Vérifier aussi une personne disparue et une difficulté respiratoire, avec la source des vols coupée.
- La borne oriente la personne vers le personnel sur place. Aucun appel externe n’est effectué. Vérifier les consignes avec le responsable sécurité du site avant un pilote.

### Quand la borne demande une confirmation

| Situation | Comportement attendu |
| --- | --- |
| Transcription sur une piste silencieuse, annonce typique du terminal ou score très faible | Aucune destination proposée. Une carte déjà ouverte reste disponible sans compte à rebours. |
| Mot incertain, langue incertaine dans Whisper, fragment sans résultat final ou plusieurs passagers proches | Lire la proposition. Attendre un choix tactile ou une confirmation orale claire, même après trois secondes. |
| « Oui » incertain ou annonce de fond pendant la confirmation | Garder la proposition. Vérifier qu’aucun trajet ne démarre et qu’un « non » permet toujours de reformuler. |
| « No quiero la farmacia sino los baños » ou « لا أريد القهوة بل المرحاض » | Proposer les toilettes. Si le segment contenant une possible négation a été écarté par Whisper, redemander la phrase. |
| « Où est le check-in ? », « Where is the cafeteria? », « Fin kaynin les toilettes ? » en mode Auto | Répondre respectivement en français, en anglais et en darija. Une phrase incompréhensible ne verrouille pas la langue. |

Sur les navigateurs compatibles à 44,1 ou 48 kHz, [RNNoise](../apps/terminal/vendor/README.md#réduction-du-bruit-du-micro) traite des trames de 10 ms dans un AudioWorklet. Le mélange garde 22 % de la piste d’entrée synchronisée pour les consonnes. Si le modèle ne charge pas à temps ou si le navigateur ne le prend pas en charge, les filtres Web Audio et la détection par niveau restent disponibles. Le micro reste ouvert entre les tours d’une conversation continue. Le navigateur ne conserve aucun fichier audio.

Les seuils suivants servent à la mise au point. Ils ne représentent pas un taux de réussite et doivent être réévalués par langue sur site.

- Le modèle continu ne renvoie aucun score de confiance. Les contrôles acoustiques, la cohérence du texte et la confirmation restent indispensables. En compatibilité avec un serveur fournissant des `logprobs`, appliquer les seuils suivants. Hors ponctuation, rejeter si la moyenne est inférieure à −1,15 ou si un jeton descend sous −4. Demander confirmation si la moyenne est inférieure à −0,48 ou un jeton sous −1,65. En l’absence de scores, les contrôles acoustiques et textuels restent actifs. Si le détecteur ne voit aucun début local et moins de deux trames à 0,45 ou plus sur au moins huit paquets, écarter la transcription.
- Whisper écarte les segments sous 0,35. Si une partie des mots a été écartée, seule une commande isolée de refus ou d’arrêt peut subsister. Sous 0,55 ou en cas d’hésitation sur la langue, le résultat final doit être confirmé. En mode Auto, une meilleure langue prise en charge sous 0,25 ou à moins de 0,07 de la meilleure alternative est incertaine.
- Quatre paquets consécutifs de 80 ms dont le pic RMS dépasse 0,006 avant la parole ou pendant le compte à rebours imposent une confirmation. Les demandes d’aide identifiées conservent leur parcours prioritaire. Le bouton d’assistance reste nécessaire si le son est inexploitable.

### Rejouer le test de détection

Avec Node et FFmpeg, lancer `node benchmarks/voice-noise.mjs`. Pour un autre bruit, passer en argument le chemin d’un fichier mono PCM flottant 32 bits little-endian à 48 kHz, d’au moins 16 s. Le script compare le détecteur classique et le filtre neuronal hors navigateur, sans traitement matériel. Le fond est à 0,035 RMS. Douze fenêtres de 5 s se chevauchent par pas de 1 s. Les dix extraits du dépôt sont deux annonces par langue, à 0,083 RMS, ajoutées après une seconde du même fond.

| Mesure locale | Détecteur classique | Avec RNNoise |
| --- | ---: | ---: |
| Faux départs sur le fond synthétique seul | 12/12 | 0/12 |
| Départs dans les 550 premières ms de l’extrait sur le fond synthétique | 0/10 | 10/10 |
| Faux départs sur le fond du film de démonstration seul | 9/12 | 0/12 |
| Départs dans les 550 premières ms de l’extrait sur le fond du film | 10/10 | 10/10 |

Le fond du film reste hors dépôt. Ces fenêtres ne sont pas indépendantes. Le banc mesure le début de la parole uniquement. Sur d’autres essais du décodeur Whisper Tiny local, les demandes françaises de toilettes et de prière ont été comprises aux trois niveaux de fond testés. Des échecs persistent sur « Dakar » et en darija. Sur un extrait espagnol très court, « Hola » correctement reconnu avant filtrage a été omis ou transcrit « Fola » après filtrage. Vérifier ces cas avec de nouveaux locuteurs et une connexion Realtime réelle avant d’en déduire une amélioration de la transcription.

## Voix centrale et bruit latéral

Choisir **Mains libres**, autoriser les capteurs et se placer au centre. [Voice Focus Standard](proximite.md#voice-focus-standard) est inclus sans clé ni modèle supplémentaire dans la démo interactive avec YuNet. Le navigateur compare les mouvements des lèvres et les variations d’énergie sonore. Avec des voisins proches clairement latéraux, le système demande une confirmation explicite du trajet. Avec deux personnes au centre, alterner les prises de parole. Vérifier que deux bouches synchrones bloquent le signal. Sur téléphone, conserver le profil par défaut et tester l’isolation vocale du système si elle existe. Le mode personnel applique également ce filtre par défaut, directement sur le téléphone.

### Vérifications reproductibles

- `node tests/speaker-sync.test.mjs` vérifie les décalages positifs et négatifs, les mouvements silencieux, la voix faible, les confirmations, le cadrage de secours, le changement de personne et la libération de l’analyseur.
- `node benchmarks/speaker-sync.mjs` avec FFmpeg mesure la continuité sur dix annonces en français, anglais, espagnol, arabe et darija. Une ouverture de bouche **synthétique** est calculée à partir de l’énergie des mêmes enregistrements toutes les 60 ms. Chaque extrait est joué avec une avance de 80 ms de l’image, sans décalage, avec 80 ms de retard et avec une bouche immobile. La simulation calcule l’énergie du signal transmise et la plus longue coupure continue au-dessus de 0,006 RMS par blocs de 20 ms. Sur le banc local, après réglage, le maximum des coupures avec mouvement est de 40 ms. Avec une bouche immobile, aucune énergie n’est transmise. Ces résultats portent sur la temporisation du filtre. Ils ne mesurent ni la compréhension en conditions réelles ni la séparation de deux voix.
- `python -B tests/browser_interactive.py` avec Chromium teste la piste PCM et une connexion Realtime simulée. En groupe, observer le rejet lorsque les lèvres de la personne au centre sont immobiles, puis quand le son commence 350 ms après leur fermeture. Seule, la personne est écoutée dans tous les cas. Vérifier qu’une phrase synchrone passe et que le retour au mode solo laisse le micro disponible sans nouvelle demande de permission.

- `python -B tests/browser_camera_lifecycle.py` teste le vrai détecteur YuNet du navigateur avec un portrait de démonstration. La même voix est jouée devant une bouche immobile, une bouche animée, puis un masque simulé. Le test vérifie les appels de transcription, la confirmation en cas de masque et l’absence de transfert d’image. Rejouer sur WebKit avec `tests/browser_webkit.py`.

### Essai sur borne

Pour une borne de test équipée de **deux capsules synchronisées** de même gain, placées horizontalement à égale distance du centre, configurer `RIHLA_MIC_PROFILE=front_pair` côté serveur, redémarrer et choisir **Mains libres**. Vérifier `front_pair: true` sur `/v2/status`. Ce champ indique la configuration, pas le matériel détecté. Vérifier aussi que le navigateur livre deux canaux distincts, idéalement à 48 kHz, et que le module `/front-pair.js` se charge. Deux canaux identiques ne donnent aucune information directionnelle. Le mode demande un gain fixe et désactive de préférence l’isolation vocale du système. Un seul canal ou un module indisponible laisse le filtre visuel en service, sans séparation stéréo. Pour arrêter le test, remettre le réglage initial. Ne pas activer ce mode sur un téléphone ou une barre de microphones qui fournit déjà un mixage directionnel.

Le traitement additionne les deux canaux et utilise leur différence pour estimer la composante latérale par un filtre adaptatif. Il ne reconnaît pas les voix. Le test reproductible `node tests/microphone.test.mjs` mélange deux signaux synthétiques à 48 kHz. La cible est en phase et le bruit est décalé de 8 échantillons entre gauche et droite. Sur la seconde moitié du signal, le résidu par rapport à la cible connue diminue de **8,42 dB** face au canal gauche seul. Cette mesure n’évalue ni la compréhension des mots ni un environnement réel.

Pour simuler deux personnes parlant en même temps que la personne centrale, lancer `node benchmarks/front-pair.mjs` avec FFmpeg. Le test mélange trois extraits de parole de la démo à niveau efficace égal sur 3,34 secondes. Les deux voix latérales ont un retard symétrique entre les capsules. Le calcul compare le signal filtré à la voix centrale seule, après compensation du retard du filtre. Les gains sont plus modestes que pour une source unique de bruit.

| Décalage latéral à 48 kHz | Réduction du résidu par rapport au seul micro gauche | Réduction par rapport au mélange mono des deux micros |
| --- | --- | --- |
| 0 échantillon | 0 dB | 0 dB |
| 4 échantillons | 1,18 dB | 1,08 dB |
| 8 échantillons | 2,04 dB | 1,73 dB |
| 12 échantillons | 2,47 dB | 1,84 dB |

Aucune réverbération n’est simulée. À retard nul, le filtre ne dispose d’aucun indice spatial. Utiliser une barre de microphones directionnelle avec formation de faisceau intégrée pour un pilote en hall et refaire les essais sur place avant de conclure.

| Essai avec volontaires | Vérification |
| --- | --- |
| Une personne seule parle doucement, puis garde la bouche masquée | Si le visage reste détecté, vérifier que les deux demandes sont reçues. Comparer avec le bouton micro manuel. |
| En groupe, la cible remue les lèvres en silence, puis un voisin parle après une demi-seconde | Contrôler que le son reste bloqué. Refaire avec un véritable « oui » et « non » synchronisés. |
| Deux voisins parlent pendant que la personne centrée garde la bouche immobile | Ni transcription ni changement de destination. Refaire en contre-jour et avec un passant hors champ. |
| Les trois parlent ensemble en proposant des lieux différents | Contrôler la destination reformulée avant de confirmer. Relever chaque confusion avec et sans le filtre stéréo. |
| Une personne arrive pendant le compte à rebours | Le silence ne déclenche plus le trajet en présence de voisins proches. |
| Dire « stop » et « gare » pendant le tracé, la flèche, le film puis la visite 3D | La présentation continue sans transcription. Rien ne se déclenche à la reprise. Une nouvelle phrase après la fin est traitée. |
| Demander de l’aide pendant une présentation | Utiliser le tactile. L’écoute suspendue ignore aussi les demandes vocales d’urgence. Vérifier la visibilité et l’accessibilité physique de l’aide avant tout pilote. |

Le navigateur peut garder le voyant du micro allumé pendant le guidage. La borne continue d’écouter discrètement : une nouvelle demande reconnue arrête la vidéo et affiche sa carte de confirmation. Les autres paroles, la répétition du trajet affiché et la voix de NourIA restent sans effet. En groupe, l’écoute est suspendue. Une pause tactile, la fermeture du QR ou le retour à l’accueil permet la reprise après la voix. La fin de session, la perte de présence et la désactivation des capteurs restent prioritaires.

## Continuité en mains libres

Pour une démo privée, toucher **Mains libres**, lire le rappel de confidentialité puis activer **Utiliser Realtime à proximité** et choisir une voix. L’ouverture de la caméra et le partage du son avec OpenAI sont deux décisions distinctes. Sans partage, la synthèse dépend du téléphone. Après une perte de connexion, vérifier le message de secours avant de comparer les timbres.

| Action | Comportement attendu |
| --- | --- |
| Approcher, s’arrêter, rester silencieux 12 s puis demander une pharmacie | Un seul salut. L’écoute locale reste disponible. Après 10 s de silence, le canal distant passe en veille. |
| Reculer brièvement puis revenir | La piste micro s’arrête hors de la zone proche. Le retour réactive l’écoute sans répéter l’accueil. Une absence stable réarme le salut et efface le parcours. |
| Ouvrir Services entre deux phrases puis revenir | La transmission se suspend. La voix et le canal Realtime sont conservés. |
| Mettre la visite 3D ou le film en pause et attendre une actualisation | Même position et même état de lecture si le trajet reste valide. Un changement de porte ou une déviation invalide l’ancienne vue. |
| Toucher Terminer pendant une réponse | Le micro et la caméra sont libérés immédiatement. Seule la sortie audio peut achever le salut. |
| Répéter le parcours en arabe puis activer la réduction des animations | Les directions physiques restent les mêmes. La visite se lance sur demande. |

Les enseignes Marjane, Café Atlas, Médina, Thé du Rif, Argan et Bab Fès sont des **repères fictifs de démonstration**. Aucune présence réelle, offre ou relation commerciale n’est garantie. Les repères sont calés sur les images du catalogue de simulation à 24 images par seconde. Les films fournis par un exploitant restent inchangés.

## Choisir la langue

**Auto** est actif à l’ouverture. La borne salue brièvement dans la langue affichée. À chaque nouvelle demande orale ou écrite, elle recherche des indices en français, anglais, espagnol, arabe standard et darija. Une phrase claire peut changer la langue sans rouvrir le micro. Un numéro comme « RX101 » seul conserve la langue en cours.

La confirmation, sa correction éventuelle, le guidage et le QR utilisent la langue de la proposition. Après cette étape, la détection reprend. Toucher le nom d’une langue la fixe pour la visite. Toucher **Auto** réactive la détection. Le choix reste local à la visite.

| Essai | Résultat à contrôler |
| --- | --- |
| Dire « Hola, ¿dónde están los baños? » | NourIA répond « ¡Hola, qué gusto recibirte! ¿Los aseos? » et affiche la confirmation en espagnol. |
| Répondre « No », attendre la fin de la relance puis dire « Where are the restrooms? » | La relance reste en espagnol. La nouvelle demande, les boutons et la confirmation passent en anglais. Le mode Auto reste actif. |
| Après une demande en anglais, saisir « فين كاينين الطواليط؟ » | La borne répond en darija et l’interface passe de droite à gauche. |
| Toucher **English**, puis écrire « Où sont les toilettes ? » | Réponse, destination, directions et mémo QR en anglais. |
| Toucher **Auto**, puis dire « عافاك فين كاينة الصيدلية؟ » | Darija et affichage de droite à gauche. Si le son est ambigu, choisir **الدارجة**. |
| Depuis B01 en simulation, demander la salle de prière en arabe puis en darija | Comparer la première étape, le total et le QR. Lire « 5 دقائق » en arabe et « 5 دقايق » en darija. La synthèse reçoit « خمس دقائق » ou « خمس دقايق » une seule fois pour ce trajet direct. |
| Terminer ou quitter durablement la zone de présence en mains libres | La prochaine personne retrouve le mode Auto. |

Whisper peut compléter le texte par un indice acoustique fiable sur la phrase finale. Il partage le même code audio pour les deux variétés d’arabe. Les mots de la phrase permettent de distinguer la darija. Pour un énoncé très court ou dans le bruit, utiliser une phrase complète ou choisir la langue manuellement.

## Essai de deux minutes

Ouvrir la démo Render privée dans Safari au premier plan. Autoriser le micro et la caméra. Si nécessaire, toucher le bouton de démarrage audio. Faire l’essai avec des volontaires et des données fictives. Une clé OpenAI peut entraîner une facturation. En l’absence de voix, la saisie et les boutons restent utilisables.

| Essai | Résultat à contrôler |
| --- | --- |
| Dire « Mon toilette » pendant l’accueil | La voix s’interrompt. NourIA propose « Les toilettes ? ». Aucun trajet avant la confirmation. |
| Relire **Vous avez dit**, puis toucher **Corriger** | La validation automatique disparaît. Attendre 4 s. Remplacer les toilettes par « Comment me rendre à la porte A03 ? ». Vérifier qu’une seule carte s’ouvre, vers A03. |
| Demander les toilettes, puis dire « pharmacie » et « stop » pendant le traitement, le merci, le QR et le souhait final | Aucun changement de destination, aucune nouvelle requête et aucune commande différée. Le bouton tactile d’aide reste utilisable. |
| Ouvrir le QR manuellement pendant un trajet | Le décompte démarre à 8 s. Fermer pour rester sur le plan ou prolonger avec **Rester 10 s**. Vérifier la réouverture de la fiche sur téléphone après le retour. |
| Attendre la fin du film | « Merci ! » après 3 s, QR de l’itinéraire encore 2 s plus tard. Après 8 s sans interaction à partir de l’affichage du QR, la carte disparaît et l’avatar revient en grand. Il souhaite bon voyage dans la langue retenue. Le mode muet affiche le texte seul. Poser une autre question sans redemander les capteurs en mode direct. |
| Répondre « Non » | La première proposition est annulée. La nouvelle écoute dure au plus 10 s. Un nouveau besoin stable peut être reformulé après une pause de vérification plus longue. Une correction qui arrive avant la proposition annule le premier choix. |
| Dire « Pas la pharmacie, plutôt la salle de prière » puis « Oui » | La carte, la direction annoncée et la destination correspondent à la salle de prière. |
| Seul au calme, dire « Les toilettes », puis rester silencieux | Pour une transcription finale fiable, le compte à rebours de 3 s commence après la question. La prise de parole le suspend. Le guidage démarre une fois. |
| Dire « Je suis en fauteuil, où sont les toilettes ? » | Le guidage est sans marches. « Je voudrais un fauteuil » propose l’aide du personnel. |
| Demander deux lieux puis toucher un choix | Seule la destination sélectionnée est ouverte. |
| Dire « Je fais un malaise » ou « J’ai perdu ma fille » pendant une confirmation | Aide immédiate, carte annulée. La démo ne prévient aucun agent. |
| Laisser le micro dans une ambiance continue, sans demande | Fin du tour au bout de 10 s maximum, sans boucle. Le calcul final peut prendre quelques secondes. En mode personnel, attendre « Micro prêt », puis reparler sans toucher au micro. |
| Masquer Safari, fermer la conversation ou sortir de la zone proche en mains libres | La piste audio est libérée. En veille visible, la caméra reste disponible pour l’approche suivante. |

### Essayer GPT Live

Ouvrir la démo privée en HTTPS et autoriser le micro. En mode personnel, garder la conversation continue. En mains libres, cocher **Transcrire avec GPT Live à proximité** uniquement avec des volontaires informés. Ce mode utilise le son filtré de la zone proche. Les clés API restent sur le serveur.

- Le badge **GPT Live** accompagne le texte reçu du modèle `gpt-live-transcribe`. Le point indique une transcription provisoire. « Vous avez dit » correspond au texte définitif. Un simple état « Realtime ✓ » indique seulement que la session est ouverte.
- Dire « les toilettes… non, la pharmacie ». Le texte doit évoluer, puis la carte doit proposer la pharmacie. Dire « non » ou corriger la demande. Les premiers mots de cette réponse apparaissent sous la proposition, sans effacer la question d’origine. Un fragment de « oui » ne vaut jamais confirmation.
- Vérifier le bouton **Corriger**. Il suspend la voix et transfère le texte dans le champ de saisie. En cas de retour à Whisper, le texte fourni par le serveur privé ne porte pas le badge GPT Live.
- Dans **Diagnostic vocal local** (`?voiceDebug=1`), comparer les compteurs des premiers mots reçus avant et après la fin de parole et le nombre de textes définitifs. Une phrase peut arriver directement sous sa forme définitive. Les compteurs ne mesurent pas la justesse des mots.

Les noms propres de la borne aident à orthographier NourIA, Mohammed V, Royal Air Maroc et ONCF. Ces indications sont retirées pour les confirmations. Les quatre codes de langue indiqués au [modèle de transcription en direct](https://developers.openai.com/api/docs/guides/realtime-transcription/) sont `fr`, `en`, `ar` et `es`. La darija utilise `ar` et `fr` avec une consigne spécifique.

### Démarrage anticipé d’une demande vocale

Le plafond de 10 s limite la prise de son. La présence et le mouvement des lèvres complètent le traitement audio en mains libres. Ils ne permettent ni de lire les mots sur les lèvres, ni de garantir la séparation de deux voix. En mode personnel, fermer volontairement l’aperçu pour essayer le micro sans filtre visuel.

1. La piste du périphérique reste ouverte après autorisation. Le détecteur travaille par trames de 20 ms. Le mode continu ouvre la transmission du signal filtré au début d’une parole locale. Un décalage de 220 ms préserve les premières syllabes. Le canal WebRTC reste connecté entre les tours.
2. La transcription arrive progressivement. Pour un lieu ou une référence complète, le terminal lance un calcul sans effet de bord après 40 ms de stabilité. Seule une phrase finale concordante peut réutiliser ce calcul. Aucun deuxième envoi de fragments PCM vers Whisper pendant cette transcription continue.
3. Pour une intention complète, attendre 280 ms de silence si la voix a été détectée pendant au moins 320 ms et si le signal est revenu au fond ambiant depuis au moins 160 ms. Conserver 320 ms pour une demande plus brève ou un signal ambigu. Après une hésitation, laisser davantage de temps. Un connecteur incomplet laisse 900 ms. Quand GPT Live ou un aperçu Whisper renvoie une salutation seule avant la fin de la capture, la borne attend jusqu’à 1,44 s de silence pour laisser venir la question. Un nouveau mot remplace cet indice. Une confirmation garde son délai habituel. Le débit lent réserve au moins 720 ms et jusqu’à 1 160 ms pour une phrase inachevée. Une reprise de parole invalide l’indice précédent.
4. Après la fin locale, le navigateur coupe le signal sortant puis demande la transcription finale après une marge de 60 ms pour les derniers paquets. La finale doit correspondre à l’identifiant du tour confirmé. Un fragment isolé ne déclenche ni itinéraire ni confirmation. Sans finale au bout de 1,6 s, utiliser si possible le tampon de ce tour sur le serveur privé. Si des mots continuent à arriver pour le tour confirmé, laisser jusqu’à 500 ms après le dernier fragment, sans dépasser 2,2 s depuis la demande de finalisation. Une panne de connexion ne doit jamais être interprétée comme un accord. Quand Whisper reprend une phrase interrompue en mode continu, montrer la proposition et demander un choix explicite.
5. Le passager peut corriger la proposition. La lecture d’une réponse validée et le guidage restent protégés. Après une panne réseau en mode personnel, deux tentatives de reconnexion au maximum sont prévues pendant les pauses. Aucun nouvel essai automatique pour un refus de clé ou un problème de facturation.

### Vérification du secours local

Les dix annonces de test du dépôt couvrent cinq langues, sans bruit ajouté. Sur le banc local, `python benchmarks/voice_languages.py` produit avec Whisper Tiny quatre transcriptions vides sur dix en mode automatique et quatre en langue fixée. Avec `--model local/modeles/ggml-base-q5_1.bin`, les deux annonces en darija restent sans texte dans chaque mode. La présence de texte ne garantit pas sa justesse. Garder le clavier et les boutons de confirmation disponibles. Les mesures ne portent ni sur des passagers ni sur OpenAI Realtime.

### Contrôler sur téléphone

Ouvrir la démo interactive privée avec le paramètre `?voiceDebug=1` puis déplier **Diagnostic vocal local**. Les valeurs restent en mémoire dans la page. Le panneau affiche le filtre réellement observé, les replis, les décisions et les durées des 50 dernières mesures par indicateur. Il ne reçoit aucun son, texte, identifiant ou image. Le délai « fin détectée » démarre après la pause acoustique. L’événement de lecture Realtime ne mesure pas la latence physique du haut-parleur. Recharger la page pour effacer les mesures.

### Mesures reproductibles

Pour GPT Live, lancer `node benchmarks/voice.mjs a036105`. Sur 480 ms de voix synthétique avec un indice complet 160 ms avant la fin du son, la pause avant fermeture passe de 640 à 280 ms. Elle reste à 640 ms si le fond est ambigu et à 400 ms quand la parole se prolonge de 500 ms après l’indice. Le banc simule les probabilités de voix et les mots reçus. Il ne mesure ni OpenAI ni la latence réseau.

Les tests `python -B tests/browser_stream_voice.py` et `python -B tests/browser_stream_voice.py webkit` simulent le canal fournisseur avec de vrais graphes Web Audio. Ils couvrent les doublons, les corrections, le texte avant confirmation du tour, une finale retardée, le repli privé et la protection du guidage.

#### Mesures antérieures

Exécuter `node benchmarks/voice.mjs ff89016` à la racine du dépôt. Le banc rejoue les mêmes trames synthétiques de 20 ms à 48 kHz. Pour les aperçus, il mesure le temps depuis le début de la parole jusqu’au premier extrait que le serveur peut traiter. Pour la clôture, il mesure la pause après la dernière trame de voix. Le banc simule la compréhension en injectant l’indice « complet » ou « inachevé » à la fin d’une seconde de parole.

| Mesure locale | `ff89016` | Après modification |
| --- | ---: | ---: |
| Premier aperçu PCM exploitable en mode Auto, sur 1,8 s de parole | 1 340 ms | 760 ms |
| Aperçus Auto trop courts sur ce même essai | 1 | 0 |
| Premier aperçu PCM en langue fixée | 560 ms | 560 ms |
| Silence après une intention complète | 320 ms | 280 ms |
| Silence sans indice de compréhension, détection neuronale simulée | 480 ms | 400 ms |
| Silence sur un fragment inachevé | 900 ms | 900 ms |
| Fin de phrase sur fond constant ou ventilation forte, détection par niveau | 500 ms | 400 ms |
| Fin de phrase après une hésitation de 240 ms, détection par niveau | 560 ms | 560 ms |

Ces durées ne prédisent ni le délai complet de réponse ni la précision des mots sur iPhone. Exécuter `python tests/browser_stream_voice.py` et `python tests/browser_stream_voice.py webkit` pour contrôler les événements désordonnés, le refus oral, le guidage et le maintien des pistes. Le fournisseur est simulé.

En repli local, la première occasion d’envoyer un aperçu arrive à 540 ms de voix estimée. En mode Auto, le navigateur attend aussi une seconde de PCM, dont 320 ms de prélecture. Il peut ainsi envoyer le premier extrait exploitable dès que cette seconde est disponible, sans attendre le créneau suivant à 1 320 ms. Une demande très courte part directement en transcription finale. Une phrase qui se termine par un connecteur comme « la salle de prière ou la… » exige un accord explicite.

Après au moins 600 ms de voix et un retour net au fond ambiant, la pause peut descendre à 400 ms même sans indice de compréhension. La détection neuronale doit alors estimer la probabilité de parole sous 0,20 pendant au moins 160 ms. Avec la détection par niveau, le signal doit rester sous le seuil de calme pendant la même durée. Le débit lent, les hésitations et les confirmations conservent leurs délais. Vérifier ces cas et la reprise avant une correction avec `node tests/microphone.test.mjs`.

Les tests `exercise_early` dans `tests/browser_interactive.py` et `tests/browser_webkit.py` chronomètrent la proposition depuis un fragment simulé. `exercise_noisy` injecte un son continu et des résultats de transcription contrôlés pour vérifier que la correction finale est prise en compte. Ces mesures ne comprennent pas la latence réelle du fournisseur de transcription.

Mesures antérieures à l’ajout du filtre et du délai de confirmation de 440 ms, au format mobile, en millisecondes. Le premier cas mesure le temps jusqu’au constat du texte par Playwright. Pour les trois suivants, un observateur dans la page mesure le moment où la carte devient visible. Les variations d’ordonnancement du navigateur et de la machine empêchent de déduire une latence garantie.

| Scénario simulé | Chromium | WebKit |
| --- | ---: | ---: |
| « Mon toilette » après le premier fragment | 512 | 324 |
| Bagages après le fragment qui complète la phrase | 219 | 572 |
| Nouvelle demande claire après un refus | 799 | 764 |
| Gare après le dernier fragment reçu une fois le son coupé | 220 | 291 |
| Coupure en l’absence de toute demande comprise | 10 082 | 9 956 |

Avant cette modification, sur le même banc Chromium, les cas bagages et gare restaient sans proposition à 1 300 ms en l’absence du texte final. Le cas « Mon toilette » était déjà traité en cours de phrase. Les temps comptés depuis un fragment ne mesurent ni le délai du premier mot jusqu’à la transcription ni le démarrage du haut-parleur.

Le scénario automatisé de fin de guidage se lance avec `python -B tests/browser_route_finish.py`. Il décode les images QR, vérifie les annonces et contrôle les annulations. `tests/browser_interactive.py` vérifie aussi que l’acquisition des deux pistes reste unique, y compris après le retour automatique.

## Avatar et voix

**Phrases d’attente.** Entre la fin d’une demande et la réponse, NourIA dit une courte phrase ([liste](../apps/terminal/waiting.js)) dans la même voix en ligne, ou dans la voix de l’appareil en secours. Règles :

- Avant de connaître la demande, la phrase reste neutre (« Oui, je regarde. »). « Avec plaisir ! » vient après le oui, au début du trajet.
- Aucune phrase si aucun mot n’a été entendu, si la bouche est restée immobile, pendant un oui ou un non, ou si les mots évoquent une situation grave (perte, urgence, santé).
- La borne mesure son délai réel. Sous 0,8 s elle ne dit rien, sous 1,6 s elle choisit une phrase d’environ une seconde, au-delà une phrase plus longue.
- La réponse attend la fin de la phrase. Si elle est prête avant que la phrase ne commence, la phrase est abandonnée.

Mesure avec un fournisseur simulé, transcription en 1,5 s : premier son après 0,7 à 1,2 s au lieu de 2,3 à 2,6 s. La réponse utile arrive environ 0,6 s plus tard qu’avant.

Le portrait de NourIA utilise les poses existantes, avec clignements, sourire, gestes et mouvement des lèvres piloté par le niveau de la sortie WebRTC. Il ne suit jamais l'amplitude du micro du voyageur. Le guide de marche utilise 160 poses d’un modèle 3D stylisé en tenue verte et dorée. Régénération hors ligne avec `python -B tools/guidage/build_walker.py` puis `python -B -m unittest discover -s tests -p 'test_walker.py'`.

Pour passer à la vidéo photoréaliste, tester [LiveAvatar en mode LITE](https://docs.liveavatar.com/) avec la piste audio de réponse de NourIA et un avatar autorisé. [LiveKit](https://docs.livekit.io/agents/models/avatar/) documente la synchronisation des pistes audio et vidéo. Mesurer le délai jusqu’à la première image, la synchronisation des lèvres et l’arrêt sur interruption sur un iPhone réel. Ne jamais jouer les deux pistes audio en même temps. Conserver le portrait local si la vidéo décroche. Aucun de ces fournisseurs vidéo n’est activé. Vérifier les droits, les coûts et les transferts de données avant toute activation. [Azure Speech Avatar](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/text-to-speech-avatar/real-time-synthesis-avatar) propose une autre voie avec synthèse à partir du texte, qui demanderait de revalider la continuité du timbre.

[OpenAI Realtime](https://developers.openai.com/api/docs/guides/realtime-conversations/) recommande Marin ou Cedar pour la qualité et fige le timbre après la première réponse audio. La perception de chaleur, l’accent et la prononciation des lieux doivent être évalués à l’écoute.

## Distinguer les modes audio

- **Realtime ✓** confirme que le canal a reçu l’événement de création de session. Vérifier ensuite une transcription, une réponse audible et la reprise de l’écoute une fois celle-ci terminée. Le modèle vocal est `gpt-realtime-2.1`, voix Marin par défaut, associé à `gpt-live-transcribe`. Les réponses sociales utilisent les formulations autorisées. Les décisions de trajet et d’aide sont prises par le routeur de NourIA.
- **Whisper** utilise le serveur privé. Une partie du son peut aussi être traitée par ce serveur pendant la connexion et pour les aperçus. En mains libres, le filtre audiovisuel décide quand transmettre le son. Deux voix simultanées peuvent rester mélangées. Le mode mains libres demande une option explicite pour ouvrir Realtime en zone proche. Ne pas la cocher en présence de personnes non informées.
- **Diagnostic après authentification**. Lire `voice_check` sur `/v2/status` ou le message `RIHLA OpenAI` du démarrage dans Render. Le contrôle de modèle et l’ouverture de session sont deux opérations distinctes. Une réponse à `/health` prouve uniquement que le service HTTP fonctionne.

| Indication | Point à vérifier |
| --- | --- |
| `missing`, `disabled` ou `pending` | Variable `OPENAI_API_KEY` du bon service, limite serveur supérieure à zéro ou démarrage en cours. |
| `model_visible` | Le serveur peut lire le descriptif du modèle. Tester une session complète. |
| `VOICE_KEY` | Clé refusée. Vérifier le projet, la validité de la clé et le redéploiement. |
| `VOICE_ACCESS` | Vérifier les permissions du projet et l’accès au modèle concerné. |
| `VOICE_BUSY` | Borne occupée ou limite locale atteinte. |
| `VOICE_BILLING` | Vérifier la facturation, les crédits et le plafond de dépenses de l’organisation API associée à la clé. |
| `VOICE_RATE` | Limite de débit OpenAI atteinte. Attendre puis toucher **Réessayer Realtime**. |
| `VOICE_QUOTA` | Réponse 429 sans motif identifié. Vérifier les deux points précédents. |
| `VOICE_NETWORK`, `VOICE_CONFIG` | Vérifier la connectivité WebRTC et le relais de session. La valeur de la clé reste sur le serveur. |

Les barres suivent le niveau après filtrage. Elles restent donc plates si la bouche ne bouge pas, sauf si un masque est détecté. En mode personnel sans filtre vidéo, « Aucun son reçu » indique environ trois secondes de trames quasi nulles. Parler et regarder les barres avant de conclure à une panne. Si elles restent plates, vérifier le périphérique audio actif, les autorisations et le retour au premier plan de Safari. « Transcription de secours » indique le traitement par Whisper. Le bouton **Réessayer Realtime** permet de rouvrir le canal quand aucune demande ni confirmation n’est en cours.

## Comparaison avec `a184de0`

`node benchmarks/voice.mjs a184de0` rejoue des niveaux constants par blocs de 20 ms. Sur fond bruyant, la fin de parole passe de 620 à 400 ms. Dans le calme, la pause reste de 320 ms. Une entrée à 0,0025 RMS après silence est détectée en 80 ms, contre aucune détection auparavant.

Sur un autre essai local, les 12 extraits de démonstration ramenés à 0,002 RMS ont tous déclenché le détecteur, contre aucun auparavant. À 0,08 RMS de voix et 0,055 RMS de bruit, deux extraits sur douze restent manqués. Ces chiffres mesurent la détection de parole uniquement. Un changement soudain du niveau sonore peut encore provoquer une fausse détection.

En WebKit mobile simulé, après un refus OpenAI simulé, Whisper Tiny a transcrit « les toilettes » puis « La salle de prière. » sur deux extraits, le second avec un fond d’aéroport. L’écran de confirmation a suivi la détection de la voix après environ 1,8 s et 3,4 s, durée de parole comprise. Une seule acquisition micro et caméra a servi aux deux essais, avec retour à l’accueil entre les deux. Ces mesures locales ne prédisent pas les délais sur Render, en 4G ou sur un iPhone physique.

## Mesures de développement antérieures

Référence Git `586885a`. Même machine Linux. Les extraits sont issus de la narration et de l’ambiance d’aéroport du film de démonstration. Aucun enregistrement de passager. Les résultats servent à la mise au point et ne valent pas validation sur site.

| Indicateur | Avant | Après |
| --- | ---: | ---: |
| Limite de capture par tour | PCM 14 s, pas de plafond WebRTC local | 10 s dans les deux modes |
| Début et fin détectés dans la fenêtre du test | 3/18 | 16/18 |
| Ventilation forte constante, puis parole | Départ avant la voix, fin absente | Départ en 80 ms, fin après 620 ms |
| Reconnaissance de l’intention toilettes ou prière sur deux extraits et quatre niveaux, avec le routeur | 2/8 | 8/8 |
| Décodage Whisper Tiny, médiane locale | 494 ms | 599 ms |
| Décodage Whisper Tiny, 95ᵉ centile | 1 131 ms | 1 127 ms |

Le test de détection utilise six extraits de 1,15 à 2,41 s et trois fonds sonores. La voix a un niveau RMS de 0,083 et l’ambiance de 0,012, 0,032 ou 0,055. La première seconde contient uniquement le fond. Sur des paquets de 20 ms, le début est accepté entre 0,98 et 1,55 s, la fin entre 180 ms avant et 1,55 s après la fin de l’extrait. Les deux échecs sont des coupures précoces au niveau le plus bruyant. Aucune détection sur 33 fenêtres de bruit seul de 5 s, décalées d’une seconde, issues du même fond. Ces fenêtres se chevauchent.

Le test Whisper sépare le décodage de la détection. Il rejoue les six extraits déjà découpés à 16 kHz avec 200 ms avant et 160 ms après la parole, avec chacun des trois fonds et sans bruit ajouté. Deux passages en alternant l’ordre, modèle Tiny quantifié chargé sur un seul fil, soit 48 décodages par version. Le coût médian augmente pour mieux reconnaître les demandes brèves. Le routeur corrige notamment « l’étoilette ». Le texte brut reste imparfait, en particulier sur Dakar et les escaliers. La mesure de deux lieux ne donne pas le taux de reconnaissance global.

Lors du banc historique sur Chromium au format 390 × 844, une interruption a pris environ 450 ms. La version actuelle ignore les interruptions vocales pendant une réponse validée. Sans événement de fin du serveur, le test a observé la coupure WebRTC entre 9,98 et 10,08 s. Le serveur vocal est simulé dans ces parcours. Les mesures excluent la latence OpenAI réelle et le réveil de Render.

Pour rejouer les contrôles déterministes depuis la racine du dépôt, avec les dépendances de développement, Chromium et FFmpeg disponibles, utiliser les commandes suivantes.

```sh
node benchmarks/voice.mjs 586885a
node tests/microphone.test.mjs
python -B -m unittest discover -s tests -p 'test_*.py'
python -B tests/browser_camera.py
python -B tests/browser_interactive.py
python -B tests/browser_directions.py
python -B tests/browser_passenger.py
```

### Contrôle WebKit

Sur WebKit sous Linux, le lecteur vidéo de proximité pouvait rester bloqué sans première image malgré une piste caméra active. Le lecteur reste désormais attaché à la page pendant la veille et disparaît à l’arrêt. Le test de régression Chromium contrôle sa présence, ses dimensions et sa suppression.

Le test WebKit complémentaire utilise un écran de 390 × 844, la synthèse vocale simulée, des pistes de test et un serveur local. Il vérifie le filtre audiovisuel avec le profil du téléphone, le retour en solo, la correction, le guidage, les changements de distance, le refus de clé, le quota et la durée maximale. Il ne mesure ni la captation physique d’un iPhone ni la disponibilité réelle du fournisseur. Avec les dépendances système de Playwright, exécuter les commandes suivantes depuis la racine du dépôt.

```sh
python -m playwright install webkit
python -B tests/browser_webkit.py
```

Les pistes de montage utilisées pour les essais de bruit restent hors du dépôt.

## Conditions proposées avant un pilote public

1. **Acoustique**. Tester à 1 m et 1,5 m avec annonces et conversations concurrentes. Pour privilégier la personne en face, utiliser un réseau de micros directionnels avec formation de faisceau et annulation d’écho, orienté vers la zone d’approche. Le navigateur seul ne garantit aucune séparation de locuteurs.
2. **Mesure terrain**. En français et en darija au minimum, compter les demandes correctement guidées au premier essai, les faux départs par heure, les refus respectés et la latence de fin de phrase à première réponse audible. Proposer comme cibles de pilote au moins 95 % de bons trajets sur les lieux prioritaires, zéro départ après refus et moins de 2 s au 95ᵉ centile sur réseau nominal. À convenir avec l’exploitant.
3. **Exploitation**. Hébergement toujours actif, supervision sans verbatims, plafond de dépenses, reprise hors ligne, itinéraires et accès PMR validés sur site, données de vol officielles et relais humain effectivement testé. Une borne de démonstration ne remplace pas le dispositif de secours.
4. **Vie privée et accessibilité**. Faire valider la base légale et les formalités CNDP au titre de la loi marocaine 09-08, les transferts internationaux, les durées et les informations affichées avant collecte. Éviter toute identification et analyse de profil inutile. Prévoir le parcours sans caméra et sans voix, tester avec des usagers concernés, viser WCAG 2.2 AA pour l’interface et vérifier la hauteur et l’accessibilité physique de la borne. Ces contrôles ne constituent pas une certification.
