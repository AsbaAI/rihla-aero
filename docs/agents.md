# Dialogue, connecteur de vols et serveur MCP

NourIA reste une **simulation**. La carte est fictive, y compris avec un programme chargé par HTTP. La borne démarre sans compte cloud. Les agents sont des modules Python spécialisés avec des messages contrôlés. Un classifieur distant facultatif départage certaines demandes multiples.

## Tester sur la borne

Ouvrir la borne lancée avec `python start.py`. Essayer ces messages dans le champ de dialogue.

| Demande | Résultat attendu |
| --- | --- |
| Bonjour, comment allez-vous ? | NourIA répond et demande comment se passe le voyage. Une vidéo en cours continue et une pause reste active. |
| Très bien, merci. | NourIA souhaite un bon voyage. |
| Est-ce que vous appréciez le Maroc ? | Réponse d’accueil, sans changer le vol. |
| Merci et à bientôt ! | NourIA prend congé et coupe l’écoute vocale. Le bouton **Terminer** efface la session. |
| Bonjour, comment allez-vous ? Où est le petit coin ? | La demande de toilettes a priorité sur la salutation. |
| Mon téléphone est à plat | La réponse précise le service de recharge puis indique le comptoir d’information. |
| Où puis-je faire mes ablutions ? | Trajet vers la salle de prière. |
| Où est le tapis à bagages ? | Information sur la récupération des bagages. Un bagage perdu suit le circuit de déclaration. |
| Quel est le prochain vol ? | `next_flight` donne les embarquements confirmés triés. La sélection initiale est libérée. |
| Toilettes et salle de prière | `service_choice` propose les deux fiches dans l’ordre demandé, sans recours au modèle. |
| Où se trouve ma porte pour Séoul ? | Identification de RX101. Le calculateur de trajet choisit ensuite la porte et la durée. |
| Where is my gate? | Le vol déjà sélectionné est réutilisé. Sinon, la borne demande une destination ou un numéro. |
| فين كاين المصلى؟ | Réponse arabe et proposition du lieu `poi.prayer`. |
| fin kayna lgare | Demande en darija transcrite, réponse en arabe et accès à la gare. |
| RX101 ou RX102 | Aucun code sélectionné tant que la demande reste ambiguë. |
| Mon fils a disparu | Orientation immédiate vers le personnel, sans nom ni photo. La demande d’assistance de démo reste sur la console locale. |
| Quel stade pour le match ? | Affichage des informations saisies dans la console ou invitation à consulter le billet. |
| Écris un poème sur Paris | Rappel du périmètre de l’aéroport. |

Le module [router.py](../services/agents/router.py) repère la langue par caractères, mots et expressions. Le catalogue couvre le français, l’anglais, l’espagnol, l’arabe standard et la darija. Les variantes régionales restent à valider.

Le champ facultatif `language_mode` de `/v2/ask` et le paramètre homonyme de `/v2/transcribe` précisent la préférence de la borne.

- En mode `auto`, le premier tour vocal utilise la transcription multilingue. Whisper choisit entre les codes audio `fr`, `en`, `es` et `ar`. Le routeur recherche notamment des expressions de darija en caractères arabes ou latins. Le champ `detected_language` n’apparaît que si le texte fournit un indice. Une préécoute abandonnée ne modifie pas la préférence de la borne.
- En mode `fixed`, la borne envoie la langue choisie ou déjà reconnue à chaque tour. Le routage reste multilingue. Le code `ma` commande la darija pour les réponses et `ar` pour le moteur de transcription. Les consignes de la session Realtime restent en vigueur.
- Sans ce paramètre, les anciens clients continuent de proposer une langue de repli à chaque demande.

Les textes de réponse se trouvent dans [catalog.py](../services/agents/catalog.py). Les cas médicaux et les enfants perdus sont prioritaires. Les cartes d’embarquement et les demandes de trajet passent par des circuits distincts.

Les [échanges de courtoisie](../services/agents/courtesy.py) sont traités localement sans interroger le programme des vols ni le modèle distant. En mode vocal, ils ne nécessitent aucune confirmation. Les règles couvrent l’accueil, les nouvelles du voyage, l’appréciation du Maroc, les encouragements, les remerciements et les adieux. Une nouvelle demande aéroportuaire reprend le parcours de confirmation habituel. Les questions sans rapport avec l’aéroport ou l’accueil restent hors périmètre.

