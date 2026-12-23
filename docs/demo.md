# Préparer la démo vidéo de la borne V2

[Accueil](../README.md) · [Liste de tournage](tournage.csv) · [Catalogue de la borne](../fixtures/guidage/catalogue.json) · [Mesures YOLO](mesures/vision-0.3.json)

**Le scénario prêt à jouer ne nécessite ni accès à l’aéroport, ni billet réel, ni caméra physique.** La borne traite les trois sources synthétiques avec OpenCV. Les 48 films de guidage sont des fichiers distincts, calculés à l’avance à partir de la maquette. Ils portent la mention « Simulation ».

## Démarrage sur un ordinateur

Installer Python 3.12, extraire le projet puis ouvrir un terminal dans le dossier contenant `demarrer.py`. Utiliser Chrome ou Edge avec lecture H.264. Le premier lancement installe les dépendances dans `.venv`. La borne et la console fonctionnent sur le même ordinateur.

| Objectif | Windows | macOS ou Linux |
| --- | --- | --- |
| Démo locale avec OpenCV | `py -3.12 demarrer.py --demo` | `python3.12 demarrer.py --demo` |
| Diagnostic avec le modèle entraîné | `py -3.12 demarrer.py --demo --yolo --diagnostic` | `python3.12 demarrer.py --demo --yolo --diagnostic` |
| Démo locale avec le modèle entraîné | `py -3.12 demarrer.py --demo --yolo` | `python3.12 demarrer.py --demo --yolo` |
| Accueil frontal et comptage | `py -3.12 demarrer.py --demo --accueil --yolo` | `python3.12 demarrer.py --demo --accueil --yolo` |

Pour la démo [sur deux postes](deux-pc.md), `--accueil` installe YuNet. Activer ensuite **Accueil caméra** dans le navigateur. Le clip 01 illustre la présence et ne sert pas de test des quatre secondes.

