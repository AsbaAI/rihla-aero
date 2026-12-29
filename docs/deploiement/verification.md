# Vérifications reproductibles

[Retour au dossier](README.md) · [Scénarios terrain](modeles/recette.csv) · [Procédures de reprise](exploitation.md)

Ce relevé rattache les essais au logiciel multimédia de base `49fcee2`, au kit plan `8b8183f` et aux gabarits de ce dossier. Le résultat d’un essai local n’atteste ni la disponibilité d’un fournisseur externe ni la sécurité d’un parcours physique.

| Essai réalisé en environnement isolé | Résultat observé |
|---|---|
| Contrats et régression multimédia | 5 observations et 7 décisions conformes, 8 exemples invalides rejetés. 9 tests du moteur, 355 tests de la suite principale et 3 tests de relecture réussis |
| Paquet plan extrait hors du dépôt | Construction, `--check` et `--probe` réussis. 13 tests d’intégration réussis. Chromium a validé orientation, accessibilité, arabe, aide et perte du flux |
| Dépendances locales | Deux environnements virtuels Python 3.12 propres, installation avec `--no-index` depuis les roues préparées, `pip check` réussi pour les deux |
| Borne interactive avec poids vérifiés | Sonde `fichiers` réussie. Sur B01, B02 et B03, question synthétique sur les toilettes, contrôle du trajet sans escalier et fermeture de la session |
| Kit plan tactile | Sonde `plan` réussie sur B01. Une révision obsolète échoue comme prévu. Le trajet fictif vers la pharmacie dure 3 minutes en standard et 5 minutes sans escalier |
| NGINX 1.26.3 en boucle locale | `nginx -t` réussi avec certificats éphémères. Sur le port de test 18443 vers 8765, HTTP 400 sans certificat, 200 avec certificat, 404 sur `/admin/` |
| Rupture du simulateur de départs | RX101 disponible sur la copie adaptée à A03, puis HTTP 503 après expiration du cache, aucun départ et `guide` vers le point d’aide |
| Unités Linux | Vérification statique `systemd-analyze --user verify` sur copies avec chemin de l’interpréteur temporaire. Pas d’installation système ni de démarrage réel par systemd |

Les poids et les certificats privés ne sont pas inclus dans Git. Les téléchargements initiaux des modèles, l’OS de la borne, sa PKI, le pare-feu, la révocation, les capteurs, le bruit réel, le fournisseur IA, les départs du site, le redémarrage système et la restauration sur le matériel cible restent à qualifier. Les essais de cette page ne remplacent pas la [décision d’ouverture](qualification.md).

## Contrôler le dépôt multimédia

Depuis la racine du dépôt sous Python 3.12, avec Node, FFmpeg et Tesseract anglais. Utiliser un environnement de test séparé et sans secret. La [validation GitHub](../../.github/workflows/tests.yml) précise les scénarios supplémentaires de navigateur et leurs prérequis.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -B contracts/verify.py
.venv/bin/python -B -m unittest discover -s services/core -p 'test_*.py'
.venv/bin/python -B -m unittest discover -s tests -p 'test_*.py'
.venv/bin/python -B tests/replay.py
git diff --check
```

Pour une modification documentaire isolée, lancer `python3.12 -B -m unittest discover -s tests -p 'test_doc*.py'`. Régénérer les [schémas](architecture.md#mettre-à-jour-les-dessins) après un changement de flux et contrôler les rendus.

## Contrôler le kit distinct

Depuis le répertoire source de la [révision du kit](plan.md), dans un environnement de test avec les dépendances d’intégration, Playwright et Chromium. Le paquet distribué ne contient pas la suite de développement.

```bash
python -B tools/package_integration.py
python -B -m unittest discover -s tests -p test_integration.py
RIHLA_BROWSER=/usr/bin/chromium python -B tests/browser_integration.py
```

## Contrôler une instance sans données de visiteurs

Le [script de contrôle](../../deploy/verifier.py) accède exclusivement aux ports locaux fixes. Une erreur provoque un code de sortie non nul. Il ne valide pas les périphériques, la confiance TLS ou le contenu physique du site.

| Commande depuis le répertoire du lot avec son interpréteur Python | Condition préalable |
|---|---|
| `.venv/bin/python -B deploy/verifier.py fichiers` | Variables du modèle [borne](../../deploy/borne.env.example) chargées par l’unité, profils distants absents et trois modèles présents |
| `.venv/bin/python -B deploy/verifier.py borne --kiosk B01` | Multimédia en écoute sur 8765. Le test ouvre une session synthétique puis la ferme |
| `.venv/bin/python -B deploy/verifier.py plan --kiosk B01 --revision exemple-fictif-01` | Kit sur 8770 avec [configuration plan](../../deploy/plan.env.example), départs désactivés et sélecteur local |
| `.venv/bin/python -B deploy/verifier.py plan --revision recette-flux-02 --source fids` | [Essai hybride](hybride.md) en cours. Ajouter `--selector ready` uniquement pour le sélecteur activé |

Avec un plan personnalisé, passer l’identifiant et la révision du procès-verbal. Une révision obsolète doit faire échouer le contrôle. Conserver les résultats agrégés et l’identifiant du lot testé dans le registre privé.

## Remettre une copie hors ligne

Avec Git, Python 3.12 et Pandoc 3, exécuter depuis la racine du dépôt après le commit. Le [générateur](../../tools/export_guide.py) lit les guides et schémas du commit courant. Les liens vers le code et les fichiers téléchargeables pointent vers cette même révision GitHub. Choisir un chemin de sortie neuf hors du dépôt.

```bash
SORTIE=$(mktemp -d)
python3.12 -B tools/export_guide.py "$SORTIE/NOURIA.html"
git archive --format=zip -o "$SORTIE/sources.zip" HEAD README.md docs deploy tools/export_guide.py \
  control-center/README.md apps/terminal/vendor/README.md benchmarks/video/README.md
echo "$SORTIE"
```

Le HTML se lit sans réseau. Les sources contiennent notamment les modèles vierges. Pour installer le logiciel, utiliser le dépôt complet et les lots préparés selon le [guide sur site](sur-site.md).