Les [expressions de service](../services/agents/service_phrases.py) associent les formulations indirectes à des intentions existantes. Pour le Wi-Fi, le change, le retrait, la recharge, la consigne, l’espace bébé ou le salon voyageurs, les données de démonstration manquent. La réponse identifie la demande par un libellé localisé `service_label` et propose uniquement le comptoir d’information `poi.help`. Elle ne promet ni équipement, ni tarif, ni disponibilité.

L’appel `answer(text, lang, data, flight_code=None, llm=False)` retourne un message localisé, la langue, l’agent, l’intention et éventuellement un code de vol, un lieu ou une demande de relais humain. Cette fonction ne contacte aucun service de secours. Un code identifié ne prouve pas la validité d’un billet. La borne doit demander le trajet au calculateur et tenir compte d’un refus.

Les règles peuvent manquer une formulation ou confondre des intentions. La protection principale repose sur des sorties fermées. Le visiteur ne choisit ni commande, ni fournisseur, ni outil. Les noms et les questions libres ne sont jamais repris tels quels dans les réponses. Un numéro de téléphone, une adresse électronique ou une mention de passeport déclenche un rappel de confidentialité dans les cas reconnus. Les libellés des événements proviennent de l’opérateur et nécessitent sa validation. Le service vocal du navigateur, si activé, suit son propre circuit de traitement.

Les [scénarios de recette](../tests/fixtures/parcours.json) donnent la phrase, la langue, les champs attendus et l’écran à contrôler. Voir les [transitions de la borne](parcours.md) pour la différence entre un choix et un trajet confirmé.

## Injecter un programme de test dynamique

Lancer le simulateur FIDS dans un premier terminal à la racine du dépôt.

```sh
python examples/airport_feed.py --scenario gate --after 30
```

Lancer l’application dans un second terminal. Les deux processus utilisent la même machine.

```sh
export RIHLA_FIDS_URL=http://127.0.0.1:8770/departures
python start.py
```

Sous Windows PowerShell, utiliser `$env:RIHLA_FIDS_URL = "http://127.0.0.1:8770/departures"` avant le démarrage. Sélectionner Séoul dès l’ouverture, puis redemander un itinéraire après la bascule et le renouvellement du cache. RX101 passe de A03 à B04. Les heures sont calculées au démarrage du simulateur à partir de l’heure UTC. Pour revenir au catalogue figé, retirer la variable et redémarrer l’application.

| Valeur de `--scenario` | Effet après `--after` secondes |
| --- | --- |
| `normal` | Programme fictif de référence, option par défaut. |
| `gate` | RX101 change de porte. |
| `cancelled` | RX101 est annulé. Le guidage du vol est bloqué. |
| `delayed` | Retard non reconfirmé. Le calculateur suspend le trajet. |
| `retimed` | Nouvel embarquement confirmé pour RX101, 25 minutes plus tard. |
| `stale` | Le programme complet est périmé de cinq minutes. |
| `unavailable` | Le serveur renvoie HTTP 503. |

Le serveur écoute uniquement sur 127.0.0.1. Seule la requête GET /departures est servie et aucun journal de requêtes n’est écrit. `--port` permet de changer le port. La bascule est immédiate si `--after` est omis.

### Contrat de l’adaptateur de test

Pour un FIDS ou une AODB, une passerelle contrôlée par l’exploitant doit fournir ce format normalisé. Il n’y a pas de protocole constructeur intégré. Voici un exemple de structure avec une date illustrative à remplacer par l’instant UTC de production de la donnée.

```json
{
  "as_of": "2030-06-17T15:00:00Z",
  "revision": 7,
  "flights": [
    {
      "id": "sim.20300617.RX101",
      "code": "RX101",
      "city": "Séoul",
      "gate_id": "gate.A03",
      "boarding_at": "2030-06-17T16:45:00Z",
      "state": "PLANNED"
    }
  ]
}
```