Ouvrir [B01](http://127.0.0.1:8765/), puis [la supervision](http://127.0.0.1:8765/admin/) dans un autre onglet. La clé temporaire est imprimée dans le terminal interactif. Ne pas partager cet écran avec le public. Arrêt par Ctrl+C.

- `--demo` ignore les variables du flux de départs, du modèle de langage externe et de la caméra RTSP. Les vols sont fictifs. La borne ne lance aucun serveur MCP. La voix reste facultative et peut employer un service du navigateur. Pour une démo entièrement locale après installation, ne pas activer la dictée.
- `--yolo` utilise `RIHLA_YOLO_ONNX` si fourni. Sinon il télécharge une seule fois [YOLO11n ONNX](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.onnx) dans `local/modeles/`, vérifie la taille et l’empreinte SHA-256 puis lance le diagnostic. Un autre fichier présent à cet emplacement est conservé et le lancement est refusé. Pour une machine hors ligne, copier le fichier validé au préalable. Les poids restent en dehors de Git.
- L’artefact YOLO11n décrit sa licence comme AGPL-3.0. Examiner les [conditions d’Ultralytics](https://www.ultralytics.com/license) avant diffusion ou exploitation commerciale. Le mode OpenCV par mouvement reste utilisable sans poids.
- Tesseract avec les données `eng` est facultatif pour le texte imprimé. La lecture des codes fonctionne avec ZXing-C++.

## Déroulé de trois minutes

| Action | Résultat attendu |
| --- | --- |
| 1. Dans B01, demander « Comment aller à la zone 1 ? » ou ouvrir Services du terminal, puis Zone 1. | Film de 17 **secondes** vers les formalités. La durée du trajet est de 8 **minutes** dans la maquette. |
| 2. Activer Accessibilité → Trajet sans marches. | Nouveau film par l’Est. Le trajet dure 14 minutes. Le plan et la visite 3D restent consultables. |
| 3. Terminer. Ouvrir Essais vidéo → 02, puis confirmer RX102. | Paris, A01, 29 minutes, marge −13 minutes. Le film correspondant se lance. |
| 4. Terminer et sélectionner Séoul. Puis, dans la console, activer Simuler une forte affluence au centre. | Recalcul de 30 à 36 minutes, passage Est. L’ancien film est arrêté. Désactiver ensuite l’affluence simulée. |
| 5. Choisir Continuer sur une autre borne. Reprendre le code sur [B02](http://127.0.0.1:8765/?kiosk=B02). | Départ depuis les formalités. Le film direct dure 17 secondes au lieu de 27 au départ de B01. Trajet de 22 minutes vers A03. |
| 6. Dans la console, ouvrir Caméras puis démarrer le clip 03 du passage central. | Observer le moteur effectif, les images et l’occupation. Le signal retombe après la fin du clip. Dans Guidage vidéo, contrôler les fichiers disponibles et les variantes. |

Les trois vidéos d’analyse se trouvent dans `fixtures/videos`. Le clip 01 déclenche l’accueil, le 02 contient un code de démonstration, le 03 illustre la charge du couloir. Le scan volontaire au navigateur est le seul circuit qui propose un numéro de vol. YOLO estime la présence de personnes, ZXing lit le code, le calculateur décide du trajet.

## Choix du film et comportement de repli

```mermaid
flowchart TD
    A["Borne de départ et destination"] --> B["Calcul du chemin autorisé"]
    C["Affluence, marches et fermetures"] --> B
    B -->|Refus| D["Retirer le plan et le film"]
    B -->|GUIDE| E{"Même version du plan, même borne et mêmes tronçons ?"}
    E -->|Non| F["Plan et étapes"]
    E -->|Oui| G{"MP4 disponible et lisible ?"}
    G -->|Non| F
    G -->|Oui| H["Film adapté au parcours, de 12 à 37 secondes dans la démo"]
    H -->|Nouveau trajet| B
```

Le serveur compare la suite **ordonnée** des arcs et la destination. La borne ne choisit pas de film à partir d’un nom de ville. Sans correspondance exacte, elle conserve les étapes écrites. Le passage à une autre vue, une nouvelle demande de trajet, un exercice et la fin de session libèrent le lecteur. Si le navigateur bloque le démarrage automatique, appuyer sur Lire. La case **Pilotage → Proposer les films de guidage** permet de désactiver ce mode séparément des caméras.

## Données à fournir pour remplacer la maquette

| Élément | Minimum pour un premier essai sur site |
| --- | --- |
| Origine | Nom de la borne, lieu et sens dans lequel le voyageur regarde. Pour la démo, B01 représente l’accueil. |
| Destination | Nom réel de la zone 1 et étape finale. Ici, « Zone 1 » désigne provisoirement les formalités, à B02. |
| Parcours | Plan validé, embranchements, repères visibles, passages fermés, escaliers et variante sans marches, durées mesurées. |
| Film | Une vidéo autorisée par trajet, de préférence sans passagers reconnaissables, depuis le point de vue du voyageur. Format paysage 16:9, MP4 H.264, 7 à 45 s, 40 Mio maximum, sans audio. Recommandation de 24 ou 30 images/s. |
| Borne physique | Système d’exploitation, taille et résolution de l’écran, CPU, RAM, GPU éventuel, caméra USB ou flux IP d’essai autorisé. |
| Essai avec billets | Utiliser les [billets fictifs](http://127.0.0.1:8765/tickets/). Un échantillon synthétique du format local suffit pour étendre la recette. |

Pour la première substitution, mettre le film dans `local/guidage/b01-zone1-direct.mp4` et le détour dans `local/guidage/b01-zone1-east.mp4`. Créer les dossiers si nécessaire. Relancer le diagnostic, puis vérifier la console. Le libellé `local` identifie un remplacement. Un fichier local illisible supprime la vidéo de ce trajet au profit du plan. Les autres trajets restent simulés. Les noms et repères des 48 films figurent dans [le CSV](tournage.csv).

Cette substitution présuppose que les étapes et les durées correspondent à la maquette. Si le plan du site est différent, adapter le graphe et le catalogue ensemble avant toute présentation sur place. Les films livrés portent une signalétique française. Les boutons et les étapes textuelles sont disponibles en français, anglais, arabe, espagnol et darija.

## Vérifier des caméras physiques

Après installation, utiliser l’interpréteur du projet. Sous Windows, remplacer `.venv/bin/python` par `.venv\Scripts\python.exe`. Fermer toute application qui utilise déjà la caméra.

```sh
.venv/bin/python verifier_demo.py --camera usb
.venv/bin/python verifier_demo.py --camera rtsp
```

Ces commandes demandent une image et libèrent le périphérique. Le premier test utilise `RIHLA_USB_INDEX` (0 par défaut). Le second nécessite `RIHLA_RTSP_URL` configurée sur la machine. Garder les identifiants hors du dépôt, des documents et du chat. Pour activer ensuite RTSP dans la console, démarrer sans `--demo` et laisser les variables FIDS et LLM absentes. Le navigateur peut utiliser une webcam à la demande sur la page locale. Tester une seule application par périphérique.

## Périmètre vérifié

Sur l’environnement de développement, le modèle YOLO11n a traité 117 images, une sur cinq des trois clips, sans repli. Le temps médian mesuré était de 108,3 ms et le p95 de 235,3 ms avec deux fils OpenCV, hors décodage et scan. Ce résultat dépend de la machine. Il ne mesure ni la précision du comptage ni la latence complète de la borne.

Le contrôle du catalogue explore 25 320 situations sur l’horaire fictif de référence. Les 21 164 guidages ont un film correspondant. Les 4 156 autres cas ne doivent pas en lancer, y compris le cas d’un visiteur déjà arrivé. Le test recommence avec une marge plus longue pour atteindre les 48 variantes. Ces combinaisons font partie des contrôles Python. [Cas de test](../tests/test_guidance.py) · [Recette navigateur](../tests/browser_smoke.py).

Les films sont préenregistrés. Pour en générer de nouveaux depuis la scène de maquette, utiliser un environnement de développement avec FFmpeg et Chromium puis `python tools/guidage/build.py --out local/rendus` depuis la racine du dépôt. Vérifier les panneaux et les directions avant d’installer des fichiers. La régénération n’est jamais nécessaire pour démarrer la démo.
