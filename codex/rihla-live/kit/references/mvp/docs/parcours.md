# Navigation intérieure et suggestions

Le moteur simule des départs depuis le point d’accueil B01. Les durées, portes, vols et suggestions appartiennent au scénario. Aucune coordination de site ni donnée d’exploitation réelle n’est nécessaire pour l’essai.

## Trois observations à comparer

Départ à 15 h et réserve réglée à 20 minutes. Une marge négative indique que la réserve n’est pas entièrement préservée. Elle ne signifie pas que le passager a manqué son vol.

| Essai | Données transmises au calcul | Itinéraire | Durée | Arrivée | Marge après réserve |
| --- | --- | --- | ---: | ---: | ---: |
| 01 • Présence | Choix fictif RX101 vers Séoul | B01 → B02 → Formalités → Galerie A → A03 | 30 min | 15 h 30 | +55 min |
| 01 • Pause acceptée | RX101 avec passage au café | B01 → Café → Formalités → Galerie A → A03 | 48 min | 15 h 48 | +37 min |
| 02 • Billet confirmé | RX102 vers Paris | B01 → B02 → Formalités → Galerie A → A01 | 29 min | 15 h 29 | −13 min |
| 03 • Passage encombré | RX101 avec encombrement | B01 → Couloir est → Formalités → Galerie A → A03 | 36 min | 15 h 36 | +49 min |

Le premier essai utilise un vol déjà choisi dans le banc. La présence déclenche la proposition de guidage et ne révèle aucune destination. Le deuxième utilise la référence du billet après confirmation. Dans le troisième, la détection d’occupation applique une pénalité fictive de 12 minutes à B02 pour la durée de l’essai. Le moteur compare alors 42 minutes par B02 à 36 minutes par le couloir est. Le gain est de 6 minutes. La vidéo ne mesure aucun temps d’attente en conditions réelles.

## Contrat JavaScript

Le script `parcours.js` expose `RihlaRoute` dans le navigateur. Dans Node, exécuter cet exemple depuis la racine du MVP.

```js
const {plan} = require('./parcours.js');
const direct = plan({flight: 'RX101', now: '15:00'});
const congested = plan({flight: 'RX101', now: '15:00', busy: true});
const cafe = plan({flight: 'RX101', now: '15:00', via: 'coffee'});
console.log([direct, congested, cafe].map(x => [x.path, x.arrival, x.margin]));
```

| Paramètre | Sens |
| --- | --- |
| `flight` | Code du vol. Des données fictives sont fournies pour RX101, RX102 et RX103. |
| `now` | Heure locale HH:MM du même jour. Par défaut 15:00. |
| `busy` | Booléen fourni par la session. La valeur par défaut est faux. |
| `gate` | Affectation de porte facultative parmi A01, A03 et B04. Le terminal est recalculé. |
| `via` | Valeur nulle ou `coffee`. Seul le choix explicite du café modifie le trajet. |

La durée de chaque liaison représente des minutes simulées et ne se déduit pas de la distance entre les points du dessin. Le graphe orienté comporte 10 nœuds et 11 liaisons, toutes à coût positif. L’algorithme de Dijkstra minimise la durée et recalcule le trajet sur chaque appel. La réserve s’applique au **début** d’embarquement. Pour RX102, 7 minutes séparent l’arrivée prévue du début d’embarquement, avec 13 minutes de moins que la réserve.

La liste `steps` commence par le point de départ. Pour chaque étape, `minutes` contient le temps depuis la précédente, `arrivedAt` l’arrivée et `at` l’heure après une éventuelle pause. Le détour par le café ajoute 8 minutes de trajet et 10 minutes de pause. Une pause est proposée uniquement si la marge après détour reste strictement positive et qu’aucun encombrement n’a été signalé. Si une pause déjà choisie devient inappropriée, `pauseSkipped` vaut vrai et le trajet le plus rapide est rendu.

`comparison` expose les durées des variantes sans encombrement, par le passage central, par l’est et par le café, ainsi que la marge du café et le gain du choix le plus rapide par rapport à B02. Les suggestions valent `pause`, `direct`, `detour` ou `urgent`. Une estimation qui atteint ou dépasse l’heure d’embarquement entraîne une suggestion urgente avec vérification humaine. Si l’heure d’embarquement est déjà atteinte au départ, une donnée est invalide ou une référence manque au catalogue, le résultat renvoie `ok: false`, un code et un message, sans parcours.

## Contrôle reproductible

Exécuter `node tests/parcours.cjs` à la racine du MVP. Le test compare les trois scénarios, vérifie 13 entrées rejetées et énumère indépendamment les chemins pour 360 combinaisons de vols, de portes, d’encombrement, de pause et d’heure. Les résultats sont comparés entre les modes script classique et CommonJS.
