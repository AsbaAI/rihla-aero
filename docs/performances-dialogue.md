# NourIA Live · Mesures du dialogue

Pour la version iPhone, voir les [mesures et limites actuelles](recette-voix.md). Les tableaux historiques ci-dessous utilisent la révision Git `946bb3e` comme référence. Les mesures sont locales, sur la même machine Linux. Elles ne représentent pas la latence du réseau mobile, le réveil de Render ni la qualité d'un micro installé en aérogare.

## Temps de réponse

| Mesure | Avant | Après |
| --- | ---: | ---: |
| Premier texte reçu pour une salutation, modèle simulé à 400 ms | 466 ms | 56 ms |
| Réponse complète pour la même salutation | 466 ms | 422 ms |
| Début d'une phrase, par blocs de 20 ms | 100 ms | 80 ms |
| Silence avant envoi, phrase continue | 380 ms | 320 ms |
| Silence après un oui bref | 220 ms | 200 ms |
| Fin de phrase après une hésitation de 240 ms | 540 ms | 560 ms |
| Interruption pendant une annonce bloquée | Indisponible | 446, 452 et 467 ms |

Les deux premières lignes mesurent la médiane de dix échanges HTTP sur une connexion réutilisée, après une requête de préparation. Le modèle simulé ajoute le même délai aux deux versions. Le gain principal vient du premier fragment approuvé envoyé avant la fin du calcul. Seules les formulations qui commencent par une phrase commune profitent de ce mécanisme. Les temps de chargement, de lecture et de synthèse ne font pas partie de cette mesure.

Le test du détecteur utilise des blocs d’énergie à 48 kHz. Pour un fond constant à 0,012 RMS, l'ancienne version détectait le fond 900 ms avant la phrase et ne signalait aucune fin dans la seconde suivante. La nouvelle a attendu la phrase, avec une détection en 80 ms et une fin en 320 ms. Le délai volontairement plus long après hésitation limite les coupures. Ces essais ne mesurent pas la séparation de deux personnes qui parlent simultanément.

L’interruption est chronométrée entre le lancement d’un extrait enregistré du dépôt dans une piste virtuelle Chromium et l’annulation de la synthèse bloquée. Elle inclut la lecture de l’extrait, le traitement du navigateur et la détection vocale. Dans les trois essais, la seconde phrase n'a pas repris et une correction orale a empêché le départ du guidage.

## Whisper Tiny multilingue quantifié

Chaque extrait français du projet passe six fois dans chaque version, en alternant leur ordre. Un seul fil de calcul, modèle déjà chargé. Durées médianes du décodage final uniquement. Pas de concurrence avec les aperçus pendant ce test.

| Extrait | Durée | Avant | Après |
| --- | ---: | ---: | ---: |
| Accueil original | 2,21 s | 611 ms | 430 ms |
| Gauche | 3,43 s | 649 ms | 456 ms |
| Droite | 3,55 s | 545 ms | 436 ms |
| Scan | 3,66 s | 614 ms | 572 ms |
| Café | 4,28 s | 647 ms | 563 ms |
| Départ | 5,32 s | 897 ms | 767 ms |

La fenêtre a été réduite uniquement pour les extraits de 1,6 à 3,6 secondes. Au-delà, les variations observées peuvent venir de la charge de la machine. Une fenêtre encore plus courte a provoqué une répétition sur l'annonce du café. Les versions retenues font encore des erreurs sur les mots de l'accueil et du scan. Le test ne mesure pas un taux d'erreur sur des voyageurs réels.

## Reproduire les mesures

Utiliser le même environnement Python 3.12 avec les dépendances de développement et de voix, le modèle local déjà préparé, FFmpeg, Git et Node 24. Depuis la racine de la version modifiée, avec un nouveau sous-dossier dans `local`, exécuter les commandes suivantes.

```sh
mkdir -p local/reference-946
git archive 946bb3e | tar -x -C local/reference-946
node benchmarks/voice.mjs 946bb3e
python -B benchmarks/whisper_latency.py local/reference-946/services/terminal/speech.py
(cd local/reference-946 && python -B ../../benchmarks/dialogue.py)
python -B benchmarks/dialogue.py
python -B tests/browser_interactive.py
```

## Vérification sur borne

Utiliser des volontaires et des billets fictifs. Vérifier en français puis en darija les interruptions à plusieurs volumes, la prise de parole après une hésitation, une annonce de vol voisine et deux personnes côte à côte. Chronométrer la première réponse audible et les faux déclenchements. Vérifier que le micro s’arrête au départ du passager. La connexion au fournisseur réel nécessite la [configuration privée](hebergement-render.md#modèle-facultatif).
