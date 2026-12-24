# RIHLA | رحلة

**Projet d’intégration de l’hôtesse virtuelle à la borne aéroportuaire.** La base est le code du Sprint 0. Le prototype joint réagit aux décisions de trajet avec des photos et du texte. Il sait aussi lire une vidéo d’accueil locale si elle est disponible.

![Borne intégrée sur ordinateur, trajet simulé vers Séoul](docs/borne.png)

## Essayer en deux minutes

Après extraction, ouvrir [le studio](avatar/index.html) dans un navigateur. Les 20 originaux, les touches fléchées et les séquences fonctionnent localement. La lecture fait défiler les poses. La [planche PDF](avatar/RIHLA_20_poses.pdf) et le [guide des gestes](avatar/Sequences.txt) indiquent les transitions à produire.

Pour la borne interactive, ouvrir un terminal dans le dossier qui contient start.py. Utiliser Python 3.12. La première installation des dépendances exige un accès au registre Python ou un cache disponible.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

**macOS et Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

Ouvrir [la borne locale](http://127.0.0.1:8765/). Choisir **Simuler une présence** puis attendre quatre secondes. Sélectionner Séoul, ajouter la pause, activer l’affluence et terminer. Utiliser Ctrl+C pour arrêter le serveur. Le bouton de présence simule le délai sans activer de capteur.

## Ce que contient le projet

| Emplacement | Usage |
| --- | --- |
| [MISSION_CODEX.md](MISSION_CODEX.md) et [AGENTS.md](AGENTS.md) | Travail à poursuivre et critères de validation |
| apps/kiosk | Écran actif. Le contrôleur de guidage et le lecteur d’avatar sont séparés |
| services/main.py et services/core | Serveur FastAPI, médias locaux et calcul d’itinéraire |
| avatar/PNG et avatar/poses.json | 20 originaux numérotés, chemins, dimensions et empreintes |
| avatar/media | Emplacement réservé au clip local |
| tools/render_portrait.py | Adaptateur facultatif pour un rendu Ditto hors ligne |
| references | Vidéo de la démo 0.3 et sources du MVP antérieur pour comparaison |
| docs/SPRINT_0.md | Notice d’origine du Sprint 0, conservée pour le contexte |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Résultats, commandes de vérification et limites |

La démo 0.3 est un enregistrement. Le code disponible du Sprint 0 fournit le calcul et le plan. Si le dépôt de la version 0.3 ou d’une version ultérieure est disponible, intégrer le composant à cette branche en conservant ses écrans et ses tests. Le MVP historique dans references ne sert pas la borne actuelle.

## Essayer une vidéo parlante

Le chemin le plus court consiste à placer un clip d’accueil autorisé dans `avatar/media/accueil.mp4`, puis à recharger la page. Le bouton **Lire l’accueil** apparaît. Préférer un plan fixe vertical 4:5 de 5 à 10 secondes, H.264 avec piste AAC. Utiliser la phrase de [la fiche média](avatar/media/README.txt). Le lecteur interrompt les clips bloqués, indisponibles ou trop longs. Aucun fichier de voix brute ne doit être placé dans les répertoires web.

Pour un essai local à partir de la photo 01, utiliser l’environnement Python de [Ditto](https://github.com/antgroup/ditto-talkinghead), déjà installé dans un dossier voisin avec ses modèles PyTorch, FFmpeg et ffprobe. Vérifier la provenance et les conditions d’usage du modèle, de ses dépendances et de la voix. Dans le projet, placer une voix autorisée au format WAV PCM dans `local/accueil.wav`. Depuis la racine et avec l’interpréteur de Ditto actif, exécuter les deux commandes ci-dessous.

```sh
python tools/render_portrait.py --ditto ../ditto-talkinghead --wav local/accueil.wav --clip accueil --dry-run
python tools/render_portrait.py --ditto ../ditto-talkinghead --wav local/accueil.wav --clip accueil
```

Le premier contrôle vérifie les fichiers et outils. Le second appelle le dépôt local, vérifie la présence et la durée des pistes, puis dépose le MP4. Le dossier Ditto doit être inscriptible. L’option `--replace` permet de remplacer un rendu voulu. Si les poids sont ailleurs, utiliser `--data-root` et `--cfg`. Le lecteur attend un clip de moins de 15 secondes. Ce rendu par lot reste à vérifier avec une voix et un GPU compatibles.

## Périmètre

Simulation locale sur des vols fictifs. Les photos contiennent le décor de l’aéroport. Les mots et les gestes ne sont pas encore générés en temps réel. La borne n’ouvre ni caméra ni micro, et ne traite aucun billet réel. Le portrait, le texte et le plan restent utilisables sans GPU. Le serveur écoute uniquement sur la machine locale.
