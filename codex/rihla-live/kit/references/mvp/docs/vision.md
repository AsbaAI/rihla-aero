# Analyse vidéo locale

## Ce que démontre le banc

Trois vidéos synthétiques à caméra fixe produisent des événements à partir de leurs pixels. Le même analyseur traite chaque séquence. Il reçoit uniquement une image RGBA, sa taille et son horodatage. Il ignore le nom du fichier, le vol attendu, l’heure d’arrivée des personnages et la destination. Il n’accède ni au réseau ni au stockage. Le routage et les suggestions restent à la charge du module métier.

La vision fonctionne par comparaison d’images, avec des règles spatiales et temporelles et un lecteur de code-barres. Aucun modèle entraîné, service d’inférence, serveur ou GPU spécifique n’est requis pour cette brique. Un événement indique une observation à confirmer dans son contexte. « Présence » désigne une différence persistante au centre, « couloir chargé » une large occupation simultanée des côtés du champ. Un objet peut produire ces effets. Le moteur ne connaît pas l’identité, le nombre ou les caractéristiques des voyageurs.

## Rejouer les vérifications

Depuis la racine du MVP, utiliser Node.js 18 ou plus récent. Pour les vidéos, rendre la commande FFmpeg disponible dans le chemin d’exécution. Le navigateur utilise ses propres décodeurs.

```sh
node tests/vision.cjs --unit
node tests/vision.cjs --hd
node tests/vision.cjs --hd --webm
```

Le premier appel vérifie 19 cas synthétiques, dont un changement de lumière, une traversée trop courte, deux passages séparés, un trou dans les images, une lecture unique, deux numéros différents et un code de contrôle RX103. Les deux autres appels répètent ces contrôles puis décodent les trois clips à 10 images par seconde aux formats 640 × 360 et 960 × 540. Sans l’option `--hd`, ils ne testent que 640 × 360.

Les douze lectures de référence ont retrouvé la séquence attendue. Ces vérifications sont faites sur les mêmes scènes que celles utilisées pour régler les seuils. Elles confirment le fonctionnement de la chaîne dans le banc, sans estimer la précision en situation réelle.

| Clip | Premier événement | Suite | Pic du champ modifié à 640 × 360 |
| --- | --- | --- | --- |
| 01 | Présence stable à 3,6 s | Zone dégagée à 6,9 s | 8,7 % |
| 02 | Présence stable à 3,5 s | Lecture RX102 à 3,6 s puis zone dégagée à 6,9 s | 34,1 % |
| 03 | Couloir chargé à 2,8 s | Zone dégagée à 7,2 s, aucune lecture de billet | 46,9 % |

Chaque fichier donne 80 observations avec le filtre FFmpeg `fps=10`. Le temps vidéo est mesuré à partir de la première image. En lecture dans le navigateur, le nombre d’images effectivement analysées et l’instant des événements peuvent varier légèrement avec la cadence de lecture.

Deux contre-épreuves séparent le contenu de l’image du simple déroulement du temps.

1. Remplacer toutes les images par la première image vide en conservant leurs horodatages. Aucun événement n’est émis.
2. Rejouer la vidéo 02 en masquant une bande verticale au milieu du billet sur 6 % de la largeur du champ. La présence et la libération demeurent détectées. Aucun numéro de vol n’est lu.

## Interface de traitement

Après chargement de `vision.js` dans un navigateur, utiliser `RihlaVision`. Sous Node, `require('./vision.js')` expose la même API.

```js
const capteur = RihlaVision.create({ dwellMs: 1200, crowdMs: 1000 });

function analyser(imageData, tempsVideoMs) {
  const { data, width, height } = imageData;
  const resultat = capteur.push(data, width, height, tempsVideoMs);
  for (const evenement of resultat.events) {
    console.log(JSON.stringify(evenement));
  }
  return resultat;
}
```

Créer une nouvelle instance à chaque changement de source, retour au début ou changement de cadrage. Utiliser le temps de la vidéo en millisecondes, indépendant de la vitesse de décodage. Les horodatages décroissants sont refusés. Une interruption supérieure à 550 ms réinitialise les fenêtres de confirmation temporelle. Une notification déjà émise ne se répète pas tant que la zone ne s’est pas libérée.

| Champ | Sens |
| --- | --- |
| `calibrated` | Vrai dès la fin des 600 premières millisecondes à vide. |
| `coverage` | Fraction de la grille dont les pixels ont changé, de 0 à 1. Cette valeur ne mesure ni la probabilité de détection ni la capacité du terminal. |
| `center` | Même mesure dans le rectangle central. |
| `box` | Rectangle englobant les changements, avec x, y, largeur et hauteur rapportés aux dimensions de l’image. Origine en haut à gauche. Valeur nulle si le signal est insuffisant. |
| `code` | Référence extraite après concordance temporelle, ou valeur nulle. |
| `state` | État courant parmi `calibrating`, `empty`, `motion`, `presence`, `ticket` et `crowd`. |
| `events` | Nouveaux événements de l’image. Chaque entrée porte `type`, `atMs`, `coverage`, `center` et, uniquement pour la lecture, `code`. |

## Règles de décision

- **Référence** • Les 600 premières millisecondes alimentent une image moyenne réduite à 160 × 90. Commencer avec le champ vide et un éclairage stabilisé.
- **Changement** • Le traitement corrige par canal le décalage médian ou une variation d’exposition suffisamment homogène. Un point est actif lorsque la somme des trois écarts absolus atteint 85 sur 765 et qu’au moins trois de ses huit voisins changent eux aussi. Une variation de moins de 0,8 % du champ est ignorée.
- **Présence** • La zone centrale couvre les 30 % médians en largeur et environ 18 à 93 % de la hauteur. Au moins 8 % de cette zone doivent être actifs, avec le centre de masse des changements dans les 44 % médians du champ. Une dérive horizontale de plus de 11 % de la largeur relance la mesure. Après 1 200 ms, le signal `presence.stable` apparaît une seule fois.
- **Lecture** • Après la présence stable, inspecter des lignes horizontales de l’image couleur pleine résolution. Le lecteur reconnaît un motif Code 39 avec délimiteurs, marges blanches et une référence de deux lettres et trois ou quatre chiffres. Deux lignes adjacentes échantillonnées puis deux images successives distinctes doivent s’accorder avant `ticket.read`. Ce code de démonstration ne valide ni un billet commercial ni un droit d’accès.
- **Occupation étendue** • Au moins 12 % du champ et 115 points dans chacune des deux bandes externes de 26 colonnes doivent être actifs pendant 1 000 ms. Ce signal `corridor.busy` est prioritaire sur l’accueil. Il reste acquis jusqu’à libération pour éviter un accueil induit par la dispersion du groupe.
- **Libération** • Après 400 ms de champ dégagé, `zone.clear` réarme le capteur, efface la référence de billet en mémoire et permet un nouvel accueil. La couche métier peut conserver séparément le résultat de la démonstration pour l’inspecter.

## Limites et prochaine recette

Le banc suppose un arrière-plan fixe, une zone frontale connue et un code-barres horizontal suffisamment grand. Une présentation de travers, un changement de caméra, un décor animé, des reflets ou une occultation peuvent perturber les résultats. La présence stable ne prouve pas que le visiteur demande de l’aide. L’occupation d’une image ne prouve pas l’existence d’une file d’attente. Avant toute expérimentation sur site, définir des zones de mesure adaptées, employer des données autorisées et comparer le système à des séquences inédites annotées. Mesurer séparément les accueils intempestifs, les billets mal lus, les événements manqués et le délai de décision.
