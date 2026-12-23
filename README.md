# RIHLA Aéro

Banc local d’orientation dans un aéroport fictif. Développement initial sur données synthétiques uniquement. La spécification de départ et le carnet de développement se trouvent dans [docs/conception](docs/conception/). Les décisions réelles et les données d’aéroport restent hors de ce dépôt.

## Principes de développement

- Conserver les images sur la borne et distinguer zone, session, vol et itinéraire.
- Une seule décision de trajet pour le plan et le texte. En l’absence de manœuvres validées, ne pas générer d’instruction 3D.
- Préserver la saisie tactile sans connexion à un modèle. Refuser les anciens résultats lors de la fin du parcours.
- Mesurer coût, délai et qualité ensemble avec des échantillons reproductibles. Exclure toute donnée personnelle du dépôt et des journaux.


## Version 0.1.0 · Sprint 0

Le service local FastAPI présente la carte tactile et le simulateur de consommation. Il n’utilise pas de LLM, de caméra ou de service extérieur. Un essai automatisé distinct décode les vidéos, simule une confirmation et interroge la même API. L’écran ne prend pas encore de billets en direct. Les décisions et le backlog de la revue d’origine restent des documents de conception. Le présent fichier indique ce qui est réellement disponible.

### Démarrage sur macOS ou Linux

Depuis la racine du dépôt, avec Python 3.12.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

### Démarrage sous Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

L’installation des paquets nécessite un accès au registre Python ou une copie locale des dépendances. Le fonctionnement est ensuite local. Les essais de ce dépôt ont été menés sous Linux avec les dépendances déjà disponibles.

- [Borne](http://127.0.0.1:8765/) • Paris donne A01 en 29 minutes. Terminer, choisir Séoul, ajouter une pause, puis cocher l’affluence du passage central. Le trajet passe de 30 à 48 puis à 36 minutes et la pause est retirée.
- [Simulateur](http://127.0.0.1:8765/budget/) • modifier le parc, les consommations électriques, les prix et les taux de recours au modèle. Les valeurs sont modifiables et exportables depuis le navigateur. Pour obtenir un fichier autonome, exécuter `python apps/budget/export.py RIHLA_Simulateur.html` avec Python 3.
- [Schéma OpenAPI de la version lancée](http://127.0.0.1:8765/openapi.json) • contrat du banc. Les routes plus larges dans la note de conception sont des objectifs d’intégration ultérieure.

Arrêter le serveur avec Ctrl+C. Pour changer de port, remplacer la commande de démarrage par `python -m uvicorn services.main:app --host 127.0.0.1 --port 8787`. Pour une branche de travail, utiliser par exemple `git switch -c feature/confirmation-billet`. Aucun dépôt distant n’est imposé.

### Contrôles locaux

Avec l’environnement virtuel activé, Python 3.12, Node 24 et FFmpeg disposant du décodeur H.264.

```sh
python -m pip install -r requirements-dev.txt
python -B contracts/verify.py
python -B -m unittest discover -s services/core -p 'test_*.py' -v
node tests/budget.test.cjs
python -B tests/replay.py -v
```

Le test HTTP en mémoire emploie TestClient et httpx. Avec l’environnement utilisé ici, Starlette annonce une migration future vers httpx2. Les tests restent fonctionnels dans les versions vérifiées. Le workflow CI est proposé pour GitHub Actions. Il n’a pas été exécuté sur une plateforme distante.

### Mesures

La [note de consommation](docs/RIHLA_Consommation.pdf) distingue essais logiciels et projections. [Paramètres et résultats par défaut](docs/mesures/projection.json) et [protocole vidéo](benchmarks/video/README.md).

Pour les mesures du serveur, installer psutil avec `python -m pip install psutil==7.2.2`, puis lancer `python -B benchmarks/api.py`. Le test réserve brièvement le port local 18765 et effectue 30 calculs de chauffe puis 1 000 appels successifs. La mémoire du navigateur n’est pas incluse.

```sh
node benchmarks/video/vision.cjs
python -B benchmarks/video/decode.py
```

Le second script exige Linux ou macOS. Les comparaisons du navigateur 3D portent sur le démonstrateur vidéo historique et sont documentées dans le protocole. La 3D ne fait pas partie du nouvel écran tactile.

### Structure

| Dossier | Fonction |
| --- | --- |
| apps/kiosk | Borne tactile HTML, CSS et JavaScript sans compilation |
| apps/budget | Modèle de projection testable dans Node, interface et export autonome |
| services/core | Calcul de parcours, schéma et tests FastAPI |
| packages/vision | Analyse de pixels historique et adaptateur local de cadence |
| fixtures | Programme, graphe, horloge figée et trois MP4 synthétiques |
| contracts | Propositions de schémas, exemples et contrôles |
| docs | Note de dimensionnement, conception initiale, scénarios et mesures |
| tests et benchmarks | Recette locale des trois clips, calcul des coûts et essais de performance |

### Limites de la version

Le graphe et le programme sont figés au 17 juin 2030 à 15 h de simulation. L'API ne persiste pas de session et donne un identifiant par calcul. L’option d’affluence est actionnée manuellement sur la borne de démonstration. Les horaires n’ont aucune valeur opérationnelle. Un vol inconnu ne produit aucun trajet. Pour passer à un flux continu, il restera à traiter l’ouverture, le départ et l’expiration d’une vraie session, à confirmer le candidat à l’écran et à intégrer la remontée indépendante du capteur de couloir.

Les objectifs TypeScript, intégration des commandes d’observation et surveillance des budgets concernent les lots suivants. Les indicateurs publics du calculateur sont des simulations sans données voyageur. Toute utilisation publique ou connexion à un aéroport nécessite une nouvelle validation.

