# NourIA V2 · Essayer la borne et sa console

La démo fonctionne sur un poste avec Python 3.12 et Chromium. Lancer `python3.12 demarrer.py --demo` ou `py -3.12 demarrer.py --demo` sous Windows. Le premier lancement installe les dépendances. Ouvrir [B01](http://127.0.0.1:8765/) et [la supervision](http://127.0.0.1:8765/admin/) dans deux onglets. La clé d’administration est imprimée dans le terminal privé.

[Audit de préparation](audit-parcours.md) · [Schémas et règles de décision](parcours.md) · [53 exemples interprétables](../tests/fixtures/parcours.json)

## Parcours à reproduire

| Essai | Action | Résultat attendu |
| --- | --- | --- |
| Arrivée | Utiliser **… → Simuler une arrivée** ou la source vidéo 01 associée à B01 | NourIA salue en grand et dit bonjour. L’écran d’accueil accepte la première interaction immédiatement. |
| Confort | **… → Simuler une arrivée avec aide** puis attendre la fin du salut | La borne propose une aide. Accepter active une voix plus lente, un texte plus grand, des commandes plus basses, le contraste et le trajet sans marches. Chacun se règle séparément dans Accessibilité. |
| Enfant perdu | « Je ne retrouve plus mon enfant » ou **Assistance → Enfant perdu** | Le plan disparaît. Le numéro de la borne reste visible. Consulter le personnel immédiatement. La demande de démonstration reste locale. |
| Demande combinée | « Toilettes et salle de prière » | Choisir un service avant tout guidage. Une demande simple mène directement au plan. |
| Prochain vol | « Quel est le prochain vol ? » | La borne annonce RX102 pour Paris à 15 h 36 puis attend le choix. Le programme renseigne l’embarquement uniquement. |
| Direction | Choisir **Services → Salle de prière** ou demander « Où est la salle de prière ? » | Le trajet se dessine. L’avatar pointe à gauche. La flèche pulse à gauche puis disparaît au bout de 3 secondes. Le film de 12 secondes montre le virage et l’arrivée. Le bouton de répétition rejoue le départ. |
| Vol | Dire « Je veux scanner mon billet » ou saisir RX101 | Le lecteur demande confirmation du billet scanné. Le numéro saisi directement suffit au calcul du trajet. |
| En avance | RX101, puis **Gestes** ou « Pas de café », puis « Oui » | Une visite de la boutique est proposée si le temps le permet. La carte du bon s’affiche après recalcul. Le QR s’agrandit au toucher. |
| Refus | Répondre « Non merci » ou sélectionner **Sans offre** | Les sollicitations cessent pour la session. On peut toujours continuer vers la porte. |
| Départ prioritaire | RX102 | L’alerte de risque de retard a priorité. Il n’y a ni offre ni détour commercial. |
| Match | Publier un exemple dans **Événements**, demander « Je veux scanner mon ticket de match » et présenter le QR d’essai | La borne demande le ticket et ouvre le match. **Match du jour** permet aussi de consulter le score sans caméra. |
| Couleurs à l’accueil | Activer **Saluer les couleurs des équipes à l’accueil** et configurer la caméra de la borne selon les [conditions d’essai](gestes-et-maillots.md) | Si une couleur est reconnue, le salut est automatique. En cas de doute, l’accueil reste neutre. Le passager peut corriger le choix. |
| Départ du passager | **Terminer** ou quitter la zone du capteur | Retour à l’accueil, effacement des choix de la session. Un bon déjà délivré reste valide jusqu’à utilisation ou expiration. |

Pour simuler un lecteur USB, ouvrir [B01 en mode lecteur](http://127.0.0.1:8765/?reader=usb), puis saisir `RX101` ou `RIHLA:MATCH:MATCH01` dans le champ du lecteur et appuyer sur Entrée. La rencontre active doit avoir le même identifiant.

## Paramètres opérateur

L’onglet **Parcours passager** règle le délai de présence, les aides, la voix, le débit, l’opacité du zellige, le mode d’affichage et la taille de la flèche, les deux orientations, les seuils de temps disponible et la durée des bons. Les cinq langues de l’interface sont le français, l’anglais, l’arabe, l’espagnol et la darija. Sélectionner explicitement la darija pour conserver ce registre. Les voix variables et la reconnaissance de la parole dépendent du navigateur. Le micro exige un accord et peut solliciter un fournisseur externe. Vérifier les autorisations de lecture sonore automatique avant un accueil sans contact.

La console locale contrôle la simulation. Le [Control Center multisectoriel](../control-center/README.md) reste une démo indépendante hors ligne. Ses commandes ne pilotent pas la borne.

## Avant toute installation en aéroport

- Calibrer la zone d’approche, l’orientation du passager et le son sur le matériel prévu. Lancer avec `--yolo --accueil` pour préparer les modèles facultatifs de présence et de frontalité. Ces modèles ne mesurent ni distance ni âge.
- Le scénario senior de démonstration simule une arrivée. Un [essai privé volontaire](age.md) existe séparément pour les adultes. Une proposition de confort est accessible à tous. L’option `RIHLA_MOBILITY_ONNX` requiert un modèle d’équipements dédié, fourni et évalué par l’exploitant. Les tests sur graphes synthétiques valident le branchement. Ils ne permettent pas d’annoncer une précision en conditions réelles.
- Valider les trajets et les alternatives sans marches, connecter le flux de vols et le service d’assistance du site. Les films, vols, horaires et chemins par défaut sont fictifs.
- Vérifier éclairage, maillots ambigus, mouvements involontaires et autorisations de caméra. Le geste mesure le mouvement dans deux zones. Le maillot donne une indication de couleur corrigible. Aucun de ces indices ne permet d’identifier une personne.
- Le bon famille n’est utilisable que dans la caisse de démonstration. Pour un pilote, prévoir un accord partenaire, une authentification par poste et un registre transactionnel persistant. Valider les règles d’information et de confidentialité du site.

[Accueil et appareils](borne-immersive.md) · [Vision et modèle optionnel](vision.md) · [Guidage](guidage-v2.md) · [Maillots et gestes](gestes-et-maillots.md) · [QR et caisse](commerce.md) · [Console](console.md)
