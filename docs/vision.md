# Vision locale sur la borne

> **Accueil 3D en développement** · Voir [la configuration actuelle](borne-immersive.md) pour le réveil par capteur, le scan et la voix. Le test de frontalité décrit ci-dessous reste disponible dans le menu **…**.

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

Le compteur mesure l’occupation et les passages. Le [déclenchement du salut](accueil.md) utilise un autre flux du navigateur et YuNet. Les deux images positives du compteur ne suffisent pas à faire parler l’avatar.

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

## Données et billets

Le moteur accepte au maximum 2 Mio par JPEG avec une aire maximale de 1 920 × 1 080 pixels et un côté maximal de 1 920 pixels. Les images sont traitées en mémoire. La référence de fond réduite subsiste durant l’instance du détecteur. Le module n’écrit ni photo, ni texte de billet sur disque et ne produit aucun identifiant de personne.

Exemple de résultat pour un billet fictif présenté volontairement dans le navigateur.

```json
{"present":true,"busy":false,"count":1,"entries":0,"exits":0,"flight_code":"RX102","model":"motion"}
```

Les compteurs de passage correspondent aux variations depuis la précédente image. Le champ `count` représente l’occupation instantanée estimée. Aucun nom, numéro de dossier ou code-barres brut ne figure dans la réponse.

ZXing-C++ lit les numéros de vol simples et extrait le transporteur et le numéro d’un BCBP mono-tronçon à champs fixes. Le lecteur ne vérifie ni l’authenticité du billet, ni la date, ni le droit d’embarquer. Les itinéraires multiples exigent une sélection manuelle. Un vol lu doit être confirmé et vérifié dans le programme. Le laboratoire utilise des vols fictifs.

Installer la commande `tesseract` et ses données linguistiques `eng` pour l’OCR de secours. Après échec du code-barres, la borne peut utiliser une lecture OCR au maximum par seconde. Le texte transite en mémoire. Une lecture ambiguë requiert une saisie manuelle.

## Vérification

Depuis la racine, après installation des dépendances de développement, lancer la commande suivante.

```sh
python -m unittest discover -s tests -p test_vision.py -v
```

La suite décode les trois MP4 réencodés en JPEG de qualité 85, lit des QR et PDF417 synthétiques, teste l’OCR, le comptage, les erreurs de configuration et la reconnexion après coupure d’un serveur RTSP/H.264 synthétique sur la boucle locale. Elle génère aussi un petit graphe ONNX de test qui renvoie une boîte constante. Les essais nécessitant Tesseract, ONNX ou l’encodeur libx264 sont signalés comme ignorés si ces outils sont absents.

Avant un pilote, vérifier sur le matériel choisi les autorisations de caméra, le champ et le sens de la ligne, les pertes de flux, les faux positifs, l’erreur de comptage face à une référence annotée ainsi que la consommation à la prise. Les essais synthétiques ne mesurent pas les performances d’un modèle entraîné sur de vrais passagers.
