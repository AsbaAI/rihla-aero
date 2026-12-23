# RIHLA | Mesures de référence du prototype vidéo

Ces mesures concernent le prototype autonome **Rihla_MVP** antérieur au Sprint 0, sur un hôte Linux virtuel AMD EPYC 9V74 et trois clips synthétiques de 8 s. Elles ne donnent ni la puissance électrique d’une borne ni la consommation de son écran. Les différentes expériences s’exécutent séparément. Ne pas additionner les chiffres du détecteur, de FFmpeg et du navigateur.

## Détecteur local

Les scripts utilisent le détecteur et les trois MP4 historiques versionnés dans ce dépôt. Exécuter les deux commandes depuis le dossier benchmarks/video. Node.js 24.24.0 et FFmpeg 7.1.6 ont été utilisés. Les tests ne requièrent ni compte ni service tiers.

```sh
node vision.cjs > vision-local.json
python3 decode.py > decode-local.json
```

La vidéo est pré-décodée à 10 images/s en RGBA 640 × 360 pour comparer les cadences sur les mêmes images. Le script vision.cjs lit les images en mémoire et n’écrit aucun pixel sur disque. Les tableaux de contrôle y occupent environ 211 Mio temporaires. Le prochain projet devrait utiliser un tampon borné et jeter les trames tardives. Quatre cycles de chauffe, puis 25 relectures des trois clips par cadence dans un ordre tournant. Temps CPU total Node de traitement des 24 secondes par process.cpuUsage, hors décodage, affichage et réseau. Le temps mural par trame au 95e percentile porte sur l’appel du détecteur. Les valeurs de latence de lecture indiquent la position dans le média, pas le temps de calcul.

| Cadence analysée | Images sur 24 s | Médiane CPU | Réduction CPU du détecteur | p95 mural par image | Lecture RX102 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 i/s | 240 | 193,7 ms | référence | 1,31 ms | 3,6 s |
| 5 i/s | 120 | 92,1 ms | 52,4 % | 1,15 ms | 3,8 s |
| 2 i/s | 48 | 38,1 ms | 80,4 % | 1,42 ms | 4,5 s |
| 2 puis 10 i/s | 194 | 153,8 ms | 20,6 % | 1,28 ms | 3,6 s |

Avec la variante adaptative, le calibrage et les états actifs utilisent 10 i/s, la zone vide 2 i/s. Les événements attendus, y compris RX102, sont préservés pour ces trois clips et les décalages du premier échantillon testés. Les données ne prouvent pas qu’une présentation brève d’un billet sera captée. Les lectures RX102 vont de 4,3 à 4,7 s à 2 i/s et de 3,8 à 3,9 s à 5 i/s. Les cinq décalages de la variante adaptative lisent RX102 à 3,6 s. Le détecteur remet ses fenêtres d’observation à zéro après un intervalle supérieur à 550 ms. À 2 i/s, il reste seulement 50 ms de tolérance aux retards de la boucle pendant une détection. Conserver un traitement plus rapide sur événement. Les contrôles portent sur les signaux et non sur la totalité de la recette d’origine.

Le script decode.py utilise la somme des temps utilisateur et système des processus enfants FFmpeg, incluant leur démarrage. Il décode les trois vidéos MP4 avec un thread de décodage et un thread de filtre, sélectionne des images à la cadence voulue, redimensionne à 640 × 360 et convertit en RGBA, vers une sortie nulle. Cinq relectures par cadence après un passage de chauffe. La baisse de cadence ne supprime pas à elle seule le coût de décodage des images intermédiaires.

Les médianes de décodage de 24 s sont de 1,48 s CPU à 10 i/s, 1,49 s à 5 i/s et 1,39 s à 2 i/s. Les intervalles de mesure se recouvrent fortement. Aucun gain de décodage significatif n’est établi. Envisager un sous-flux natif à basse résolution, un décodage matériel ou une suspension si l’usage le permet.

## Interface complète

Lecture du fichier HTML autonome de la démo, sur QtWebEngine 5.15.2 sous Linux, en rendu logiciel hors écran 1 920 × 1 080 sans accélération GPU. Trois lancements distincts. Tous les contrôles de la fonction « Tester les 3 vidéos » ont réussi aux trois passages. Les résultats de chaque étape incluent l’arbre du navigateur et l’hôte Qt. Le rendu et les images déjà décodées partagent le même processus au cours d’un passage. Garder un scénario de référence sur la borne cible avant tout dimensionnement.