Les dates incluent le fuseau. La révision entière positive est facultative. Le schéma [feed.py](../services/agents/feed.py) refuse les champs en trop, les identifiants dupliqués, plus de 1 000 vols, une ancienneté supérieure à 60 secondes et une avance de plus de 5 secondes. Les états admis sont PLANNED, CANCELLED, STALE, DELAYED et UNKNOWN. Seul PLANNED permet un guidage vers une porte connue si les autres vérifications réussissent. Une panne d’une source configurée bloque les trajets de vol. Les lieux de service restent sur le graphe local.

## Dialogue interactif

Le routeur local traite en premier les urgences, les services, le trajet et les données de vol. La discussion libre est réservée au profil interactif. Elle conserve la destination et la lecture du film. La réponse du modèle est du texte affiché et prononcé, sans accès aux actions de la borne. Les aperçus de dictée ne déclenchent aucune inférence de discussion.

### Conversation audio sur la démo privée

Le mode personnel continu ouvre une session WebRTC avec OpenAI via le relais SDP authentifié `/v2/realtime`. La clé reste sur le serveur. La piste audio est transmise pendant l’écoute et la fenêtre d’interruption, sans vidéo. Le client désactive la piste de transmission pour la transcription finale, la décision du routeur et après dix secondes de silence en mode personnel. La piste du micro continue à alimenter la détection de parole locale. La borne peut analyser la même piste sur son serveur privé, notamment pendant la connexion et pour les aperçus. En mains libres, la case Realtime est désactivée par défaut et le micro ne s’ouvre qu’en zone proche. Le modèle reçoit aussi les textes lus à voix haute. Utiliser des données fictives dans un endroit privé. Le bouton micro ferme la connexion.

`gpt-4o-transcribe` transcrit les tours avec le filtrage OpenAI de proximité. Le traitement du microphone et la caméra ne permettent pas d’isoler une voix à coup sûr. Voir la [recette voix](recette-voix.md). Le serveur NourIA prévisualise la demande avant toute réponse. Les services gardent leur confirmation et leur guidage. `gpt-realtime` (Marin par défaut, Coral et Shimmer au choix) lit les indications et répond directement aux échanges libres. Ces réponses audio ne passent pas par le filtre de sortie du mode texte. Vérifier les consignes avant tout usage public.

### Discussion avec OpenAI en mode texte

Sur Render privé authentifié, la présence de `OPENAI_API_KEY` active [la discussion](../services/agents/dialogue.py) via Responses avec `gpt-4.1-mini`. Au démarrage, le serveur teste l’accès au descriptif du modèle avec la clé, sans audio ni texte utilisateur. Il réessaie une fois en cas d’erreur réseau. La connexion HTTPS réutilisable est ensuite entretenue par une requête HEAD non authentifiée toutes les 30 secondes, avec reprise après 5 secondes sur erreur réseau. Le modèle reçoit le texte de la demande admissible et au maximum trois échanges de discussion, avec `store: false`. Le texte peut provenir du clavier ou de la transcription. Les identifiants de session, flux audio, images et dossiers de trajet ne sont pas joints. Le filtre exclut notamment les adresses électroniques, les longues suites de chiffres et certaines mentions d’identité. Il ne garantit pas l’anonymat. Utiliser exclusivement des données fictives. Les conditions de traitement du fournisseur restent applicables.

Le serveur lit les fragments SSE et vérifie le texte avant de diffuser la première phrase puis la réponse finale en NDJSON. Une indication opérationnelle détectée, un dépassement de cinq secondes ou une erreur du fournisseur conservent la première phrase déjà validée ou la réponse locale. Aucun nouvel essai payant automatique. Les contrôles par motifs réduisent le risque d’une réponse erronée, sans garantir la justesse de chaque phrase. L’API renvoie du JSON simple aux clients qui ne demandent aucun flux.

### Fonctionnement local et arbitrage

Sans clé, le navigateur peut utiliser `LanguageModel` lorsque le modèle est déjà installé. Une session initiale vierge est préparée, puis une copie est utilisée par tour. Le navigateur conserve au maximum trois échanges de discussion en mémoire. Sans modèle compatible, des réponses locales couvrent par exemple « Qui es-tu ? », « Tu m’entends ? », « Je suis fatigué » et « Raconte une blague ». Les capacités de ce mode restent limitées.

