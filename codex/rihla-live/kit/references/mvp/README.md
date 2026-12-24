# Rihla • MVP de navigation dans l’aéroport

**Objectif de la recette** • Vérifier qu’une observation extraite des pixels d’une vidéo produit un événement, enrichit un contexte et change un conseil ou un itinéraire dans le terminal. Il s’agit d’un banc de démonstration autonome centré sur l’aéroport. Il est indépendant du projet RIHLA 2.0 et ne modifie pas ses données.

## Démarrer en moins d’une minute

1. Extraire l’archive et ouvrir **Rihla_MVP.html** dans un navigateur de bureau récent avec JavaScript activé. Tout est inclus, y compris les vidéos. Aucun compte, serveur, modèle à télécharger ou accès à la webcam n’est nécessaire. Les visionneuses de pièces jointes peuvent bloquer l'exécution. Dans ce cas, enregistrer le fichier, puis l’ouvrir dans le navigateur.
2. Cliquer sur **Tester les 3 vidéos**. Laisser l’onglet ouvert et visible environ 24 secondes. L’application décode successivement les trois clips et simule le clic de confirmation du billet pour cette vérification.
3. Le résultat attendu est **16 contrôles sur 16, 3 séquences sur 3**. Ouvrir le bilan puis **Exporter la recette** pour obtenir les événements, le contexte et les calculs réels de cette session.
4. Pour une démonstration interactive, fermer le bilan, choisir une séquence et cliquer sur **Lancer l’analyse**. Les boutons sous le plan permettent d’agir sur la suggestion. Sur un affichage étroit, le plan se trouve sous la vidéo. **Voir le JSON** affiche l’état au moment du clic. **Voir en 3D** montre le dernier segment fictif du hall.

La [vidéo de démonstration](docs/Rihla_Demo.mp4) montre les trois parcours en 54 secondes, avec une coupe pendant l’attente du bilan. Le [relevé des essais en navigateur](docs/navigateur.json) documente les deux tailles de fenêtre testées.

## Résultats observés dans les trois scènes

Toutes les heures, les vols, les portes et les durées sont fictifs. Le point de départ est la borne B01 à 15 h. Le tracé pointillé montre seulement le trajet de référence. Le tracé plein apparaît après détection.

| Vidéo | Mesure tirée des images | Entrée de scénario | Effet attendu |
| --- | --- | --- | --- |
| 01 • Accueil | Présence centrale stable à 3,6 s | Le voyageur a présélectionné RX101, Séoul. | Porte A03 à 15 h 30. Une pause de 10 min et son détour portent l’arrivée à 15 h 48. La marge restante passe de 55 à 37 min. |
| 02 • Lecture | Présence à 3,5 s puis décodage du Code 39 RX102 à 3,6 s | L’utilisateur confirme la proposition. Le catalogue donne Paris, A01, embarquement à 15 h 36. | Porte A01 en 29 min, arrivée à 15 h 29. Trajet direct, sans pause. Il reste 7 min avant le début de l’embarquement et il manque 13 min pour conserver la réserve de 20 min. |
| 03 • Affluence | Modification persistante et étendue dans le champ à 2,8 s | Une règle du scénario ajoute 12 min au passage central B02. Le vol reste RX101. | Le couloir est demande 36 min contre 42 min par le centre. Le contournement fait gagner 6 min et mène à la même porte A03. |

Les temps de détection du tableau proviennent d’une lecture reproductible à 10 images par seconde. Le navigateur utilise son horloge vidéo. Des différences de quelques images sont normales. La libération de zone est détectée en fin de clip. La fiche et la décision restent affichées pour permettre le débrief. Charger une autre vidéo ou recommencer efface le contexte du test en cours.

**Calcul de la marge** • Heure d’embarquement moins arrivée estimée moins réserve de 20 minutes. Une marge nette négative indique une réserve incomplète. Elle n’affirme pas que l’avion est manqué.

## Modifier les hypothèses

- Dans le premier essai, cliquer sur **Ajouter la pause**, comparer le parcours par le café puis retirer la pause. La différence de 18 minutes inclut 8 minutes de marche supplémentaire et 10 minutes d’arrêt.
- Dans le deuxième, choisir **Ignorer** pour revenir au vol fictif de référence. Seule la confirmation permet de remplacer ce vol par RX102.
- Dans le troisième, comparer les deux options via **Étapes et horaires**. Le surcoût de 12 minutes sert uniquement à tester la décision. Il n’est pas mesuré par la caméra.
- Le bouton en haut à droite avec le vol et l’heure permet de modifier le programme fictif, d’assigner B04 ou de changer l’heure. Le moteur réévalue le parcours. Quand l'heure d'embarquement est déjà atteinte, le système retire le trajet et invite à vérifier auprès du personnel.
- Pour tester un autre fichier, cliquer sur **Importer un clip**. Utiliser un test autorisé de 2 à 60 secondes, 100 Mo maximum, avec une caméra fixe et une première seconde de fond vide. La lecture dépend des codecs du navigateur. Le fichier est analysé sur l’appareil. Le bouton **Tester les 3 vidéos** revient systématiquement aux vidéos livrées et aux données initiales.

