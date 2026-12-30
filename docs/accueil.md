# De l’accueil à la reprise sur une autre borne

> **Accueil 3D en développement** · Voir [la configuration actuelle](borne-immersive.md) pour le réveil par capteur, le scan et la voix. Le test de frontalité décrit ci-dessous reste disponible dans le menu **…**.

[Installation sur deux PC](deux-pc.md) · [Vue d’ensemble](../README.md) · [Essais volontaires d’âge](age.md)

**Le test à faire** — Sur B01, choisir **Accueil caméra**, autoriser la webcam et rester quatre secondes de face. Demander « Où est ma porte pour le vol RX101 ? ». Choisir le trajet sans marches, puis **Continuer sur une autre borne**. À B02, le code rend le trajet disponible sans répéter la question. La borne repart des formalités et recalcule 22 minutes vers A03 sur la maquette.

![Seconde borne de la démo. NourIA propose de reprendre le trajet avec un code. Seul le tableau public des vols est visible.](apercus/reprise.webp)

## Un arrêt volontaire devant la borne

Une personne peut passer devant l’écran ou lui tourner le dos. Le compteur de flux utilise au choix le mouvement ou YOLO11n. Le capteur associé à la borne déclenche le salut après présence stabilisée, 400 ms par défaut après filtrage. Le capteur de couloir ne réveille jamais l’avatar. La webcam frontale du navigateur utilise un second traitement. Un opérateur peut le préparer avant l’arrivée du volontaire. Chacun des deux postes dispose de sa propre caméra.

```mermaid
stateDiagram-v2
    [*] --> Attente : activation de la webcam
    Attente --> Attente : aucun visage ou plusieurs
    Attente --> Decompte : un visage frontal et proche
    Decompte --> Attente : perte de face ou groupe
    Decompte --> Decompte : mouvement ou coupure, retour à zéro
    Decompte --> Salut : stabilité pendant 4 s
    Salut --> Dialogue : arrêt de la webcam
    Attente --> Dialogue : interaction manuelle
    Decompte --> Dialogue : interaction manuelle
    Dialogue --> [*] : fin ou inactivité
```

- Le [navigateur](../apps/terminal/welcome.js) envoie au PC 1 jusqu’à quatre JPEG par seconde, avec une seule requête en cours, au maximum 640 × 480. Le flux ne va ni au LLM ni à un service de reconnaissance. Il n’y a aucune activation du micro à cette étape.
- [YuNet avec OpenCV](../services/vision/attention.py) localise le visage, les yeux, le nez et la bouche. La face doit mesurer au moins 18 % de la hauteur du cadre. Le centre doit rester dans les 28 à 72 % de la largeur et les 20 à 75 % de la hauteur. Cette règle fournit un indice de proximité, sans distance métrique.
- Le délai repart si l’écart entre deux observations dépasse 850 ms, si le centre dérive de plus de 16 % de la largeur initiale du visage ou si une dimension varie de plus de 18 %. Une perte de face ou un second visage annule la durée acquise. Les 4 000 ms se comptent depuis la première observation valide, indépendamment du nombre de trames.
- La réponse est « Bonjour, comment puis-je vous aider ? » ou la proposition de reprise. Le navigateur sollicite une seule fois la synthèse vocale si elle est disponible et activée. L’écran reste utilisable en silence. La caméra se libère après le salut. Réactiver **Accueil caméra** pour chaque nouvel essai après **Terminer**.
- Le système estime la pose de la tête. Il ne mesure pas la fixation du regard, ne reconnaît pas une identité et peut être déclenché par une photo. La faible lumière, une caméra trop haute, une occultation ou des visages ratés peuvent perturber cette règle. Les commandes tactiles restent disponibles.

Le modèle [YuNet 2023mar](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) est installé par `--accueil`. [Le préparateur](../preparer_visage.py) contrôle taille et empreinte. Le serveur ne télécharge rien pendant la capture.

## Ce qui circule

| Événement | Données disponibles | Règle |
| --- | --- | --- |
| `/v2/vision/frame?attention=true` | État, durée, seuil atteint, indicateurs de suggestion et de disponibilité de couleurs | Identifiant de session en en-tête. Les coordonnées du visage ne quittent pas le traitement. |
| Match actif avec couleurs autorisées | À la fin du décompte, `jersey_hint` facultatif avec l’identifiant et le côté proposé | Le dialogue en informe le volontaire avant activation. La suggestion est temporaire et indépendante de la reprise. [Critères](gestes-et-maillots.md). |
| Essai privé `age_opt_in=true` | Éventuel `comfort_hint` à la fin du décompte | [Option de démonstration](age.md) conditionnée à un adulte volontaire. Aucune tranche renvoyée. |
| Option `outfit=true` | [Deux couleurs dominantes](../services/vision/outfit.py) prises sur deux bandes du buste | Trois observations consécutives identiques, dominance de 72 % par bande. Une veste, un sac ou un mauvais cadrage peuvent fausser le résultat. |
| `/v2/ask` puis `/v2/route` | Intention résolue, vol et identifiant du départ ou lieu du plan, accessibilité | Seule une destination guidée peut être transférée. Aucune copie de la question ou du billet dans le dossier de reprise. |
| `/v2/transfer` | Langue et objectif du trajet, selon la durée choisie | Crée un code aléatoire et clôt B01. Le mode long peut inclure le son, le texte agrandi et, avec une seconde autorisation, les deux couleurs. |
| Accueil B02 ou B03 avec option tenue | Un booléen `hint` | Une seule fiche de même paire de couleurs autorise une invitation générique. Zéro ou plusieurs fiches donnent le salut normal. Aucune destination personnelle n’apparaît. |
| `/v2/resume` | Après présentation du code, nouvelle session et préférences | Le moteur relit le départ et recalcule depuis B02 ou B03. Un vol annulé ou réattribué ne reprend pas l’ancien guidage. |
| `/v2/forget` | Confirmation d’effacement | Invalide le code long et la session qui en dépend. Le bouton est disponible à la délivrance du code et après reprise. |

