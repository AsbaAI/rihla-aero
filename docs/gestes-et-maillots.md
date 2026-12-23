# Maillots et choix par geste

La borne peut saluer les couleurs d’une équipe pendant l’accueil. Le dialogue **Match du jour** affiche les équipes et le score, même sans caméra. Le lecteur de tickets et le choix par geste fonctionnent séparément.

## Match et couleurs à l’accueil

1. Dans **Événements**, publier un match avec deux couleurs vives bien distinctes. Pour activer la suggestion, cocher **Saluer les couleurs des équipes à l’accueil**. Activer l’analyse vidéo, préparer le modèle de frontalité avec `--accueil` et associer à la bonne borne une caméra d’accueil USB ou RTSP. Un clip enregistré ne déclenche pas cette fonction.
2. À l’approche, Rihla salue le passager. Si les couleurs du buste correspondent nettement à une équipe, un encouragement apparaît automatiquement. Le passager n’a aucune action supplémentaire à effectuer. Une couleur ambiguë, une caméra indisponible ou plusieurs visages donnent un accueil neutre.
3. Ouvrir **Match du jour** ou présenter au scanner le QR d’essai du match publié. En mode lecteur USB, utiliser le code `RIHLA:MATCH:<identifiant>`. Le scanner identifie la rencontre. Ce code de démonstration ne donne aucun droit d’entrée au stade.
4. Le voyageur peut corriger la suggestion en touchant une équipe ou **Sans préférence**. Sa correction reste prioritaire pendant la session, y compris à la réouverture du dialogue et quand le score change. Une reconfiguration du match ou de la vision peut réinitialiser ce choix. Changer de rencontre ferme la fenêtre. La fin de session efface la suggestion d’accueil.

La caméra d’accueil traite localement les images en mémoire. Le navigateur reçoit l’identifiant du match et le côté suggéré. Le modèle de frontalité attend un visage unique et stable pendant quatre secondes. La comparaison s’effectue sur deux bandes sous le visage. Chacune doit comporter au moins 72 % d’échantillons proches de la même couleur. La suggestion exige au moins trois observations cohérentes sur 0,6 seconde ou plus.

Un essai volontaire peut aussi utiliser **… → Accueil caméra** avec YuNet. Le dialogue informe du traitement si le match est configuré. Le navigateur transmet ses trames au serveur local, puis cesse la capture au salut. La case de reprise de tenue est indépendante de la comparaison sportive.

Le noir, le blanc, le gris et les teintes trop proches ne conviennent pas comme couleurs de référence. Les rayures et les changements d’éclairage peuvent empêcher une détection. Un vêtement ordinaire de même couleur peut déclencher le salut. La fonction ne reconnaît ni les écussons ni les personnes et ne prouve aucune préférence sportive. Avant un pilote, informer les passagers du traitement automatique et valider les conditions d’utilisation avec l’exploitant.

Le choix par geste utilise la caméra du navigateur après accord à chaque essai. Il traite les images localement, sans activer le micro, et s’arrête après un choix, à l’annulation ou au plus tard après 15 secondes. Le lecteur de billets utilise le serveur local.

## Choisir sans toucher l’écran après autorisation

1. Ouvrir **Gestes** lorsque la borne propose des choix. Autoriser la caméra ou toucher directement un choix.
2. Garder les mains baissées le temps de la préparation du cadrage, puis lever une main dans la zone affichant le choix voulu. L’aperçu fonctionne en miroir.
3. Maintenir la main dans une seule zone pendant environ une seconde. La barre indique la progression. Retirer la main avant la fin pour interrompre le geste. L’autre zone et le centre doivent rester stables.

Le navigateur compare une image de référence temporaire à des images de 72 × 40 pixels. Tout objet en mouvement peut faire évoluer la mesure. Le prototype ne classe ni la forme des mains ni les mouvements de tête. Il faut limiter les actions proposées à des choix réversibles, comme la consultation d’un service. Les paiements, demandes d’aide, autorisations et confirmations de document doivent rester explicites.

## Tests

Exécuter `python -B tests/browser_match.py` puis `python -B tests/browser_gestures.py` avec les dépendances de développement et Chromium. La variable `RIHLA_BROWSER` permet de choisir l’exécutable. La recette Match simule le signal d’accueil et vérifie les tickets USB et webcam, les corrections et les changements de score. La recette Gestes simule les mouvements, le refus d’accès et l’arrêt de la caméra. Vérifier la position de la caméra, les distances, le contraste des maillots et les faux positifs en situation réelle avant un pilote.
