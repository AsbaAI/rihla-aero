# Comment les agents se répartissent les décisions

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

[Résumé du projet](../README.md) · [Parcours](parcours.md) · [User stories](user-stories.md) · [Audit V2](audit-parcours.md)

**La borne orchestre des fonctions spécialisées.** Le routeur local sait répondre sans clé de modèle. Un modèle de langage facultatif peut départager plusieurs services reconnus. Les décisions de vol et de trajet restent contrôlées par le programme des départs et le calculateur.

## 1. Flux d’une question

```mermaid
flowchart TD
    Q["Texte ou transcription du navigateur"] --> A["POST /v2/ask"]
    A --> R["Normaliser et repérer la langue"]
    R --> H{"Aide prioritaire ?"}
    H -->|Oui| I["Message local et proposition d’assistance"]
    H -->|Non| G{"Demande admise ?"}
    G -->|Non| Z["Recadrage ou rappel de confidentialité"]
    G -->|Oui| C{"Intention reconnue"}
    C -->|Toilettes et prière| U["Choisir le premier lieu"]
    C -->|Prochain vol| W["Afficher les embarquements confirmés"]
    W -->|Choix du voyageur| N
    W -->|Sans résultat| V
    U -->|Choix du voyageur| N
    C -->|Autres services| S{"Plusieurs services et modèle autorisé ?"}
    S -->|Oui| L["Classer les étiquettes proposées"]
    S -->|Non| D["Appliquer les règles locales"]
    L -->|Réponse invalide ou échec| D
    L -->|Étiquette admise| O["Agent métier et réponse du catalogue"]
    D --> O
    C -->|Vol| F["Résoudre le départ dans le programme"]
    C -->|Porte seule| P["Lieu du plan"]
    F -->|Ambigu ou non confirmé| V["Demander une précision ou orienter vers le personnel"]
    F -->|Départ unique| N["POST /v2/route"]
    P --> N
    O -->|Lieu identifié| N
    O -->|Conseil seul| T["Message localisé"]
    N --> K{"Décision GUIDE valide ?"}
    K -->|Oui| M["Plan et visite 3D"]
    K -->|Non| V
```

Le diagramme décrit les décisions métier. Dans le code, `/ask` appelle d’abord `answer` sans vols pour les réponses immédiatement disponibles, notamment l’assistance et les salutations. Sinon, il recharge le contexte des départs et appelle le routeur avec le réglage LLM. Le client enchaîne ensuite sur `/route` si la réponse comporte un vol ou un lieu. Une sélection tactile et un scan confirmé accèdent directement au calculateur.

## 2. Responsabilités et limites

| Composant | Entrée et décision | Limite vérifiable |
| --- | --- | --- |
| [Borne](../apps/terminal/terminal.js) | Saisie, choix, caméra volontaire, langue et confirmation. Vérifie le trajet avant affichage. | Ne calcule pas les durées. Efface la carte lors d’un refus. |
| [Accueil](accueil.md) | Frontalité et stabilité 4 s. Une paire de couleurs facultative peut suggérer de reprendre un trajet. | Le code reste indispensable. Le LLM ne reçoit ni images ni couleurs. |
| [Vision](../services/vision/engine.py) | Image en mémoire → présence, franchissements, affluence et éventuel candidat de billet. | Aucun identifiant individuel ni comparaison de personnes. |
| [Dialogue](../services/agents/router.py) | Texte normalisé et contexte de session → langue, rôle, intention, réponse, action facultative. | Ce sont des règles et un catalogue. Des formulations inconnues peuvent échapper au classement. |
| [Catalogue](../services/agents/catalog.py) | Localise les messages des rôles accueil, assistance, bagages, transport, correspondance, enregistrement, événements, services et vols. | Les champs du match et les annonces sont saisis par un opérateur. Ils restent à valider éditorialement. |
| [Classifieur optionnel](../services/agents/router.py) | Compare des étiquettes de services. Choix valide uniquement dans la liste donnée. | Aucun outil, texte du visiteur, billet, image ou numéro de vol envoyé au modèle par cette fonction. |
| [Programme FIDS](../services/agents/feed.py) | Départs statiques ou instantané HTTP validé. FIDS désigne ici le système d’information des vols. | En cas de panne du flux configuré, aucun remplacement des départs par les vols fictifs. |
| [Navigation](../services/terminal/navigation.py) | Graphe orienté, origine, destination, passages fermés, accessibilité et affluence. | Dijkstra minimise la durée. Une pause facultative nécessite une marge strictement positive. |
| [État temporaire](../services/terminal/runtime.py) | Session, contexte validé, code de transfert et demandes d’assistance. | Un processus. Aucun stockage durable des conversations. |