## Chaîne mise en œuvre

1. Le navigateur décode le MP4 ou sa variante WebM. Un canevas technique échantillonne l’image en 640 × 360. Le son n’est pas utilisé.
2. Le moteur de vision reçoit uniquement des pixels RGBA, une taille et un temps vidéo. Il apprend le fond pendant 600 ms, compare les images et attend une occupation stable. Le lecteur exige deux détections concordantes du code. Voir [les seuils et les contrôles négatifs](docs/vision.md).
3. Le gestionnaire de session reçoit une liste d’événements horodatés. Il filtre le vol, gère la confirmation, propage une contrainte d’occupation puis fournit un contexte structuré exportable, sans pixels. Aucune API de modèle n’est sollicitée.
4. Le moteur de calcul compare les chemins sur un graphe pondéré du terminal. Le programme, la réserve et le détour avec pause déterminent la recommandation. Voir [le calcul des durées](docs/parcours.md).
5. La vérification automatique compare seulement les résultats obtenus aux attendus. Les attendus ne sont pas lus par le détecteur, le gestionnaire de session ou le calculateur.

## Contrôles de non-régression

Le [rapport JSON](docs/preuve.json) contient les résultats des trois vidéos dans les deux encodages. Les tests utilisent Node.js 18 ou supérieur et FFmpeg disposant des décodeurs H.264 et VP9. Depuis le dossier extrait, exécuter les commandes suivantes.

```sh
node tests/parcours.cjs
node tests/vision.cjs --hd
node tests/vision.cjs --hd --webm
node tests/preuve.cjs
```

Ajouter `--export` à la dernière commande pour régénérer le rapport JSON. Les tests utilisent les trois clips d’essai qui ont aussi servi au réglage. Les variantes de résolution et d’encodage ne sont pas des scènes supplémentaires.

- 19 tests unitaires de vision, puis relecture des trois clips en deux formats et deux résolutions.
- Aucun événement lorsque le fond vide est répété pendant tout le clip.
- Sur la scène 02, le masquage d’une bande de 6 % de largeur au milieu du code fait disparaître la lecture de RX102. La présence reste détectée.
- 360 combinaisons de parcours et 13 entrées invalides vérifiées.
- Rejeu de bout en bout sur les trois fichiers MP4 et leurs équivalents WebM. Vérification des confirmations, des temps, de la suggestion et du chemin obtenu.

## Sources et reconstruction

| Élément | Fonction |
| --- | --- |
| `fixtures/` | Trois vidéos synthétiques MP4 de 8 secondes et leurs versions WebM et JPG. Les affiches JPG servent à la prévisualisation uniquement. |
| `vision.js` | Analyse du mouvement, lecture du Code 39 et événements |
| `session.js` | Mémoire temporaire, décisions de confirmation et contexte JSON |
| `parcours.js` | Catalogue fictif, géométrie du terminal, calcul et suggestions |
| `plan.js` et `hall.js` | Carte 2D et illustration 3D de l’approche finale |
| `recette.js` | Contrôles indépendants après lecture |
| `app.js`, `index.html`, `ui.css` | Interface source et traitement des images du navigateur |
| `tools/assembler.py` | Création locale de la version autonome avec tous les médias intégrés |

Après modification des sources, exécuter `python3 tools/assembler.py` puis ouvrir le nouveau fichier autonome. Sous Windows avec le lanceur Python, utiliser `py -3 tools/assembler.py`. Le fichier `index.html` est le gabarit de développement. L’ouverture directe de ce gabarit peut bloquer les pixels locaux. Utiliser le fichier autonome.

La fabrication facultative des médias est reproductible avec `python3 tools/generate_clips.py`, puis `python3 tools/medias.py` et enfin `python3 tools/assembler.py`. Elle requiert Pillow, les polices DejaVu Sans et FFmpeg avec libx264 et libvpx-vp9. Les polices DM Sans de l’interface sont accompagnées de leur licence dans OFL.txt.

## Ce qui reste à confirmer sur le terrain

Le test valide une liaison entre vision classique, contexte et orientation sur trois scènes synthétiques contrôlées. Le mouvement d’un objet peut produire une fausse présence. Le pourcentage affiché est la surface de l’image modifiée. Il ne donne pas un nombre de passagers. Le lecteur ciblé sur des codes d’exercice ne lit pas une carte d’embarquement commerciale. Aucune identité, biométrie, photo de passager ou vidéo de surveillance réelle n’est utilisée. Aucun modèle de langage ou détecteur neuronal n’est évalué.

Pour la validation suivante, utiliser un lot distinct de vidéos autorisées en conditions variées et un relevé humain de référence. Mesurer les faux accueils par heure, les présences manquées, la lecture exacte des titres de test et les erreurs d’orientation. Comparer les temps de déplacement à des mesures sur place avant toute expérimentation publique.

