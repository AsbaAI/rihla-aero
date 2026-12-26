# NourIA sur iPhone et borne en aéroport

## Vérifier la prise de parole et les mots compris

La détection locale tient compte des variations de niveau sur plusieurs syllabes faibles et dispose d’une fenêtre plus courte pour une réponse brève. Le moteur Whisper local filtre le bruit stable et les chocs isolés. Pour Realtime, `gpt-4o-transcribe` reçoit du vocabulaire aéroportuaire multilingue. Au moment de confirmer, la consigne privilégie les mots courts, les négations et les corrections. Si le navigateur suspend le flux, vérifier que le silence seul ne valide pas le trajet.

1. Tester sur téléphone avec le profil Realtime par défaut (`near_field`). Si le micro est intégré à une borne et éloigné du voyageur, comparer `RIHLA_MIC_PROFILE=far_field` sur les mêmes phrases et aux mêmes distances. Les seuils de détection Realtime sont respectivement 0,45 et 0,52.
2. Avec des volontaires informés, faire varier les langues, les accents et les distances. Répéter au calme, pendant une annonce et devant des voix concurrentes. Inclure « toilettes », « non, la pharmacie », « oui », des numéros de vol et une demande d’aide. Rejouer chaque fond seul pour vérifier les faux départs.
3. Relever séparément le taux de paroles détectées, les faux départs par minute, le taux d’erreur sur les mots, les destinations correctes, les corrections ignorées et le délai entre fin de parole et reformulation (médiane et 95e centile). Vérifier aussi les refus et les coupures réseau. Ne pas conserver de voix de voyageurs dans les journaux.

Le test `node tests/microphone.test.mjs` porte sur des signaux synthétiques. Il ne mesure pas la précision des mots en aérogare. Le filtrage logiciel ne garantit pas l’isolement d’une voix parmi plusieurs. Prévoir un micro directionnel et un mode tactile dans le hall.

## Voix centrale et bruit latéral

Le mode **Mains libres** combine le [cadrage de proximité](proximite.md) et la détection de parole. Le filtre visuel est actif pour un visage centré avec des voisins clairement latéraux. Quand il est actif, un trajet exige « oui » ou un appui. Deux personnes au centre maintiennent l’entrée fermée. Sur téléphone, conserver le profil par défaut et tester l’isolation vocale du système si elle existe. L’aperçu personnel seul ne déclenche aucune analyse de visage.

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
| Deux voisins parlent pendant que la personne centrée garde la bouche immobile | Ni transcription ni changement de destination. Refaire en contre-jour et avec un passant hors champ. |
| Les trois parlent ensemble en proposant des lieux différents | Contrôler la destination reformulée avant de confirmer. Relever chaque confusion avec et sans le filtre stéréo. |
| Une personne arrive pendant le compte à rebours | Le silence ne déclenche plus le trajet en présence de voisins proches. |
| Dire « stop » et « gare » pendant le tracé, la flèche, le film puis la visite 3D | La présentation continue sans transcription. Rien ne se déclenche à la reprise. Une nouvelle phrase après la fin est traitée. |
| Demander de l’aide pendant une présentation | Utiliser le tactile. L’écoute suspendue ignore aussi les demandes vocales d’urgence. Vérifier la visibilité et l’accessibilité physique de l’aide avant tout pilote. |

Le navigateur peut garder le voyant du micro allumé pendant le guidage. La borne déconnecte la capture du traitement vocal et coupe la piste sortante WebRTC en conservant les autorisations. Une pause tactile ou la fin du média permet la reprise après la voix. La fin de session, la perte de présence et la désactivation des capteurs restent prioritaires. Aucune phrase prononcée pendant le guidage n’est mise en file pour plus tard.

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

**Auto** est actif à l’ouverture. La borne salue brièvement dans la langue affichée avant d’entendre le passager. La première phrase reconnaissable détermine ensuite la langue de l’échange. Le bouton plein indique la langue utilisée. Toucher un nom de langue verrouille ce choix. Retoucher **Auto** relance la détection à la prochaine phrase. Un identifiant comme « RX101 » seul ne suffit pas à reconnaître une langue.

| Essai | Résultat à contrôler |
| --- | --- |
| Dire « Hola, ¿dónde están los baños? » | NourIA répond « ¡Hola, qué gusto recibirte! ¿Los aseos? » et affiche la confirmation en espagnol. |
| Toucher **English**, puis écrire « Où sont les toilettes ? » | Réponse, destination, directions et mémo QR en anglais. |
| Toucher **Auto**, puis dire « عافاك فين كاينة الصيدلية؟ » | Darija et affichage de droite à gauche. Si le son est ambigu, choisir **الدارجة**. |
| Terminer ou quitter durablement la zone de présence en mains libres | La prochaine personne retrouve le mode Auto. |

