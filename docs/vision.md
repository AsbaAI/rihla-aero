# Vision locale sur la borne

> **Accueil 3D en développement** · Voir [la configuration actuelle](borne-immersive.md) pour le réveil par capteur, le scan et la voix. Le test de frontalité décrit ci-dessous reste disponible dans le menu **…**.

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

Le compteur mesure l’occupation et les passages. Le flux serveur de présence attend deux images positives puis une présence continue pendant le délai configuré dans la [console](console.md), 400 ms par défaut. Le [test volontaire de frontalité](accueil.md) utilise un autre flux du navigateur et YuNet.

## Choisir une source

| Source | Activation et essai |
| --- | --- |
| Webcam du navigateur | Autoriser la caméra sur la borne locale. Activer **Accueil caméra** avec YuNet préparé, puis entrer dans le champ et rester quatre secondes de face. Utiliser le bouton de lecture du billet pour proposer un vol. |
| Fichiers de démonstration | Les scènes 01 et 02 simulent l’arrivée d’un voyageur et la présentation du billet RX102. La scène 03 simule un passage encombré. Une capture serveur lit le clip une fois à sa vitesse normale. |
| Caméra USB du serveur | Sélectionner `usb` dans la console. Le serveur lit `RIHLA_USB_INDEX`, un numéro de 0 à 99, égal à 0 par défaut. Fermer toute autre application utilisant le même périphérique. |
| Caméra IP | Renseigner `RIHLA_RTSP_URL` dans l’environnement du serveur avant le démarrage. Choisir `rtsp` dans la console. La connexion dépend des codecs et des protocoles pris en charge par FFmpeg dans OpenCV. |

La capture continue USB ou RTSP démarre sur commande. Une fois lancée, elle fonctionne indépendamment de la fenêtre de la borne. Chaque processus de capture isole son pilote. Les erreurs natives sont masquées pour protéger l’adresse de la caméra. En l’absence de résultat pendant 15 secondes, le superviseur interrompt le processus et le relance avec un délai croissant de 1 à 30 secondes. Les fichiers vidéo ne bouclent pas. Vérifier le champ `status` et le compteur `retries`. Un changement de paramètres vidéo peut nécessiter de redémarrer les sources dans la console.

La caméra de couloir contribue à l’affluence. Seules les images envoyées avec l’option de lecture explicite depuis la borne peuvent conduire à une proposition de vol. Le serveur n’accepte aucune adresse de caméra fournie dans les requêtes. Garder les informations de connexion hors du dépôt et de la ligne de commande.

## Moteurs

- **motion**, le mode par défaut, compare la scène à une grille de fond de 160 × 90 pixels calculée au départ. Installer la caméra sur un support fixe et démarrer devant une zone vide. Les ombres, les écrans, les changements d’éclairage et les objets en mouvement peuvent perturber la mesure. Les groupes de pixels fusionnés donnent une estimation grossière de l’occupation du couloir, calibrée sur les clips fictifs.
- **yolo** lit un export ONNX local via OpenCV DNN. Définir `RIHLA_YOLO_ONNX` avec le chemin absolu d’un modèle de confiance, puis sélectionner ce moteur dans la console. Entrée RGB normalisée 640 × 640 avec marges, sortie brute `[1,N,84]`, `[1,N,85]` ou `[1,N,5]` et leurs transposées, coordonnées centrales en pixels. La classe 0 doit représenter les personnes. Le modèle doit être fourni séparément. Si sa lecture ou son exécution échoue, vérifier le champ `model` qui indique le retour au mode `motion`.
- Les deux moteurs estiment la présence après deux images positives. Une ligne verticale au milieu du cadre compte les franchissements de gauche à droite comme entrées et les autres comme sorties. Une bande de tolérance réduit les oscillations. Le rapprochement géométrique se limite à deux images successives. Une foule dense, une occlusion, une cadence basse ou une inversion de caméra peuvent fausser les compteurs.
- Le serveur traite davantage d’images quand la zone est occupée. En veille, réduire la cadence allège l’analyse. Certaines caméras doivent néanmoins décoder les images intermédiaires. Les statistiques CPU du processus HTTP excluent les processus de capture et Tesseract.

## Proposition de confort à partir d’un équipement

**Désactivée par défaut.** Cette option peut déclencher une proposition de confort lorsqu’un équipement est visible. L’utilisateur reste libre d’accepter ou de refuser. Une personne peut transporter un équipement pour quelqu’un d’autre. Le logiciel ne déduit ni l’âge, ni le handicap, ni l’identité du passager. Le bouton d’accessibilité reste disponible indépendamment du modèle.