Exemple de réponse à B02 avant saisie du code, lorsque deux couleurs concordent avec une seule fiche.

```json
{"state":"ready","elapsed_ms":4000,"ready":true,"hint":true,"outfit":false}
```

Le visiteur peut changer de vêtement, refuser la caméra ou ignorer la suggestion. Le code reste utilisable. Une tenue identique à celle d’un inconnu peut produire une invitation inutile. Même dans ce cas, aucune donnée du trajet ne peut être restaurée par la couleur. Cette option ne fait aucune comparaison faciale entre les postes, contrairement à la [reconnaissance volontaire](reconnaissance.md) du service privé. Les [essais d’âge](age.md) sont réservés au laboratoire privé et ne participent jamais à la reprise.

## Conservation et limites

| Choix | Durée | Données et fin de validité |
| --- | --- | --- |
| Sans transfert | Affichage effacé après 90 s d’inactivité après interaction, session serveur de 120 s d’inactivité | En attente du salut, les trames entretiennent uniquement la session de caméra. L’arrière-plan ou le bouton de fin ferment l’écran. |
| Code court par défaut | QR ou 6 chiffres, 1 h, une seule utilisation | Vol ou service, langue et option sans marches. Aucune couleur jointe. |
| Option multi-borne | QR ou 12 chiffres, 1 h maximum, réutilisable à B02 ou B03 | Instantané des choix de B01, destination de vol ou de service, sauf la zone 1 déjà atteinte à B02. Le code retrouve les réglages initiaux, même si B02 a été modifiée depuis. La dernière reprise remplace la session précédente. |

**Terminer** ferme l’affichage courant. **Effacer mon trajet mémorisé** retire le dossier long. Garder le code confidentiel. Toute personne détenant le code peut reprendre le trajet. Huit erreurs de reprise en une minute imposent une attente sur cette instance. Par défaut les dossiers restent en mémoire. [La persistance facultative](pilote.md) couvre les reprises réutilisables consenties, hors couleurs. Les échéances sont vérifiées à l’accès et le nettoyage s’exécute toutes les cinq secondes. Un changement d’exercice invalide les reprises. Un arrêt du serveur efface les reprises non persistées. Une consultation ne prolonge jamais la durée initiale.

Le laboratoire limite la mémoire à 32 sessions par borne (96 sur les trois bornes), 128 codes dont au maximum 96 de longue durée. La supervision affiche le volume de trajets longs et le nombre d’accueils, sans liste de préférences. Pour dimensionner la liaison, multiplier le poids moyen d’un JPEG par la cadence réellement atteinte et le nombre de webcams actives. Par exemple, 35 ko × 4 images/s × 2 webcams donnent 280 ko/s cumulés hors en-têtes, dont la moitié sur le réseau pour une seule borne distante. Mesurer le débit réel avant de généraliser.

## Ce qui a été vérifié

- Les [tests de frontalité](../tests/test_attention.py) couvrent le délai exact, le mouvement, la perte de face et les coupures. Les [tests de reprise](../tests/test_reprise.py) utilisent des images unies et des positions simulées, avancent les échéances et contrôlent l’ambiguïté de tenues. Les [tests multi-bornes](../tests/test_transfer_v3.py) couvrent aussi le QR, la persistance et la concurrence.
- Les [tests navigateur](../tests/browser_smoke.py) valident deux profils isolés, l’itinéraire, une seconde reprise puis l’effacement. Un essai complémentaire a utilisé deux processus Chromium, deux webcams virtuelles, une photo de référence de la distribution Matplotlib avec un buste uni simulé et le véritable modèle YuNet. Le second navigateur est passé par un tunnel OpenSSH local sur un port distinct. Le salut a été déclenché une fois par borne, environ 4,9 s après le bouton incluant l’ouverture de la caméra. Les appels à la synthèse vocale ont été comptés par un substitut de test. Aucune écoute sur haut-parleurs.
- Tester encore les dos, passants, enfants accompagnés, groupes, hauteurs de caméra, lunettes, contre-jours et variations du réseau sur matériel autorisé. Relever les salutations manquées, les intempestives, les délais et les erreurs de suggestion sur une série documentée. La maquette ne démontre aucune précision en aéroport public.
