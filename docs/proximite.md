# Accueil automatique et étalonnage de la caméra

La veille est prévue pour une borne fixe ou un téléphone posé face au voyageur. Ouvrir la [démo interactive](demo-interactive.md) en HTTPS, choisir **Mains libres**, lire les conditions et autoriser les capteurs. Un navigateur peut exiger une action sur l’écran à la première utilisation. La caméra reste active au départ du visiteur tant que la veille est autorisée et que la page reste visible. L’écoute automatique s’arrête dès que le visage disparaît ou sort de la zone de conversation.

| Distance estimée depuis l’objectif | Zone | Réaction recherchée |
| --- | --- | --- |
| Aucun visage retenu ou au-delà de 3 m | `away` | Veille silencieuse, micro coupé |
| Plus de 2 m et jusqu’à 3 m | `far` | Signe de la main |
| Plus de 1,5 m et jusqu’à 2 m | `middle` | Redressement et sourire |
| Jusqu’à 1,5 m | `near` | Après deux observations rapprochées, accueil vocal et écoute. Une troisième image peut confirmer les couleurs du maillot |
| Une personne proche au centre et d’autres nettement sur le côté | `focus` | Écoute conditionnée au mouvement local de la bouche centrale. Confirmation explicite du trajet |
| Plusieurs visages proches sans cible claire, à environ 1,75 m ou moins | `group` | Micro automatique coupé, invitation à se placer seul au centre, commandes tactiles disponibles |

À la limite proche, deux images consécutives dans la zone intermédiaire confirment le recul. Une absence, une image périmée ou un éloignement jusqu’à la zone lointaine coupent immédiatement l’écoute. Les seuils sont des repères. Une caméra monoculaire évalue la distance à partir de la taille apparente du visage. Le zoom, le champ de vision, la morphologie et l’éclairage peuvent décaler l’activation. Un reflet ou une photo peuvent entraîner une détection erronée. Après une scène ambiguë, trois observations proches consécutives sont nécessaires pour réactiver la conversation. Une personne nettement au centre peut être accompagnée de voisins sur les côtés. Deux observations en solitaire retirent le filtre visuel. Un accompagnant de profil, masqué ou hors champ peut échapper à la détection. La caméra ne déduit ni âge, ni handicap, ni lien familial. Aucun contrôle d’identité ou de présence réelle n’est effectué. Pour les essais, cadrer des volontaires et garder la commande d’arrêt accessible.

## Sélection de la personne devant l’écran

En **Mains libres**, la borne accepte un visage seul de face dans les 46 % centraux de la vignette. Si plusieurs personnes sont proches, la cible doit se situer dans les 22 % centraux et à environ 1,5 m au plus. Chaque voisin doit être décalé du centre d’au moins 24 % de la largeur du cadre. Un visage latéral de plus de 110 % de la largeur du visage central rend la sélection ambiguë. Ces seuils portent sur le cadrage, sans estimation d’identité.

En mode `focus`, le navigateur compare deux vues successives du visage de 40 × 40 pixels. Il cherche un mouvement autour de la bouche, distinct de celui des joues et des variations de lumière. Il conserve seulement la dernière vue réduite en mémoire entre deux mesures. Sans image fraîche pendant environ 360 ms, il efface cette vue. Aucun nouveau flux caméra n’est envoyé. La zone suivie est recalée sur les réponses de proximité. Un bref mouvement peut suffire, par exemple un sourire. Un masque, un mouvement de tête, une bouche peu visible ou une lumière insuffisante peuvent bloquer une vraie demande. Le clavier et le tactile restent disponibles.