| Étape | Cœurs logiques moyens, médiane | Plage observée | Mémoire PSS médiane | Pic PSS échantillonné |
| --- | ---: | ---: | ---: | ---: |
| Accueil statique, sans analyse | 0,028 | 0,010 à 0,037 | 213 Mio | 214 Mio |
| Lecture, analyse et restitution des 3 clips | 1,520 | 1,245 à 1,621 | 495 Mio | 758 Mio |
| Animation 3D après les vidéos | 2,236 | 2,192 à 2,617 | 746 Mio | 771 Mio |

Un cœur représente une seconde de temps CPU par seconde écoulée. La PSS attribue proportionnellement la mémoire partagée entre les processus. La valeur de 746 Mio inclut les ressources conservées après la lecture des clips. La veille statique ne décode aucune image. Elle n’est pas une mesure de caméra active en attente. La virtualisation et les autres tâches de l’hôte contribuent à la variabilité des résultats. Ces chiffres ne dimensionnent pas à eux seuls un équipement de production.

### Protocole d’interface à transposer

Les deux fichiers ui.js et hall.js fournis sont les corps de scénarios de test du prototype historique. Ce ne sont pas des scripts autonomes de lancement. Le lanceur Qt hors écran dépend du poste de mesure. Pour reproduire les fenêtres avec son propre navigateur de test local, suivre ces étapes.

1. Charger le fichier HTML autonome local. Exécuter le corps de ui.js dans une fonction JavaScript asynchrone après chargement, en définissant qaSleep comme une attente en millisecondes dont le résultat est une promesse. Les phases portent leurs horodatages de début et de fin exprimés en secondes Unix.
2. Mesurer l’arbre du navigateur depuis un processus distinct. Chaque 180 ms environ, additionner les temps CPU utilisateur et système de chaque processus et la mémoire PSS, par exemple avec psutil sous Linux. Écarter les mesures situées à moins de 200 ms du début ou de la fin de la phase. Refaire la mesure si l’arbre change pendant la fenêtre.
3. Pour chaque fenêtre, diviser le delta des temps CPU cumulés par le delta de temps mural. Calculer la médiane des mémoires PSS et leur maximum. Puis prendre les médianes des trois passages pour charge et mémoire, et le plus grand des trois pics observés.
4. Archiver la résolution, le navigateur, l’accélération graphique, les mesures par phase et les contrôles de réussite. L’arrivée sur l’écran statique se stabilise 1,6 s avant mesure. La veille dure 5,5 s, la recette environ 24 s, l’animation est observée sur ses 8,9 premières secondes.

### Variante expérimentale du hall 3D

Une copie jetable du HTML contient une instrumentation au niveau de la boucle du hall. La condition d’origine `now-last>27){paint(t)` est remplacée sur la copie par `now-last>window.$minGap){window.$paints++;paint(t)`. Exécuter ensuite le corps de hall.js comme celui de ui.js. Chaque passage dure 8,8 s et ne lance aucune vidéo. Les six essais alternent le délai minimal de 27 et 60 ms dans l’ordre 27, 60, 60, 27, 27, 60. Mesure séparée de la série précédente, dans la même fenêtre et sur le même trajet de référence. Le compteur porte sur les appels de dessin de la boucle. Il ne mesure pas l’affichage effectif sur un écran physique.

| Intervalle minimal | Dessins/s médians | Nombre médian de cœurs |
| --- | ---: | ---: |
| 27 ms, référence | 22,4 | 2,356 |
| 60 ms, variante | 14,8 | 1,276 |

Sur cet essai, le nombre médian de cœurs mobilisés pour la phase 3D diminue de 45,8 %. La fluidité baisse aussi. Une variante raisonnable serait de proposer d’abord une carte statique, puis un film facultatif à cadence plafonnée une fois les manœuvres vérifiées. Confirmer l’acceptabilité avec des usagers sur le matériel visé. Le gain en temps CPU ne se traduit pas directement en gain électrique.

## Mesures à mener sur la borne réelle

Utiliser un compteur électrique à la prise. Mesurer d’abord l’écran seul à plusieurs luminosités puis la borne complète, à configurations réseau et luminosité identiques. Comparer veille avec et sans caméra, affichage d’accueil, analyse, guidage statique, animation, et traitement vocal. Stabiliser chaque état puis relever énergie et durée sur plusieurs répétitions. Pondérer les puissances moyennes par le temps passé dans chaque état exclusif. Établir enfin la consommation journalière sur plusieurs jours d’usage représentatif. Le périmètre du compteur ne couvre pas les serveurs distants. 
