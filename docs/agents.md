# Dialogue, connecteur de vols et serveur MCP

RIHLA reste une **simulation**. La carte est fictive, y compris avec un programme chargé par HTTP. La borne démarre sans compte cloud. Les agents sont des modules Python spécialisés avec des messages contrôlés. Un classifieur distant facultatif départage certaines demandes multiples.

## Tester sur la borne

Ouvrir la borne lancée avec `python start.py`. Essayer ces messages dans le champ de dialogue.

| Demande | Résultat attendu |
| --- | --- |
| Bonjour, comment allez-vous ? | Rihla répond et demande comment se passe le voyage. Une vidéo en cours continue et une pause reste active. |
| Très bien, merci. | Rihla souhaite un bon voyage. |
| Est-ce que vous appréciez le Maroc ? | Réponse d’accueil, sans changer le vol. |
| Merci et à bientôt ! | Rihla prend congé et coupe l’écoute vocale. Le bouton **Terminer** efface la session. |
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

Le module [router.py](../services/agents/router.py) repère la langue par caractères, mots et expressions. La langue sélectionnée sert de repli. Le catalogue couvre le français, l’anglais, l’espagnol, l’arabe et la darija. Sélectionner explicitement la darija pour conserver ce registre. Les variantes régionales restent à valider. Les textes de réponse se trouvent dans [catalog.py](../services/agents/catalog.py). Les cas médicaux et les enfants perdus sont prioritaires. Les cartes d’embarquement et les demandes de trajet passent par des circuits distincts.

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

Au démarrage de la page privée, le navigateur teste la disponibilité de son modèle intégré via `LanguageModel` si aucun fournisseur serveur n’est configuré. Il ouvre une session uniquement si le modèle est déjà installé. Chaque demande admissible utilise une copie isolée, détruite après le tour. Le texte de ce tour est alors traité sur l’appareil. La disponibilité dépend du matériel et du navigateur.

Avec [le fournisseur privé facultatif](hebergement-render.md#modèle-facultatif), le serveur prépare la connexion HTTPS dès le démarrage de l’application par une requête HEAD sans corps ni jeton. Le même client HTTP est réutilisé. Le contrôle revient toutes les 30 secondes et les erreurs de connexion entraînent une nouvelle tentative après 2, 4, 8, 16 puis 30 secondes. Aucune inférence facturable n’est rejouée automatiquement. Le modèle reçoit uniquement le type d’échange, la présence éventuelle d’un guidage et les choix du catalogue. Les mots du voyageur, les identifiants, les billets, le son et les images restent hors de cette requête. Seules les clés proposées sont acceptées.

Le modèle peut choisir une formulation en français pour une politesse ou classer les choix entre plusieurs services du plan. Un ordre de visite explicite reste prioritaire. Tous les boutons restent accessibles. Aucune inférence pour les alertes, les vols, les refus de confidentialité ou les aperçus vocaux. Après 650 ms d’attente, en cas d’absence de modèle ou de sortie non conforme, la réponse locale prévaut. Une requête déjà envoyée peut toutefois être facturée.

La borne accepte les flux SSE de Chat Completions et Responses et les sorties complètes compatibles. Pour la dictée continue, le client envoie `Accept: application/x-ndjson` à `POST /v2/ask`. Si les variantes ont une phrase française en commun, une première ligne envoie immédiatement cette phrase approuvée. La suivante contient la réponse finale. Le navigateur attend la fin de la première phrase pour dire la suite. Les sorties libres du modèle ne sont jamais prononcées. Les autres intentions, les aperçus et les anciens clients conservent la réponse JSON classique.

Le contexte de la session garde le vol vérifié, la destination, la liste ordonnée des services proposés et le dernier type de politesse. « La deuxième » et « et ensuite ? » peuvent ainsi désigner une option déjà présentée. Aucune transcription n’est utilisée comme historique. Terminer la session efface ce contexte.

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
