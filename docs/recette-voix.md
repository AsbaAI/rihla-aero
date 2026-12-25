# RIHLA sur iPhone et borne en aéroport

## Essai de deux minutes

Ouvrir la démo Render privée dans Safari au premier plan. Autoriser le micro et la caméra. Si nécessaire, toucher le bouton de démarrage audio. Faire l’essai avec des volontaires et des données fictives. Une clé OpenAI peut entraîner une facturation. En l’absence de voix, la saisie et les boutons restent utilisables.

| Essai | Résultat à contrôler |
| --- | --- |
| Dire « Mon toilette » pendant l’accueil | La voix s’interrompt. Rihla propose « Les toilettes ? ». Aucun trajet avant la confirmation. |
| Relire **Vous avez dit**, puis toucher **Corriger** | La validation automatique disparaît. Attendre 4 s. Remplacer les toilettes par « Comment me rendre à la porte A03 ? ». Vérifier qu’une seule carte s’ouvre, vers A03. |
| Attendre la fin du film | « Merci ! » après 3 s, QR de l’itinéraire encore 2 s plus tard. Après 10 s sans action sur le QR, l’accueil revient sans texte de la personne précédente. Poser une autre question sans redemander les capteurs. |
| Répondre « Non » | La première proposition est annulée. La nouvelle écoute dure au plus 10 s. Les fragments ne l’interrompent plus. |
| Dire « Pas la pharmacie, plutôt la salle de prière » puis « Oui » | La carte, la direction annoncée et la destination correspondent à la salle de prière. |
| Dire « Les toilettes », puis rester silencieux | Une fois la question terminée, le compte à rebours de 3 s commence. La prise de parole le suspend. Le guidage démarre une fois. |
| Dire « Je suis en fauteuil, où sont les toilettes ? » | Le guidage est sans marches. « Je voudrais un fauteuil » propose l’aide du personnel. |
| Demander deux lieux puis toucher un choix | Seule la destination sélectionnée est ouverte. |
| Dire « Je fais un malaise » ou « J’ai perdu ma fille » pendant une confirmation | Aide immédiate, carte annulée. La démo ne prévient aucun agent. |
| Laisser le micro dans une ambiance continue, sans demande | Fin du tour au bout de 10 s maximum, sans boucle. Le calcul final peut prendre quelques secondes. En mode personnel, attendre « Micro prêt », puis reparler sans toucher au micro. |
| Masquer Safari, fermer la conversation ou sortir de la zone proche en mains libres | La piste audio est libérée. En veille visible, la caméra reste disponible pour l’approche suivante. |

Un aperçu suffisamment stable du moteur actif peut déclencher la question avant la transcription finale. Il faut une réponse du catalogue, une destination explicite et aucune ambiguïté détectée. Le premier aperçu PCM peut partir après 1,36 s de parole. La stabilité est vérifiée sur 190 ms, ou 540 ms en débit lent. Un itinéraire ne se lance jamais sur ce seul aperçu. Une lecture de billet conserve sa validation explicite. Les minuteries dépendent du navigateur et s’appliquent à la prise de son, pas à la durée de la réponse.

Le scénario automatisé de fin de guidage se lance avec `python -B tests/browser_route_finish.py`. Il décode les images QR, vérifie les annonces et contrôle les annulations. `tests/browser_interactive.py` vérifie aussi que l’acquisition des deux pistes reste unique, y compris après le retour automatique.

## Distinguer les modes audio

- **Realtime ✓** confirme que le canal a reçu l’événement de création de session. Vérifier ensuite une transcription, une réponse audible et une interruption. Le modèle vocal est `gpt-realtime`, voix Coral, associé à `gpt-4o-transcribe`. La conversation générale peut produire du texte libre. Les décisions de trajet et d’aide sont prises par le routeur de RIHLA.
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
