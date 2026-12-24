# Validation du projet livré

Essai local du 24 décembre 2026 sous Linux avec Python 3.12, Node 24, FFmpeg et Chromium sans interface graphique.

- 20 tests Python passés. Neuf pour les décisions métier, trois pour les fichiers et le catalogue de l’avatar, cinq pour l’adaptateur de rendu simulé et trois pour la relecture de vidéos synthétiques.
- Schémas, vérification syntaxique des scripts et tests du budget validés. Les requêtes du banc utilisent uniquement des vols fictifs.
- Ouverture du studio en fichier local et par HTTP, chargement des 20 images et passage au clavier à la pose suivante vérifiés.
- Parcours navigateur vérifié en 1366 × 768, 390 × 844 et 1080 × 1920. Accueil simulé, trois vols, ajout d’une pause, affluence, fin de session, panne de calcul et média absent. Un WebM synthétique de test a servi à vérifier la lecture et son interruption lors du choix d’un vol. Aucun clip d’avatar parlant n’a été produit. [Capture ordinateur](borne.png) et [capture mobile](mobile.png).
- À tester sur le matériel cible, la voix, les lèvres, la stabilité de l’identité, les gestes, la latence, la caméra et le fonctionnement sur deux PC. Le rendu Ditto et le décodage du futur MP4 sonore ne sont pas validés. Les essais de fenêtre ne remplacent pas des essais sur borne physique.

## Rejouer les contrôles

Dans un environnement Python activé, à la racine du projet, avec Node 24 et FFmpeg dans le PATH, exécuter les commandes suivantes.

```sh
python -m pip install -r requirements-dev.txt
python -B tools/check.py
```

La vérification du navigateur lance et arrête son propre serveur. Libérer le port 8765 avant de la lancer. Avec un navigateur déjà installé, on peut définir CHROMIUM_PATH avec le chemin de son exécutable et omettre la deuxième commande.

```sh
python -m pip install playwright
python -m playwright install chromium
python -B tests/browser_avatar.py
```

Les installations peuvent nécessiter un accès Internet. Le test du navigateur substitue les métadonnées du lecteur et le clip au niveau de la page pour simuler plusieurs situations indépendamment du contenu local. Les versions installées de Starlette et httpx émettent un avertissement d’obsolescence de TestClient. Les assertions passent.