Le choix reste local à la visite. La détection dépend de la qualité de la transcription. Whisper partage le même code audio pour les deux variétés d’arabe. Une phrase courte ou prononcée dans le bruit peut demander une sélection manuelle.

## Essai de deux minutes

Ouvrir la démo Render privée dans Safari au premier plan. Autoriser le micro et la caméra. Si nécessaire, toucher le bouton de démarrage audio. Faire l’essai avec des volontaires et des données fictives. Une clé OpenAI peut entraîner une facturation. En l’absence de voix, la saisie et les boutons restent utilisables.

| Essai | Résultat à contrôler |
| --- | --- |
| Dire « Mon toilette » pendant l’accueil | La voix s’interrompt. NourIA propose « Les toilettes ? ». Aucun trajet avant la confirmation. |
| Relire **Vous avez dit**, puis toucher **Corriger** | La validation automatique disparaît. Attendre 4 s. Remplacer les toilettes par « Comment me rendre à la porte A03 ? ». Vérifier qu’une seule carte s’ouvre, vers A03. |
| Attendre la fin du film | « Merci ! » après 3 s, QR de l’itinéraire encore 2 s plus tard. Après 10 s sans interaction, la carte disparaît et l’avatar revient en grand. Il souhaite bon voyage dans la langue retenue. Le mode muet affiche le texte seul. Poser une autre question sans redemander les capteurs en mode direct. |
| Répondre « Non » | La première proposition est annulée. La nouvelle écoute dure au plus 10 s. Un nouveau besoin stable peut être reformulé après une pause de vérification plus longue. Une correction qui arrive avant la proposition annule le premier choix. |
| Dire « Pas la pharmacie, plutôt la salle de prière » puis « Oui » | La carte, la direction annoncée et la destination correspondent à la salle de prière. |
| Seul, dire « Les toilettes », puis rester silencieux | Une fois la question terminée, le compte à rebours de 3 s commence. La prise de parole le suspend. Le guidage démarre une fois. |
| Dire « Je suis en fauteuil, où sont les toilettes ? » | Le guidage est sans marches. « Je voudrais un fauteuil » propose l’aide du personnel. |
| Demander deux lieux puis toucher un choix | Seule la destination sélectionnée est ouverte. |
| Dire « Je fais un malaise » ou « J’ai perdu ma fille » pendant une confirmation | Aide immédiate, carte annulée. La démo ne prévient aucun agent. |
| Laisser le micro dans une ambiance continue, sans demande | Fin du tour au bout de 10 s maximum, sans boucle. Le calcul final peut prendre quelques secondes. En mode personnel, attendre « Micro prêt », puis reparler sans toucher au micro. |
| Masquer Safari, fermer la conversation ou sortir de la zone proche en mains libres | La piste audio est libérée. En veille visible, la caméra reste disponible pour l’approche suivante. |

### Démarrage anticipé d’une demande vocale

Les dix secondes plafonnent la capture du tour. Dès qu’un fragment désigne un service, une porte ou un vol, le navigateur prépare une vérification sans engagement avec `/v2/ask` et `preview: true`. Une requête est lancée après 40 ms sans nouvelle révision. Ce délai fait partie de la fenêtre de stabilité. Un autre fragment, la fin de session ou une transcription finale reçue avant la reformulation annule la vérification précédente.

| Situation | Comportement attendu |
| --- | --- |
| « Où récupérer mes bagages ? » sans message de fin du serveur | La borne vérifie le service et propose « Les bagages ? » dès que le texte est stable pendant 180 ms. |
| « Où est la gare ? » reçu après l’arrêt du son | Le texte reste exploitable pendant la transcription finale. La fenêtre de stabilité est de 110 ms. |
| Débit lent ou nouvelle demande après un refus | Laisser respectivement 540 ou 720 ms au passager pour compléter sa phrase. |
| « Les toilettes ou la pharmacie ? », « Pas les toilettes » ou numéro incomplet | Attendre la suite et confier la phrase complète au routeur. |
| Un « oui » ou un « non » commence une réponse | Demander la transcription finale après 420 ms de stabilité, 720 ms en débit lent. Une validation orale exige un résultat final. |
| Le bruit empêche la détection de fin de parole | Deux aperçus PCM successifs identiques et reconnus peuvent clore la capture. La transcription de la fin de la phrase a priorité. |
| Aucun besoin fiable | Conserver le délai maximal de 10 s pour la capture. Les temps de calcul et de transport s’y ajoutent. |

Le premier aperçu PCM est possible vers 0,92 s de parole, contre 1,36 s auparavant. Une reprise de parole peut invalider un extrait devenu obsolète. La reformulation ouvre la confirmation. Le départ du trajet reste conditionné au choix tactile, au « oui » final ou à trois secondes de silence avec un flux actif. La lecture de billet conserve sa validation explicite.

