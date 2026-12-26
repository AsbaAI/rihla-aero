# NourIA Aéro · 0.5.0-dev

Borne multilingue de guidage aéroportuaire. Un passager choisit sa langue et sa destination, présente un billet fictif ou pose une question. NourIA calcule le trajet, explique la marge avant l’embarquement et ouvre un film local de 12 à 37 secondes selon le nombre de tronçons. Dans le film et la visite 3D, NourIA marche dans le sens des flèches et salue à l’arrivée. Des échanges comme « Comment allez-vous ? » ou « Merci » préservent la lecture et le trajet. Le plan reste accessible.

**Recette du dialogue** · [Périmètre de NOURIA et règles du LLM](docs/agents.md#dialogue-interactif) · [Essais de proximité](docs/gestes-et-maillots.md#scènes-à-contrôler-avant-une-recette-sur-site). Exécuter `python tools/airport_report.py dist` pour générer les 30 questions-réponses de référence en HTML et JSON.

**Ce laboratoire utilise un terminal fictif.** Les vols, portes, manœuvres et durées servent à la démonstration. Aucun service d’urgence ni système d’exploitation aéroportuaire réel n’est relié par défaut. Ne pas utiliser ces indications pour un déplacement sur site.

[Essayer NourIA V2](docs/rihla-v2.md) · [Flèche de départ](docs/guidage-v2.md) · [Maillots et gestes](docs/gestes-et-maillots.md) · [Bons et caisse](docs/commerce.md)

[Accueil NourIA Live et voix](docs/borne-immersive.md#rendu-et-voix) · [Tester le micro, la conversation, la caméra et le guidage](docs/demo-interactive.md) · [Étalonner l’accueil mains libres](docs/proximite.md) · Profil privé pour téléphone et ordinateur avec OpenCV, YOLO et Whisper optionnels.

[Déployer depuis GitHub sur Render Free](docs/hebergement-render.md) · Choisir `render-private.yaml` pour l’essai personnel avec micro et caméra. Le fichier `render.yaml` ouvre la simulation publique sans capteurs.

## Préproduction sur une borne de recette

[Installer et tester le profil d’intégration](docs/integration.md). Ce serveur local séparé accepte un plan versionné par site et un flux de départs facultatif. Il n’expose ni le laboratoire ni ses vols. Le kit de recette se prépare depuis la racine du dépôt avec `python tools/package_integration.py`. L’archive contrôlée se trouve dans `dist/NOURIA-integration.zip`. La mise en service publique reste à valider avec l’exploitant.

## Trois bornes, un trajet

[Guide du pilote et des modes](docs/pilote.md) · [Accueil simplifié local](http://127.0.0.1:8765/?view=passenger) · [Lancer la démo de 60 secondes](http://127.0.0.1:8765/demo/#start)

Le mode `passenger` garde la voix, le clavier, le scan, l’aide et l’accessibilité en premier plan. Les services et les départs se trouvent dans **Autres options**. Le mode `presentation` ajoute la démonstration et le choix de la borne. Le mode `lab` garde les outils d’essai. Les trois utilisent la carte de simulation.

## État de la version candidate

Le développement de la version finale peut commencer sur le banc d’essai. Les données de site, la prise en charge humaine et les essais matériels restent à valider avant toute ouverture au public.

[Audit et décisions de livraison](docs/audit-parcours.md) · [Flux passager avec schémas](docs/parcours.md) · [53 scénarios rejouables en JSON](tests/fixtures/parcours.json) · [Panneau multisectoriel indépendant](control-center/README.md)

Essayer « Quel est le prochain vol pour Paris ? », « Toilettes et salle de prière » puis « Je ne trouve plus mon enfant ». Le premier parcours indique l’embarquement et attend un choix, le deuxième demande quel lieu afficher, le troisième donne priorité au personnel sur place. Le bouton d’assistance ne déclenche aucun appel réel.

## Essayer le nouvel accueil

Lancer `python3.12 demarrer.py --demo` ou `py -3.12 demarrer.py --demo` sous Windows. Ouvrir [la borne B01](http://127.0.0.1:8765/). Dans le menu **…** en bas de l’écran, choisir **Simuler une arrivée** pour entendre NourIA et voir le salut. La touche d’agrandissement voisine ouvre le plein écran. Une source de présence configurée peut déclencher automatiquement le même accueil.

Demander « Je veux scanner mon billet » ou saisir « RX101 sans escaliers ». Le lecteur demande confirmation du vol avant le guidage. [Configuration de la borne immersive, lecteur USB et recette](docs/borne-immersive.md).

Pour essayer les [scénarios d’avance et de retard](docs/borne-immersive.md#temps-disponible-et-choix-du-passager), choisir **RX101** et dire « Un petit café », « Je préfère attendre ici » ou « Visiter la boutique Atlas ». La remise familiale de 10 % est simulée. Choisir **RX102** pour entendre l’alerte et voir le trajet direct.

## Démo avec OpenCV et YOLO11n

Avec Python 3.12, lancer `py -3.12 demarrer.py --demo --yolo --accueil` sous Windows ou `python3.12 demarrer.py --demo --yolo --accueil` sous macOS et Linux. Le premier lancement récupère les dépendances et les deux modèles. Retirer `--yolo` pour utiliser la détection de mouvement. La démo utilise les vols fictifs et ne se connecte à aucun système aéroportuaire.

Ouvrir [B01](http://127.0.0.1:8765/), demander **« Comment aller à la zone 1 ? »**, puis activer le trajet sans marches. La vidéo du passage Est remplace celle du centre. Les 48 films du catalogue sont simulés.

[Déroulé, prérequis et diagnostic](docs/demo.md) · [Liste de tournage pour le site](docs/tournage.csv) · [Mesures de vision](docs/mesures/vision-0.3.json)

## Accueil et reprise sur deux PC

Dans le menu **…**, activer **Accueil caméra** pour tester séparément la frontalité avec YuNet. Après quatre secondes de face, l’avatar demande « Bonjour, comment puis-je vous aider ? ». Demander RX101, puis **Continuer sur une autre borne**. Le code court reste le choix par défaut. L’option multi-borne, valable une heure, ajoute le son, l’affichage et, sur accord distinct, deux couleurs de la tenue. Un indice de tenue peut proposer la reprise. Seul le code l’ouvre.

Le PC 1 exécute NourIA. Le PC 2 lance `py -3.12 lancer_b02.py demo@PC1` sous Windows en remplaçant le compte et l’hôte par ceux du PC 1. Il faut un accès SSH autorisé. Pour faire le test sur un seul ordinateur, ouvrir B01 et B02 dans deux profils du navigateur.

[Installer et tester les deux postes](docs/deux-pc.md) · [Flux caméra et métadonnées](docs/accueil.md) · [Essais volontaires d’âge en laboratoire](docs/age.md)

## Résumé et documents de référence

| Pour comprendre… | Fichier à ouvrir |
| --- | --- |
| Le parcours du voyageur, les calculs de marge et la reprise B01 → B02 → B03 | [Flux de fonctionnement](docs/parcours.md) |
| Publier un match et son QR, régler l’IA et suivre les passages | [Console administrateur](docs/console.md) |
| Qui prend chaque décision, les métadonnées vidéo et les limites du LLM | [Flux des agents, API et MCP](docs/orchestration.md) |
| Ce que chaque rôle doit pouvoir faire et comment le vérifier | [33 user stories testées et 6 sujets avant pilote](docs/user-stories.md) |
| Les anomalies corrigées, les preuves et les limites du laboratoire | [Audit actuel](docs/audit-parcours.md) · [Archive 0.2.1](docs/revue.md) |
| Comment faire tourner le système et paramétrer ses connecteurs | [Exploitation](docs/exploitation.md) · [Vision](docs/vision.md) · [Agents](docs/agents.md) |

```mermaid
flowchart TD
    A["Question du visiteur"] --> R["Routeur local et garde-fous"]
    R -->|Plusieurs choix proposés| Q2[Choix explicite du vol ou du service]
    Q2 --> V
    R -->|Besoin identifié| V["Vol ou lieu"]
    R -->|Assistance| H["Personnel sur place, exercice local"]
    B["Sélection tactile ou billet confirmé"] --> V
    V --> M["Calculateur de trajet"]
    F["Programme de vols"] --> M
    C["Affluence et fermetures"] --> M
    M -->|GUIDE| P["Vidéo, plan et visite 3D"]
    M -->|SELECT ou BLOCK| D["Clarification ou retrait du plan"]
    P -->|QR ou code à B02 ou B03| M
```

**Exemple rapide.** À 15 h sur le plan fictif, la borne B01 propose 30 min pour rejoindre A03 vers Séoul. Avec un détour au café, le trajet prend 48 min. Pour Paris, la marge après réserve est de −13 min et la borne privilégie le trajet direct vers A01.

La recette de la branche V2 couvre le moteur, les services, l’interface et le panneau indépendant. Le [bilan détaillé](docs/audit-parcours.md) précise les conditions de vérification. Un contrôle d’inférence est ignoré si les poids ne sont pas présents. Le contrôle des films explore 25 320 situations par programme horaire, sur deux jeux de données. Les tests navigateur, la lecture de la webcam virtuelle, les contrôles JavaScript et les scénarios de vols dynamiques complètent la validation. [Consulter GitHub Actions](https://github.com/AsbaAI/rihla-aero/actions).

L’accueil 3D utilise Three.js en local. Les aperçus de la version 0.4 restent dans le dossier `docs/apercus` pour référence.

## Essai sur ordinateur

Installer Python 3.12, puis ouvrir un terminal dans le dossier extrait du projet. Le premier lancement crée un environnement isolé et télécharge les dépendances. Conserver le terminal ouvert.

| Système | Démarrage |
| --- | --- |
| Windows | Double-clic sur [RIHLA_Windows.cmd](RIHLA_Windows.cmd) ou `py -3.12 demarrer.py` |
| macOS | [RIHLA_Mac.command](RIHLA_Mac.command) ou `python3.12 demarrer.py` |
| Linux | `python3.12 demarrer.py` avec le module venv installé |

Ouvrir [la borne B01](http://127.0.0.1:8765/) dans Chrome ou Edge. Les autres écrans utilisent le même processus local. Arrêter le serveur avec Ctrl+C. Pour vérifier les dépendances sans lancer de serveur, utiliser `python demarrer.py --check`.

| Écran | Utilisation |
| --- | --- |
| [B01 · Accueil](http://127.0.0.1:8765/) | Départs, services, caméra, langue, voix et trois vidéos |
| [B02 · Formalités](http://127.0.0.1:8765/?kiosk=B02) | Reprise du trajet plus loin sur la carte |
| [B03 · Galerie B](http://127.0.0.1:8765/?kiosk=B03) | Reprise directe ou après B02, porte B04 à 5 min sur le plan simulé |
| [Billets d’essai](http://127.0.0.1:8765/tickets/) | Imprimer un QR de test ou l’afficher sur un autre écran |
| [Supervision](http://127.0.0.1:8765/admin/) | Utiliser la clé indiquée dans le terminal au démarrage interactif |
| [Consommation](http://127.0.0.1:8765/budget/) | Estimations en kWh et en MAD avec hypothèses réglables |
| [API](http://127.0.0.1:8765/docs) | Contrats HTTP, [schéma JSON local](http://127.0.0.1:8765/openapi.json) |

Les liens locaux fonctionnent sur l’ordinateur qui exécute le serveur. Le dépôt GitHub seul ne lance aucune borne. L’interface peut fonctionner sans compte cloud après installation. L’affichage interactif de la documentation Swagger utilise des ressources distantes. Le schéma JSON reste disponible hors ligne.

## Démonstration en cinq minutes

1. À B01, choisir Séoul, puis **Visite 3D**. L’itinéraire vers A03 prend 30 min. Choisir **Un café** donne 48 min, dont 10 min au café. Le calcul réserve 20 min avant l’embarquement.
2. Terminer, puis ouvrir **… → Essais vidéo → 02**. Les pixels du billet produisent le candidat RX102. Confirmer Paris pour obtenir A01, 29 min de trajet et une marge nette de −13 min. Le message indique une marge insuffisante. Le clip 01 teste la présence et le 03 le détour vers Séoul en 36 min.
3. Activer **Scanner un billet ou ticket**, autoriser la webcam et cadrer un seul [QR d’essai](http://127.0.0.1:8765/tickets/). Vérifier le vol proposé et le confirmer. La caméra s’arrête après lecture ou fermeture. La sélection manuelle reste disponible. Le lecteur de codes utilise ZXing-C++. La lecture de texte requiert en plus Tesseract avec la langue eng.
4. Essayer « Où est la porte A03 ? », « Where is the prayer room? » et « فين كاين القطار؟ ». Le micro demande une action volontaire. Le salut et la consigne de scan sont préenregistrés. Les réponses variables et le micro utilisent les fonctions Web Speech de l’appareil et peuvent solliciter le service du navigateur. Pour un essai strictement local, ne pas activer la voix.
5. Sur RX101, activer **Accessibilité → Trajet sans marches** puis **Continuer sur une autre borne**. Noter le code et ouvrir B02. La reprise recalcule 22 min de trajet depuis les formalités. Un code court à six chiffres fonctionne une seule fois. Le voyageur peut choisir un code réutilisable à douze chiffres. Les deux ont un QR équivalent et expirent au bout d’une heure.
6. Depuis la console, démarrer le capteur **Passage central → 03** pendant un trajet à B01. Observer le recalcul automatique et le retour au trajet initial. Tester aussi le message d’accueil, le match et la file d’assistance. Toute alerte est un exercice.

![Guidage en perspective jusqu’à A03, avec consignes et étapes](docs/apercus/parcours.webp)

## Capacités et limites

| Module | Fonction livrée | À valider ou fournir |
| --- | --- | --- |
| [Vision](docs/vision.md) | Webcam navigateur en miroir, OpenCV USB ou RTSP, MP4, mouvement, occupation, flux estimé, reconnexion | Pilotes physiques, angle et éclairage, évaluation sur site. Modèle ONNX de démonstration sur demande ou fichier compatible de l’exploitant. |
| Billet | QR, Code 39, PDF417, extraction d’un vol BCBP simple, OCR facultatif | Billets de test seulement. Aucune vérification d’identité, d’authenticité ou de droit d’embarquer. |
| [Agents](docs/agents.md) | Français, anglais, arabe, espagnol et darija, messages contrôlés, classification facultative par LLM | Vérification linguistique terrain et fournisseur autorisé. Le LLM ne décide jamais de la porte. |
| Plan et animation | Graphe orienté, deux bornes, trois portes, cinq services, zone 1, 48 films, fermetures et pauses | Scènes pédagogiques en perspective calculée. Il manque la cartographie homologuée et les temps du site. |
| [Connecteurs](examples/airport_feed.py) | Serveur MCP stdio, flux HTTP normalisé, sept scénarios de vols | Adaptateur et accès de l’exploitant pour le système d’information réel. |
| [Supervision](docs/console.md) | Profils locaux, catalogue des matchs, QR, suggestion de maillot, réglages des agents, flux par zone et CSV | Un seul processus. Historique de 60 minutes en mémoire. Billetterie, scores et relais humain réels restent à raccorder. |

La reprise ne compare aucun visage. L’option tenue se limite à deux couleurs. La borne ne déduit pas l’âge, l’origine ou le handicap. Le visiteur choisit ses préférences. L’aide écrite et les boutons complètent la voix. La traduction automatique de la langue des signes et la recherche de personnes par vidéo ne sont pas implémentées.

## Développement

Dans un environnement Python 3.12 activé, installer aussi Node.js 24, FFmpeg avec H.264, Chrome ou Chromium, et Tesseract avec les données eng pour la recette OCR.

```sh
python -m pip install -r requirements-dev.txt
python -B contracts/verify.py
python -B -m unittest discover -s services/core -p "test_*.py" -v
python -B -m unittest discover -s tests -p "test_*.py" -v
python -B tests/replay.py -v
node tests/budget.test.cjs
node control-center/fleet.test.cjs
python -B tests/browser_passenger.py
python -B start.py
```

La [recette navigateur](tests/browser_smoke.py) utilise Playwright depuis un deuxième terminal. Définir `RIHLA_BROWSER` sur l’exécutable Chrome ou lancer `python -m playwright install chromium`. Avec une version compatible H.264, activer `RIHLA_TEST_CLIPS=1` et `RIHLA_TEST_CAMERA=1` puis exécuter `python tests/browser_smoke.py`. Le dernier test injecte une webcam logicielle alimentée par le clip 02. La même commande enchaîne le test de changement de porte avec une seconde instance locale temporaire. La [CI](.github/workflows/tests.yml) ajoute les scénarios isolés de la console, du match, de la direction, des gestes, des bons, du confort et des [parcours prioritaires](tests/browser_passenger.py).

Le service web utilise [services/terminal](services/terminal) et [apps/terminal](apps/terminal). L’ancien client tactile [apps/kiosk](apps/kiosk) et le détecteur JavaScript [packages/vision](packages/vision) servent de références du Sprint 0. Les contrats et [propositions de conception](docs/conception) concernent ce socle historique. La version actuelle est décrite dans [le guide d’exploitation](docs/exploitation.md). La [note de consommation](docs/RIHLA_Consommation.pdf) documente les hypothèses initiales. Une nouvelle mesure électrique est nécessaire avec les caméras actives et le modèle choisi.