1. L’exploitant fournit et valide un modèle local sur le matériel et le cadrage du site. Aucun poids de détection d’équipements n’est fourni, téléchargé ou entraîné par Rihla. Le modèle général de comptage ne remplace pas ce modèle dédié.
2. Définir uniquement sur le serveur la variable `RIHLA_MOBILITY_ONNX` avec le chemin absolu du fichier local `.onnx`. Relancer le serveur puis sélectionner une caméra **USB** ou **RTSP** pour la présence à la borne. Sont exclus les caméras de couloir, les clips, les images du lecteur de billets et les prises de vue du navigateur.
3. Dans **Parcours passager**, activer la proposition de confort. Laisser désactivée la proposition à tous pour tester le signal seul. L’interrupteur de confort régit la diffusion de la proposition. Pour arrêter complètement l’analyse des équipements, retirer la variable du serveur puis le relancer.
4. Vérifier les cas positifs et négatifs avec des volontaires informés, notamment les bagages, poussettes, objets éloignés et scènes encombrées. Mesurer aussi le temps de traitement à la cadence retenue. Un résultat absent ou ambigu ne dit rien des besoins d’un passager.

### Contrat du modèle et du signal

- Export YOLO brut OpenCV DNN. Entrée RGB flottante `[1,3,640,640]`, normalisée sur 0 à 1, ratio préservé et marges grises à 114. Sortie unique `[1,N,7]` ou `[1,7,N]`, avec N différent de 7, au plus 65 536. Chaque ligne donne le centre x, le centre y, la largeur et la hauteur en pixels, puis trois scores sur 0 à 1 pour fauteuil roulant, déambulateur et canne dans cet ordre. L’exploitant doit notamment contrôler cet ordre et l’absence de colonne de confiance supplémentaire.
- La présence habituelle est nécessaire avant d’examiner l’image. Un score de 0,85 minimum et un écart de 0,20 avec le second score sont exigés. L’objet doit rester dans le cadre avec une hauteur d’au moins 12 % et une position stable. Il faut trois observations concordantes sur au moins 600 ms. Une interruption supérieure à 1,25 s, la disparition de l’objet ou une ambiguïté réinitialise la mesure. Une erreur de modèle ou une inférence d’au moins une seconde coupe cet adaptateur pour la connexion en cours. Le comptage et la présence conservent leur moteur.
- Le pilote traite les images en mémoire et n’enregistre aucune image. Seul le booléen `comfort_hint` peut accompagner l’état `present` sur le flux `/v2/presence` de la borne concernée. La classe, les coordonnées et le score restent dans le pilote local. Le signal expire après une seconde sans confirmation, ou dès une mesure négative. Son absence vaut faux. Il ne figure ni dans les sessions, ni dans les indicateurs de la console, ni dans le profil sauvegardé.

## Données et billets

Le moteur accepte au maximum 2 Mio par JPEG avec une aire maximale de 1 920 × 1 080 pixels et un côté maximal de 1 920 pixels. Les images sont traitées en mémoire. La référence de fond réduite subsiste durant l’instance du détecteur. Le module n’écrit ni photo, ni texte de billet sur disque et ne produit aucun identifiant de personne.

Exemple de résultat pour un billet fictif présenté volontairement dans le navigateur.

```json
{"present":false,"busy":false,"count":0,"entries":0,"exits":0,"flight_code":"RX102","model":"ticket"}
```

Les compteurs de passage correspondent aux variations depuis la précédente image. Le champ `count` représente l’occupation instantanée estimée. Aucun nom, numéro de dossier ou code-barres brut ne figure dans la réponse.

ZXing-C++ lit les numéros de vol simples et extrait le transporteur et le numéro d’un BCBP mono-tronçon à champs fixes. Le lecteur ne vérifie ni l’authenticité du billet, ni la date, ni le droit d’embarquer. Les itinéraires multiples exigent une sélection manuelle. Un vol lu doit être confirmé et vérifié dans le programme. Le laboratoire utilise des vols fictifs.

Installer la commande `tesseract` et ses données linguistiques `eng` pour l’OCR de secours. Après échec du code-barres, la borne peut utiliser une lecture OCR au maximum par seconde. Le texte transite en mémoire. Une lecture ambiguë requiert une saisie manuelle.

## Vérification

Depuis la racine, après installation des dépendances de développement, lancer la commande suivante.

```sh
python -m unittest discover -s tests -p test_vision.py -v
python -m unittest discover -s tests -p test_mobility.py -v
```

La suite décode les trois MP4 réencodés en JPEG de qualité 85, lit des QR et PDF417 synthétiques, teste l’OCR, le comptage, les erreurs de configuration et la reconnexion après coupure d’un serveur RTSP/H.264 synthétique sur la boucle locale. Elle génère aussi un petit graphe ONNX de test qui renvoie une boîte constante. Les essais nécessitant Tesseract, ONNX ou l’encodeur libx264 sont signalés comme ignorés si ces outils sont absents.

Avant un pilote, vérifier sur le matériel choisi les autorisations de caméra, le champ et le sens de la ligne, les pertes de flux, les faux positifs, l’erreur de comptage face à une référence annotée ainsi que la consommation à la prise. Les essais synthétiques ne mesurent pas les performances d’un modèle entraîné sur de vrais passagers.
