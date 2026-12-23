# Essai individuel de tranche d’âge apparente

Le programme en ligne de commande peut fonctionner indépendamment de la borne. Il sert uniquement à un adulte volontaire qui teste sa propre webcam dans une pièce privée, sans autre personne dans le champ. Le parcours de navigation et la reprise sur un autre PC fonctionnent sans cet essai.

## Exécution

Depuis la racine du dépôt, avec l’environnement Python du projet activé, préparer les modèles une fois avec Internet.

```sh
python essai_age.py --preparer
```

La préparation télécharge YuNet et le classifieur d’âge dans `local/modeles/` et vérifie taille et SHA-256. Une copie altérée bloque le lancement et reste intacte. Inspecter le fichier concerné, l’écarter puis relancer la préparation.

Fermer les applications qui utilisent la caméra. Se déconnecter du réseau si souhaité. Utiliser un terminal privé sans redirection, journalisation ni partage d’écran. En ajoutant `--volontaire`, vous confirmez être adulte, seul et d’accord pour tester sur vous-même.

```sh
python essai_age.py --camera 0 --volontaire
```

1. Remplacer `0` par l’index de sa propre caméra si nécessaire. Aucun chemin d’image ou de vidéo n’est accepté.
2. Se placer de face, centré, immobile et bien éclairé pendant quatre secondes. Une sortie du cadre ou la détection de plusieurs visages réinitialise l’attente. Ctrl+C permet d’interrompre l’essai.
3. La première observation prête déclenche une seule estimation sur le visage cadré. Le programme libère la caméra et affiche une tranche apparente ou un résultat indéterminé. L’attente est limitée à 30 secondes, hors blocage éventuel du pilote de caméra.

## Option privée dans l’accueil de démonstration

Après la préparation ci-dessus, lancer sur le poste de test privé depuis un shell Linux ou macOS.

```sh
RIHLA_AGE_DEMO=1 python3.12 demarrer.py --demo --accueil
```

Dans **… → Accueil caméra**, un adulte seul peut cocher l’option d’essai de tranche apparente avant de démarrer la webcam. La case est décochée à chaque ouverture. Le mode démo, la variable, le fichier du modèle, YuNet, la vision et la proposition de confort doivent être actifs. Ne pas utiliser ce mode sur une borne ouverte au public.

L’option transmet `age_opt_in=true` avec les trames d’attention au serveur du banc d’essai. Après quatre secondes stables, une seule inférence sur la trame prête peut produire `comfort_hint=true` pour la dernière classe du modèle. La borne propose alors une aide que l’utilisateur peut refuser. Une erreur de lecture du modèle, un score insuffisant ou une autre classe laissent l’accueil standard disponible. La tranche et le score ne sont ni transmis au navigateur ni enregistrés. Le signal ne sert ni au comptage ni aux offres. L’API locale fait confiance à la déclaration du navigateur. Elle ne vérifie ni l’âge ni le consentement de manière indépendante.

La caméra permanente USB ou RTSP n’exécute jamais ce classifieur. En usage ordinaire, activer la proposition universelle ou laisser le visiteur choisir ses options. La détection facultative d’un équipement de mobilité est un circuit distinct.

## Données et limites

Les poids sont relus et vérifiés localement. Dans le programme autonome, la phase caméra ne fait aucun appel réseau. Aucune photo, vidéo, empreinte ou estimation n’est enregistrée par l’outil. Les trames, le tenseur d’entrée et les scores manipulés en Python sont remis à zéro après usage. Les objets de traitement sont libérés à la fin de cet essai unique. Les copies internes éventuelles du pilote, d’OpenCV ou du système ne font pas l’objet d’un effacement certifié. L’affichage peut subsister dans l’historique du terminal.

Le modèle fournit huit catégories discontinues allant de 0–2 à 60–100 ans. Même un adulte peut recevoir une catégorie enfant. La tranche 15–20 couvre des personnes mineures et majeures. Les scores inférieurs à 0,60 ou les visages de moins de 64 pixels de côté sont écartés. Ces seuils expérimentaux ne garantissent aucune précision. La pose frontale estimée ne prouve ni le regard ni la présence d’une personne réelle.

Ne jamais employer cette estimation pour vérifier la majorité, décider de l’accès à un service, personnaliser une publicité, identifier une personne ou retrouver sa session. Pour adapter la navigation, proposer directement des choix tels que les grands caractères ou une aide vocale.

## Vérification et références

```sh
python -m unittest discover -s tests -p test_age_local.py -v
python -m unittest discover -s tests -p test_reprise.py -v
```

Les tests utilisent des données synthétiques. Le chargement et une inférence sur tenseur nul ont également été vérifiés avec OpenCV 5.1.0.95 sur CPU. Ce contrôle valide le fonctionnement technique. La précision sur des personnes et le fonctionnement avec votre webcam restent à évaluer séparément.

- [Fiche ONNX Model Zoo](https://huggingface.co/onnxmodelzoo/age_googlenet) indiquant Apache 2.0, opset 11 et entraînement sur Adience. Révision `0965ebb`, 23 960 165 octets, SHA-256 `fa2a3228e425056aa2b080b3afd3cf607327c86616e952602ed67b5fc16ab356`.
- [Exemple officiel ageClassifier](https://github.com/onnx/models/blob/main/validated/vision/body_analysis/age_gender/levi_googlenet.py) pour l’ordre des classes et le prétraitement. Nous suivons le script qui convertit en RGB, redimensionne à 224 × 224 et soustrait les moyennes 104, 117 et 123. La fiche indique BGR. Cette divergence doit être évaluée sur un jeu autorisé avant de tirer des conclusions de performance.
- [Résultats des variantes GoogLeNet sur Adience](https://github.com/sebastian-lapuschkin/understanding-age-gender-deep-learning-models#result-overview). Ces résultats de recherche ne mesurent pas la précision du présent essai.