## 3. Exemple de contexte utile

Dans le circuit de lecture de billet, une image du clip 02 peut donner cette réponse simplifiée. Le scanner reste exclu des flux par zone.

```json
{"flight_code":"RX102","model":"ticket"}
```

Après confirmation de Paris, la borne envoie à `/v2/route` un identifiant de session temporaire et les paramètres métier. Exemple avec un identifiant illustratif.

```json
{
  "session_id": "exemple-session-locale",
  "flight_code": "RX102",
  "flight_id": "sim.20300617.RX102",
  "busy": false,
  "coffee": false,
  "accessible": false
}
```

Le résultat attendu est `GUIDE` vers A01, durée 29 min, marge −13 min, conseil `TIGHT`. La question suivante « Combien de temps pour embarquer ? » peut reprendre RX102. « Mon vol ZZ 999 » retire cette sélection. Le serveur interdit alors un transfert tant qu’un nouveau trajet de vol n’a pas été accepté.

### Quand le modèle est-il appelé ?

- « Gare routière » constitue une intention de transport unique. Aucun appel au modèle.
- « Café et gare » peut produire `["coffee", "rail"]`. Quand le modèle est actif, ces deux étiquettes accompagnent une consigne fixe. Si la réponse est `rail`, la borne propose la gare. Une autre réponse hors liste ou un échec ramène au premier service reconnu.
- La limite par défaut est de 8 appels par minute et par processus. La [console](console.md) règle la sortie de 16 à 1 024 jetons, avec 256 par défaut. Le tableau de bord additionne les jetons déclarés par le fournisseur. Sans champ de consommation fiable, cette somme peut être incomplète.
- Les messages d’assistance et la sélection d’une porte ne dépendent jamais du classifieur. La reconnaissance vocale du navigateur a son propre circuit de données.

## 4. Vidéo continue et lecture volontaire

```mermaid
flowchart TD
    A["USB, RTSP ou clip de la console"] --> B["Capture serveur sans lecture de billet"]
    W["Webcam autorisée ou clip de la borne"] --> C["JPEG de session"]
    B --> D["OpenCV local"]
    B -->|Borne avec match actif et source directe| JY["YuNet puis couleurs stables du buste"]
    JY -->|Correspondance| JS["Suggestion corrigeable dans le dialogue Match"]
    C --> E{"Scan demandé à la borne ?"}
    E -->|Non| D
    E -->|Oui| F["Lecture de codes ou OCR"]
    F -->|Vol unique| H["Confirmation du visiteur"]
    F -->|Ambigu| J["Choix manuel"]
    D --> K["Présence et comptage estimé"]
    K --> L{"Capteur serveur du couloir ?"}
    L -->|Oui| M["Affluence temporaire pour le calcul"]
    L -->|Non| N["Accueil ou essai dans la session"]
    H -->|Accord| P["Calcul du trajet"]
    M --> P
```

En mode mouvement, la caméra doit être fixe et le fond initial dégagé. Les réglages par défaut demandent 2 images/s au repos et 8 en activité. Le seuil d’affluence est de 3 objets estimés. Le mode YOLO suppose un fichier local ONNX adapté. Si le chargement ou l’inférence échoue, vérifier le moteur effectif dans la console. Les images du navigateur et les captures serveur ont des compteurs distincts. Les entrées et sorties agrégées représentent des franchissements.

## 5. API, connecteurs et MCP

| Liaison | Chemin réel | Validation disponible |
| --- | --- | --- |
| Borne et console | HTTP vers FastAPI, routes `/v2` et `/v2/admin` | Navigateur, sessions, confirmation, recalcul et exercice |
| Programme de vols | `RIHLA_FIDS_URL` → adaptateur HTTP, cache positif 5 s, négatif 3 s | [Serveur fictif](../examples/airport_feed.py), sept scénarios et [essai dynamique](../tests/browser_feed.py) |
| Modèle facultatif | `RIHLA_LLM_URL` et `RIHLA_LLM_MODEL`, puis activation en console | Fournisseur simulé, contrôle des étiquettes, quota et repli |
| Client MCP indépendant | Transport stdio, outils `departures`, `flight_route`, `service_directory`, `service_route` | SDK client et serveur locaux. Aucune synchronisation des fermetures, sessions ou alertes de la console. |
| Assistance | Demande locale puis acquittement en console | Exercice isolé. Aucun envoi à un intervenant réel. |

Une intégration opérationnelle devra notamment partager la même version du plan et des fermetures entre les clients, identifier l’exploitant qui valide chaque flux et tester le relais humain. Les exemples de configuration sont dans [le guide des agents](agents.md). Les contrats HTTP figurent dans [le guide d’exploitation](exploitation.md).
