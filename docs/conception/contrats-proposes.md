# Contrats de travail v1 | Simulation fermée

> Document initial du Sprint 0. Le [guide de la version 0.2](../exploitation.md) précise les fonctions effectivement intégrées.

Les fichiers JSON Schema 2020-12 sont des propositions à faire relire par les développeurs client et serveur. Ils décrivent les entrées de perception et les restitutions publiques. Ils ne remplacent ni un OpenAPI complet ni les contrôles métier. Les valeurs d’exemple sont indépendantes. Les documents d’exemple ne constituent pas un journal ordonné d’une seule session.

## Données

- `aero-demo-v1.json` reprend les temps, les trois vols et le sens des arcs du démonstrateur vidéo. La date d’exercice est celle de la démo Python. Le scénario fige 15 h à la borne et les instants en UTC avec un décalage de laboratoire nul pour cette date. Le moteur futur convertira selon Africa/Casablanca avec la base de fuseaux du site. Ne jamais généraliser le décalage d’une journée.
- L’identifiant interne du vol distingue les occurrences. En exploitation il doit venir de la source de référence. Conserver origine, date de service locale, transporteur opérant, numéro, tronçon et éventuels partages de code. Demander une précision si plusieurs résultats.
- Un arc est à sens unique. step_free et turn nuls signifient information absente. Le jeu ne valide aucune promesse d’accessibilité ni instruction de virage. Un parcours sans marches écarte les arcs non certifiés. La 3D directionnelle est désactivée quand maneuver_ids est vide.
- Durées intégrées fictives. Seule la branche centrale reçoit la pénalité une fois, sur central_in, pendant l’observation valide du couloir. La pause de 10 minutes suppose un choix positif. Les temps de trajet du graphe ne comprennent pas cette pause.
- En l’absence de signal de couloir, le banc retrouve ses coûts de référence. Sur le terrain, une observation expirée impose un état inconnu, aucune promesse de gain et un repli selon la validité du plan et des données de vol.

## Événements de perception

Un seul rôle et une seule zone autorisée par source. La correspondance est fixée côté service. Une valeur annoncée par un navigateur ne prouve pas l’origine. Pour ce profil de banc, une présence sans session demande l’ouverture d’une session éphémère. Le billet est un candidat, puis la personne confirme via une commande explicite. Une détection de couloir n’ouvre jamais de session. Seul le service affecte une pénalité d’exercice. Aucune image ou chaîne de billet brute dans les événements.

Les exemples utilisent une durée de validité indicative de 10 secondes. La séquence croît par source et redémarrage déclaré. Traiter event_id une seule fois. Refuser les doublons, les horodatages incohérents, les tickets d’une session absente ou close, les trames répétées et les événements plus anciens que le dernier départ confirmé. Ne jamais prolonger un délai à la réception d’un doublon. Le service borne les durées de validité et conserve un compteur de rejets par motif.

## API locale proposée

| Action | Entrée minimale | Retour ou effet |
| --- | --- | --- |
| POST /v1/observations | observation.schema.json | Accusé technique de prise en compte, doublon sans nouvel effet. Une mesure de zone actualise son seul tronçon. |
| POST /v1/sessions | kiosk_id, request_id, langue choisie | Session à durée limitée et SELECT. Une présence et un toucher concurrents ouvrent une seule session. |
| POST /v1/sessions/{id}/selection | request_id, référence du vol ou de la porte | Recherche exacte, SELECT si ambigu, CONFIRM si issu du billet, GUIDE après choix manuel valide. |
| POST /v1/sessions/{id}/confirmation | request_id, candidate_id, accepted, revision | Relire la dernière affectation du vol. Si l’occurrence change, demander une nouvelle confirmation. Si la porte seule change, utiliser la plus récente et signaler le changement. |
| GET /v1/sessions/{id}/decision | Identifiant de session active | Dernière décision valable. Nouvelle lecture à chaque évolution de révision. |
| DELETE /v1/sessions/{id} | Identifiant de session | Fin idempotente, retrait immédiat du rendu et invalidation des tâches en vol. |

Les routes sont à créer. Ne pas inscrire l’identifiant de session brut dans les journaux d’accès. Les commandes de configuration restent privées et séparées du flux public. Proposer 400 pour format invalide, 409 pour révision incompatible, 410 pour session échue, 503 pour service indisponible. Une réponse métier BLOCK ne fournit ni ancien chemin ni suggestion. Une coupure ou une réponse illisible retire aussi le guidage côté borne. Les données de l’exemple sont volontairement limitées à la simulation.

## Décision de guidage

Le service attribue une révision monotone et une échéance, plafonnée par la donnée critique qui expire en premier. Le client vérifie que la session, la requête active, la version du graphe et la révision correspondent toujours. Le plan joint les identifiants de nœuds et d’arcs aux coordonnées du graphe validé. Texte, horaires et animation dépendent de la même décision. La structure JSON empêche un blocage de transporter une ancienne route. Les vérifications de continuité, de temps, de droits et de monotonie restent dans le domaine.

Pour le laboratoire, la marge est calculée par rapport au début d’embarquement. TIGHT désigne un conseil direct avec avertissement. Une marge négative n’est pas une constatation de fermeture. Après le début annoncé, un état inconnu ou périmé demande un relais. Toute règle réelle relative à la fermeture reste à valider avec l’exploitant.
