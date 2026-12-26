# Maillots et choix par geste

La borne peut saluer les couleurs d’une équipe pendant l’accueil. Le dialogue **Match du jour** affiche les équipes et le score, même sans caméra. Le lecteur de tickets et le choix par geste fonctionnent séparément.

## Essai privé sur téléphone

1. Ouvrir **Mains libres** et cocher **Tester les couleurs de deux maillots sur le serveur privé**. Sélectionner les équipes, par exemple Maroc et Espagne. Le partage audio avec OpenAI est indépendant.
2. Se placer seul face à la caméra en gardant le haut du buste visible dès l’approche. La comparaison réutilise la vignette de proximité. Elle ne transmet aucune image à OpenAI.
3. Trois observations consécutives concordantes au moment de l’accueil permettent de saluer les couleurs dans la langue de la session. Si les deux premières ne concordent pas, NourIA garde l’accueil neutre sans attendre. Vérifier aussi le résultat avec un tee-shirt rouge uni, un buste hors cadre et deux personnes proches.

Le fichier [kits.py](../services/vision/kits.py) contient 32 palettes indicatives de sélections nationales. On compare deux tenues à la fois. Pour le Maroc et l’Espagne, on cherche du rouge accompagné de vert ou de jaune. Le rouge seul ne suffit pas. Si deux tenues sont compatibles, comme certains maillots du Maroc et du Portugal, aucune équipe n’est annoncée. La langue ne dépend jamais du maillot.

## Scènes à contrôler avant une recette sur site

| Observation | Comportement attendu |
| --- | --- |
| Personne seule, centrée, proche et de face | Deux vues proches sont nécessaires pour ouvrir le micro. Un indice de couleur concordant sur les deux premières vues exige une troisième vue pour proposer une équipe. |
| Une personne centrée et un ou deux voisins nettement latéraux | Aucun maillot proposé. Le filtre visuel autorise l’écoute pendant les mouvements de bouche de la personne au centre. |
| Deux personnes proches sans interlocuteur central clair | Le micro se coupe. Le bouton « Vous voyagez ensemble ? » donne accès aux options de trajet. Aucune relation familiale n’est déduite. |
| Retour à un seul interlocuteur après une scène de groupe | Trois vues proches consécutives avant réouverture directe. |
| Visage éloigné à l’arrière-plan | Une personne au premier plan peut parler. La proposition de maillot reste désactivée en présence de plusieurs visages. |
| Détection mal formée ou visage de profil seul | Le micro reste fermé. Le clavier et les commandes tactiles restent disponibles. |
| Source USB ou RTSP, compteur différent de un | Réinitialiser les indices de confort et de maillot. Conserver les compteurs de flux. |

La confiance minimale de 0,85 pour un interlocuteur YuNet est un seuil de décision. Elle ne mesure pas la précision du système. Une photo peut suffire à déclencher la détection. Aucun contrôle de présence physique ni identification individuelle ne découle de ce signal. Valider la distance sur chaque caméra, le contre-jour, les visages à hauteur assise, les couvre-chefs et les groupes avec des volontaires. Mesurer séparément les ouvertures intempestives, les refus injustifiés, les propositions incorrectes et le délai de fermeture. Le confort reste un choix, sans diagnostic médical.

## Match et couleurs à l’accueil

1. Dans **Événements**, choisir une **Palette de maillot** par équipe, adapter les teintes aux tenues du jour puis publier le match. Pour un modèle bicolore, garder **Exiger un second motif** activé. À défaut, choisir deux dominantes vives bien distinctes. Pour activer la suggestion, cocher **Saluer les couleurs des équipes à l’accueil**. Activer l’analyse vidéo, préparer le modèle de frontalité avec `--accueil` et associer à la bonne borne une caméra d’accueil USB ou RTSP. Un clip enregistré ne déclenche pas cette fonction.
2. À l’approche, NourIA salue le passager. Si les couleurs du buste correspondent nettement à une équipe, un encouragement apparaît automatiquement. Le passager n’a aucune action supplémentaire à effectuer. Une couleur ambiguë, une caméra indisponible ou plusieurs visages donnent un accueil neutre.
3. Ouvrir **Match du jour** ou présenter au scanner le QR d’essai du match publié. En mode lecteur USB, utiliser le code `RIHLA:MATCH:<identifiant>`. Le scanner identifie la rencontre. Ce code de démonstration ne donne aucun droit d’entrée au stade.
4. Le voyageur peut corriger la suggestion en touchant une équipe ou **Sans préférence**. Sa correction reste prioritaire pendant la session, y compris à la réouverture du dialogue et quand le score change. Une reconfiguration du match ou de la vision peut réinitialiser ce choix. Changer de rencontre ferme la fenêtre. La fin de session efface la suggestion d’accueil.

La caméra d’accueil traite localement les images en mémoire. Le navigateur reçoit l’identifiant du match et le côté suggéré. Le modèle de frontalité attend un visage unique et stable pendant quatre secondes. La comparaison s’effectue sur deux bandes sous le visage. Avec une référence unie, chacune doit comporter au moins 72 % d’échantillons proches de la même couleur. Avec une référence bicolore, les deux teintes doivent couvrir au moins 78 % de chaque bande, avec une dominante et un détail suffisamment étendu pour écarter les pixels isolés. La suggestion exige au moins trois observations cohérentes sur 0,6 seconde ou plus.