La piste filtrée alimente la transcription locale et Realtime. Un retard de 160 ms en présence de voisins permet de récupérer le début des mots. Le passage du son est autorisé pendant 460 ms après chaque indice de mouvement. Les voix simultanées peuvent encore se mélanger, surtout sur téléphone. Voir la [recette acoustique](recette-voix.md#voix-centrale-et-bruit-latéral).

## Régler une borne fixe

1. Choisir l’orientation, la hauteur et l’objectif définitifs. Placer des repères à 3 m, 2 m, 1,5 m et 1 m. Vérifier le cadrage avec des volontaires debout et assis.
2. S’approcher de face, s’arrêter deux secondes à chaque repère, puis reculer. Répéter par pas de 10 cm près de la limite et relever la distance d’ouverture du micro sur plusieurs essais. Le réglage d’origine est `RIHLA_FACE_WIDTH_AT_1M=0.20`, soit une largeur de visage d’environ 20 % de la vignette centrale à 1 m.
3. Pour corriger un décalage systématique, multiplier la valeur actuelle par la distance de déclenchement observée divisée par 1,5. Si le micro s’ouvre à 1,8 m, essayer `0.20 × 1.8 / 1.5 = 0.24`. Le réglage accepte un point décimal et des valeurs de `0.08` à `0.50`. Dans Render, modifier la variable du service privé sous **Environment**, enregistrer et redéployer. En local, exporter la variable avant le démarrage. Ce réglage s’applique à toutes les caméras du service.
4. Refaire les quatre passages et vérifier le départ. Couvrir l’objectif, masquer l’onglet et couper le réseau pendant la veille. Contrôler l’arrêt du micro, y compris sur l’indicateur du navigateur. Si la confidentialité dépend d’une frontière physique précise, prévoir un capteur de profondeur et une validation sur site.

## Traitement et disponibilité

Le navigateur cadre un carré centré sur la vidéo, de côté égal à la moitié de la plus grande dimension du flux, puis l’envoie comme vignette JPEG de 448 × 448 pixels sur la même origine. Il traite une image à la fois, avec un intervalle nominal de 520 ms entre deux captures. La veille utilise donc le réseau en continu, y compris pendant les périodes sans visiteur. Arrêter la veille en fin de test sur mobile ou sur Render Free.

Le profil interactif accepte `POST /v2/vision/proximity` avec `X-Rihla: 1` et une vignette de 128 Kio au plus. Sur Render, l’accès exige aussi l’authentification du service privé. Cette route ne crée ni ne prolonge une session voyageur. Elle utilise OpenCV et YuNet pour estimer la largeur du plus grand visage de face dans la zone centrale. Elle renvoie la zone et, pour `focus` uniquement, le rectangle de cadrage `frame` (gauche, haut, largeur, hauteur en proportion de la vignette) avec `side` à `null`. Le test facultatif des [couleurs des maillots](gestes-et-maillots.md) ajoute, par exemple, `?kits=MA%2CES` à la même requête. La réponse comporte aussi `side` (`team`, `opponent` ou `null`). Il faut deux codes distincts du catalogue. La comparaison est désactivée si plusieurs visages sont détectés. Les images et les coordonnées restent temporaires en mémoire. Aucune écriture sur disque. Le comptage YOLO et la lecture de billets sont indépendants de ce traitement.

Une mesure devient périmée 1,6 s après la capture. En l’absence de réponse fraîche, l’interface quitte la zone de conversation. Une image reçue hors délai ne peut donc pas relancer le micro. L’onglet masqué et le départ de la page coupent la caméra. Un réseau lent ou la charge du serveur peuvent interrompre la conversation. Les délais sont à vérifier sur l’appareil cible.

Le [script de préparation Render](../preparer_render.py) récupère et vérifie YuNet au moment de la compilation. En local, lancer `python preparer_visage.py` pour ajouter le modèle optionnel, puis vérifier `proximity` sur `/v2/status`. Les contrôles [du serveur](../tests/test_proximity.py) et [du navigateur](../tests/browser_camera.py) couvrent les seuils simulés, le refus de permission, les images retardées et l’arrêt. Ils ne valident pas les distances sur une borne physique.