Les tests `exercise_early` dans `tests/browser_interactive.py` et `tests/browser_webkit.py` chronomètrent la proposition depuis un fragment simulé. `exercise_noisy` injecte un son continu et des résultats de transcription contrôlés pour vérifier que la correction finale est prise en compte. Ces mesures ne comprennent pas la latence réelle du fournisseur de transcription.

Mesures d’une exécution locale au format mobile, en millisecondes. Le premier cas mesure le temps jusqu’au constat du texte par Playwright. Pour les trois suivants, un observateur dans la page mesure le moment où la carte devient visible. Les variations d’ordonnancement du navigateur et de la machine empêchent de déduire une latence garantie.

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

Le portrait de NourIA utilise les poses existantes, avec clignements, sourire, gestes et mouvement des lèvres piloté par le niveau de la sortie WebRTC. Il ne suit jamais l'amplitude du micro du voyageur. Le guide de marche utilise 160 poses d’un modèle 3D stylisé en tenue verte et dorée. Régénération hors ligne avec `python -B tools/guidage/build_walker.py` puis `python -B -m unittest discover -s tests -p 'test_walker.py'`.

Pour passer à la vidéo photoréaliste, tester [LiveAvatar en mode LITE](https://docs.liveavatar.com/) avec la piste audio de réponse de NourIA et un avatar autorisé. [LiveKit](https://docs.livekit.io/agents/models/avatar/) documente la synchronisation des pistes audio et vidéo. Mesurer le délai jusqu’à la première image, la synchronisation des lèvres et l’arrêt sur interruption sur un iPhone réel. Ne jamais jouer les deux pistes audio en même temps. Conserver le portrait local si la vidéo décroche. Aucun de ces fournisseurs vidéo n’est activé. Vérifier les droits, les coûts et les transferts de données avant toute activation. [Azure Speech Avatar](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/text-to-speech-avatar/real-time-synthesis-avatar) propose une autre voie avec synthèse à partir du texte, qui demanderait de revalider la continuité du timbre.

[OpenAI Realtime](https://developers.openai.com/api/docs/guides/realtime-conversations/) recommande Marin ou Cedar pour la qualité et fige le timbre après la première réponse audio. La perception de chaleur, l’accent et la prononciation des lieux doivent être évalués à l’écoute.

## Distinguer les modes audio

- **Realtime ✓** confirme que le canal a reçu l’événement de création de session. Vérifier ensuite une transcription, une réponse audible et une interruption. Le modèle vocal est `gpt-realtime`, voix Marin par défaut, associé à `gpt-4o-transcribe`. La conversation générale peut produire du texte libre. Les décisions de trajet et d’aide sont prises par le routeur de NourIA.
- **Whisper** utilise le serveur privé. Une partie du son peut aussi être traitée par ce serveur pendant la connexion et pour les aperçus. La caméra ne participe pas à la séparation des voix. Le mode mains libres demande une option explicite pour ouvrir Realtime en zone proche. Ne pas la cocher en présence de personnes non informées.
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

En mode personnel, les barres suivent les niveaux reçus par le navigateur. « Aucun son reçu » indique environ trois secondes de trames quasi nulles. Parler et regarder les barres avant de conclure à une panne. Si elles restent plates, vérifier le périphérique audio actif, les autorisations et le retour au premier plan de Safari. « Transcription de secours » indique le traitement par Whisper. Le bouton **Réessayer Realtime** permet de rouvrir le canal quand aucune demande ni confirmation n’est en cours.

## Comparaison avec `a184de0`

`node benchmarks/voice.mjs a184de0` rejoue des niveaux constants par blocs de 20 ms. Sur fond bruyant, la fin de parole passe de 620 à 500 ms. Dans le calme, la pause reste de 320 ms. Une entrée à 0,0025 RMS après silence est détectée en 80 ms, contre aucune détection auparavant.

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

Dans Chromium au format 390 × 844, une interruption a pris environ 450 ms. Sans événement de fin du serveur, le test a observé la coupure WebRTC entre 9,98 et 10,08 s. Le serveur vocal est simulé dans ces parcours. Les mesures excluent la latence OpenAI réelle et le réveil de Render.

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

Le test WebKit complémentaire utilise un écran de 390 × 844, la synthèse vocale simulée, des pistes de test et un serveur local. Il vérifie la correction, le guidage, les changements de distance, le refus de clé, le quota et la durée maximale. Il ne mesure ni la captation physique d’un iPhone ni la disponibilité réelle du fournisseur. Avec les dépendances système de Playwright, exécuter les commandes suivantes depuis la racine du dépôt.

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