Un essai volontaire peut aussi utiliser **… → Accueil caméra** avec YuNet. Le dialogue informe du traitement si le match est configuré. Le navigateur transmet ses trames au serveur local, puis cesse la capture au salut. La case de reprise de tenue est indépendante de la comparaison sportive.

Éviter le gris et les teintes trop proches. Le noir et le blanc sont pris en charge en comparaison bicolore. Les rayures et les changements d’éclairage peuvent empêcher une détection. Un vêtement ordinaire de même couleur peut déclencher le salut. La fonction ne reconnaît ni les écussons ni les personnes et ne prouve aucune préférence sportive. Avant un pilote, informer les passagers du traitement automatique et valider les conditions d’utilisation avec l’exploitant.

Le choix par geste utilise la caméra du navigateur après accord à chaque essai. Il traite les images localement, sans activer le micro, et s’arrête après un choix, à l’annulation ou au plus tard après 15 secondes. Le lecteur de billets utilise le serveur local.

## Étalonner les couleurs sur une borne fixe

Ce réglage est facultatif. Garder `RIHLA_KIT_WHITE_RGB` vide sur un téléphone ou un serveur qui reçoit des caméras différentes. La correction concerne uniquement les références bicolores. Elle agit sur les deux bandes de tissu en mémoire, sans modifier la détection des visages.

1. Dans l’éclairage définitif, filmer une carte blanche mate placée à hauteur du buste, sans passager. Stabiliser la balance des blancs et l’exposition. Éviter les reflets et les blancs saturés.
2. Relever avec une pipette les valeurs moyennes rouge, verte et bleue dans le centre de la carte. Définir `RIHLA_KIT_WHITE_RGB` avec ces trois entiers séparés par des virgules, sans espace. Par exemple, `239,205,172` correspond au test chaud ci-dessous. Ne pas recopier ces valeurs sans mesure.
3. Redémarrer le service et la capture. Chaque canal doit être compris entre 140 et 250. Le plus fort ne doit pas dépasser 1,5 fois le plus faible. En dehors de ces bornes, la comparaison bicolore s’abstient. Si la lumière change, recommencer la mesure ou supprimer le réglage.

### Essai reproductible sur tissus synthétiques

Exécuter `python -B tests/benchmark_kits.py` à la racine du dépôt. Pour chacune des 32 palettes, une bande de la couleur secondaire est dessinée sur la couleur principale puis comparée aux 31 autres équipes, soit 992 comparaisons par condition. Les images sont compressées en JPEG qualité 76. Le test simule la réponse des canaux de la caméra, avec et sans mesure connue du blanc.

| Lumière simulée | Bons saluts sans correction | Bons saluts après étalonnage | Abstentions après étalonnage | Équipes inversées après étalonnage |
| --- | ---: | ---: | ---: | ---: |
| Neutre | 951 | 951 | 41 | 0 |
| Chaude | 330 | 951 | 41 | 0 |
| Froide | 392 | 951 | 41 | 0 |
| Faible | 362 | 951 | 41 | 0 |

Dans cette exécution locale, les contrôles unis et à bande beige ont obtenu 992 abstentions chacun par éclairage étalonné. Avec des couleurs réelles voisines, il reste possible d’attribuer à tort une équipe à un vêtement ordinaire.

Les références du test servent aussi à créer les tissus. Il s’agit d’un contrôle de cohérence du logiciel. Les résultats ne prédisent pas la précision en aéroport. La caméra, les coupes des maillots, les écussons, les ombres et les mouvements de passagers doivent être évalués séparément.

## Valider avant un événement

Constituer un jeu autorisé par équipe, saison et tenue (domicile, extérieur, troisième). Inclure des vêtements ordinaires, des drapeaux, des maillots similaires, des vestes ouvertes et plusieurs éclairages. Séparer les personnes et les séquences servant au réglage de celles réservées au test. Compter par passage les bons saluts, les mauvaises équipes, les saluts sur des vêtements ordinaires et les abstentions. Rapporter la précision parmi les saluts et le taux d’abstention séparément. Désactiver la suggestion si elle reste ambiguë. Les palettes ne constituent ni une base mondiale de photos ni un détecteur de drapeaux.

## Choisir sans toucher l’écran après autorisation

1. Ouvrir **Gestes** lorsque la borne propose des choix. Autoriser la caméra ou toucher directement un choix.
2. Garder les mains baissées le temps de la préparation du cadrage, puis lever une main dans la zone affichant le choix voulu. L’aperçu fonctionne en miroir.
3. Maintenir la main dans une seule zone pendant environ une seconde. La barre indique la progression. Retirer la main avant la fin pour interrompre le geste. L’autre zone et le centre doivent rester stables.

Le navigateur compare une image de référence temporaire à des images de 72 × 40 pixels. Tout objet en mouvement peut faire évoluer la mesure. Le prototype ne classe ni la forme des mains ni les mouvements de tête. Il faut limiter les actions proposées à des choix réversibles, comme la consultation d’un service. Les paiements, demandes d’aide, autorisations et confirmations de document doivent rester explicites.

## Tests

Exécuter `python -B tests/browser_match.py` puis `python -B tests/browser_gestures.py` avec les dépendances de développement et Chromium. La variable `RIHLA_BROWSER` permet de choisir l’exécutable. La recette Match simule le signal d’accueil et vérifie les tickets USB et webcam, les corrections et les changements de score. La recette Gestes simule les mouvements, le refus d’accès et l’arrêt de la caméra. Vérifier la position de la caméra, les distances, le contraste des maillots et les faux positifs en situation réelle avant un pilote.