Le [classifieur facultatif](hebergement-render.md#modèle-facultatif) configuré par `RIHLA_LLM_LIVE` est indépendant. Il peut départager des choix du catalogue ou des variantes de politesse. Seuls le sujet, la présence d’un trajet et les choix autorisés lui sont transmis. La réponse locale prévaut au-delà de 650 ms. L’ordre de visite explicite reste prioritaire.

Le serveur garde en mémoire trois échanges de discussion admissibles par session interactive. Un « au revoir » efface cet historique. **Terminer**, la fermeture ou l’expiration de la session le suppriment avec le contexte du trajet. Le transfert vers B02 ne contient jamais l’historique. Le vol vérifié, le lieu et les options restent gérés par les agents du terminal.

## Activer le classifieur facultatif

Définir les variables d’environnement côté serveur, puis activer le modèle dans la [console](console.md). `RIHLA_LLM_URL` attend l’URL complète de l’opération Responses ou Chat Completions du fournisseur compatible. Choisir le modèle par défaut avec `RIHLA_LLM_MODEL` et les autres modèles autorisés avec `RIHLA_LLM_MODELS`. Les jetons `RIHLA_LLM_TOKEN` et `RIHLA_FIDS_TOKEN` sont indépendants. Utiliser le gestionnaire de secrets du déploiement.

- Une demande simple utilise les règles locales. Pour « café ou gare ? », le modèle reçoit uniquement les valeurs `["coffee", "rail"]` et une consigne fixe. Il ne reçoit ni question libre, ni identifiant de session, ni destination de vol, ni image.
- La réponse doit correspondre à une des intentions proposées. En cas de panne, d’erreur de format ou de dépassement du plafond, la première intention locale est retenue. Le modèle ne rédige aucun texte destiné au voyageur.
- `RIHLA_LLM_CALLS_PER_MIN` limite les tentatives par fenêtre glissante de 60 secondes et par processus. La valeur par défaut est 8, le maximum est 60 et 0 désactive les requêtes. Ce plafond ne garantit aucun budget monétaire.
- La limite de sortie est de 256 jetons par défaut. La console du laboratoire accepte de 16 à 1 024 jetons. Le compteur mesure `usage.total_tokens` déclaré par le fournisseur. Une mesure absente vaut zéro dans les compteurs et un appel peut néanmoins être facturé.
- L’adaptateur HTTP impose HTTPS hors boucle locale, sans redirection, sans paramètres de requête ni identifiants dans l’URL. Il demande une réponse sans compression, avec une limite de 512 Kio pour le programme et 32 Kio pour le modèle.

## Connecter un client MCP

Configurer le client pour lancer `python -m services.agents.mcp_server` depuis la racine du dépôt, en choisissant l’interpréteur de l’environnement virtuel. Le transport est stdio. Aucune nouvelle prise réseau ne s’ouvre. Le client peut transmettre explicitement les variables FIDS au processus s’il doit utiliser le flux de test. Sans ces variables, le serveur utilise le catalogue figé.

| Outil en lecture seule | Arguments d’essai |
| --- | --- |
| `departures` | `{"flight_code":"RX101"}` ou `{"offset":0}` pour une page de 25 vols maximum |
| `flight_route` | `{"flight_code":"RX101","busy":true,"kiosk":"B01"}` |
| `service_directory` | `{}` |
| `service_route` | `{"poi":"poi.wc","kiosk":"B02","accessible":true}` |

Le processus MCP utilise le même calculateur v2 dans une simulation indépendante. Il ne reçoit pas les fermetures, l’affluence ni les alertes de la console. Il n’accède ni aux caméras ni aux sessions des voyageurs. Il ne faut pas employer ses résultats comme consignes sur site.

## Vérifier l’intégration

```sh
python -B tests/test_agents.py -v
```

Le test démarre localement le serveur FIDS sur un port éphémère pour chacun des sept scénarios, puis lance le serveur MCP en sous-processus et interroge ses outils avec le SDK client. Les réponses du modèle et les erreurs du fournisseur sont simulées. Aucun compte ni serveur distant n’est requis.
