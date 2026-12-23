# Maillots et choix par geste

Deux fonctions locales utilisent la caméra frontale de la borne. Elles demandent une autorisation à chaque essai, y compris si le navigateur a déjà accordé l’accès au périphérique. Elles n’activent pas le micro. Elles s’arrêtent après un choix, à l’annulation ou au plus tard après 15 secondes. Le traitement des images a lieu dans le navigateur. Le lecteur de billets a son propre circuit de traitement sur le serveur local.

## Ticket de match

1. Dans **Événements**, publier un match avec deux couleurs principales bien distinctes. Activer **Proposer de montrer son maillot** et la vision. Télécharger le QR d’essai.
2. Présenter au scanner le ticket du match publié, sans scanner de carte d’embarquement. En mode lecteur USB, présenter le code `RIHLA:MATCH:<identifiant>`. On peut également ouvrir **Match du jour**.
3. Rihla salue les supporters. Pour essayer la détection, choisir **Autoriser la caméra pour mon maillot** et cadrer le tissu dans le rectangle central. La borne compare automatiquement les couleurs. L’équipe proposée et les encouragements s’affichent ensemble.
4. Le voyageur peut immédiatement corriger en touchant l’autre équipe ou **Sans préférence**. Si la caméra est refusée ou la couleur ambiguë, la réponse reste neutre et le choix manuel est disponible.
5. Quand l’opérateur modifie le score ou la phase, la réponse est mise à jour. Changer de rencontre ferme le dialogue. Le choix de l’équipe expire à la fermeture de ce dialogue.

La mesure porte sur les 40 % centraux en largeur et hauteur de l’aperçu. Au moins 72 % des pixels échantillonnés doivent être suffisamment proches d’une couleur et suffisamment éloignés de l’autre. Le résultat doit se maintenir sur au moins cinq images pendant environ une seconde. Les couleurs proches, l’éclairage, les rayures ou un fond uni peuvent fausser le résultat. Cette fonction ne reconnaît ni les écussons ni les personnes et ne prouve aucune préférence sportive. Les codes d’essai ne donnent pas accès à un stade.

## Choisir sans toucher l’écran après autorisation

1. Ouvrir **Gestes** lorsque la borne propose des choix. Autoriser la caméra ou toucher directement un choix.
2. Garder les mains baissées le temps de la préparation du cadrage, puis lever une main dans la zone affichant le choix voulu. L’aperçu fonctionne en miroir.
3. Maintenir la main dans une seule zone pendant environ une seconde. La barre indique la progression. Retirer la main avant la fin pour interrompre le geste. L’autre zone et le centre doivent rester stables.

Le navigateur compare une image de référence temporaire à des images de 72 × 40 pixels. Tout objet en mouvement peut faire évoluer la mesure. Le prototype ne classe ni la forme des mains ni les mouvements de tête. Il faut limiter les actions proposées à des choix réversibles, comme la consultation d’un service. Les paiements, demandes d’aide, autorisations et confirmations de document doivent rester explicites.

## Tests

Exécuter `python -B tests/browser_match.py` puis `python -B tests/browser_gestures.py` avec les dépendances de développement et Chromium. La variable `RIHLA_BROWSER` permet de choisir l’exécutable. Les scripts vérifient les décisions avec des images synthétiques, les cas ambigus, les corrections, le refus et la restitution du périphérique. Vérifier la position de la caméra, les distances, le contraste des maillots et les faux positifs en situation réelle avant un pilote.
