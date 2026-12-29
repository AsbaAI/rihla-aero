# Décisions à prendre en atelier

> Pour les installations actuelles, voir [l’architecture exécutable et les flux de données](../deploiement/architecture.md).

> Document initial du Sprint 0. Le [guide de la version 0.2](../exploitation.md) précise les fonctions effectivement intégrées.

Statut initial des dix décisions • proposées. Aucun accord du site n’est supposé. Inscrire date, décision, responsable et preuve lors de la revue. Les responsabilités sont des rôles à attribuer.

| ID | Choix de départ | Pourquoi | Condition pour rouvrir | Responsable |
| --- | --- | --- | --- | --- |
| D01 | Une borne en laboratoire. Départs, trois portes, deux couloirs plus l’option café. | Résultat vérifiable sans dépendance externe. | Extension approuvée après la recette commune. | Produit |
| D02 | Catalogue aero-demo-v1, graphe et règles datés. | Les deux historiques divergent sur RX102 et RX103. | Source de vol de test fournie par l’aéroport. | Produit et données |
| D03 | Un service métier Python local, structuré par modules, seul responsable du trajet et de la décision. | Réutilise fermetures et contrôles du serveur. Évite la double logique. | Besoins mesurés de mutualisation, fonctionnement distribué ou contraintes de parc. | Responsable technique |
| D04 | Interface web TypeScript, lecture vidéo locale isolée du rendu. | Les clips, les seuils et les tests JavaScript sont réutilisables. | Si le décodage ou les performances sur borne le justifient, déplacer la perception dans un processus local. | Interface et vision |
| D05 | Tactile toujours utilisable. Confirmation explicite après lecture. | L’accueil et l’occupation ne suffisent pas à établir une destination. | Ajout de voix sous les mêmes règles de confirmation. | Produit et accessibilité |
| D06 | État de session en mémoire. Révisions du plan et du catalogue en fichiers versionnés. SQLite possible pour configuration de banc. | Repartir neutre après arrêt, aucune image conservée par la nouvelle application. | Centre de gestion multi-sites, disponibilité et accès concurrents démontrés. | Responsable technique |
| D07 | État de tronçon séparé de chaque voyageur, validité et source obligatoires. | La mesure d’affluence change plusieurs trajets sans identifier de personne. | Mise à disposition de mesures de temps d’attente calibrées. | Exploitation et données |
| D08 | Une décision structurée alimente le plan et les messages. Animation directionnelle masquée si le mouvement manque. | Empêcher une consigne contradictoire. | Tous les virages du parcours sont validés sur place. | Cartographie et qualité |
| D09 | Aucun LLM, MCP, profil biométrique ou accès à une caméra publique dans la première intégration. | Éprouver le chemin utile avec un calcul déterministe et des tests répétables. | Besoin indépendant chiffré, examen de protection des données et test de repli. | Produit et architecture |
| D10 | Labelliser la simulation et isoler l’application visiteur des contrôles d’exercice et des exports. | Les scénarios et les confirmations simulées doivent rester impossibles à confondre avec des décisions terrain. | Préparation du pilote. Validation technique et opérationnelle nécessaire. | Exploitation et qualité |

## Organisation de dépôt recommandée

| Chemin futur | Contenu | Dépendances admises |
| --- | --- | --- |
| apps/kiosk | Interactions, clavier, langues, accessibilité, carte | Contrat de décision, client local et modules de perception |
| packages/vision | Trames, calibration, vote, zones, signal de qualité | Pixels et interface d’observation, aucun catalogue de vols |
| services/core/domain | Sessions, occurrence du vol, graphe, règles de temps, recommandations | Types métier, horloge injectée et données validées |
| services/core/adapters | HTTP, horloge, lecture de fichiers et stockage optionnel | Domaine et contrats |
| contracts | JSON Schema, OpenAPI cible et exemples | Aucune implémentation |
| fixtures/aero-demo-v1 | Horloge, carte, programme, trois vidéos et cas de variation | Données fictives uniquement |
| tests | Unitaires, contrats, intégration, navigateur, erreurs, performance | Jeu de référence et scénarios indépendants |
| ops | Description des environnements, supervision, installation et procédure de retour | Artefacts versionnés et configuration de déploiement |

## Chemin d’intégration

1. Importer les archives en lecture seule comme références, versionner les décisions et le jeu commun. Les scripts de présentation historiques ne deviennent pas des routes de l’application cible.
2. Ajouter une façade au domaine Python adaptée au nouveau jeu. Tests de référence écrits avant migration. Le JavaScript historique sert de témoin pour les trois temps de trajet.
3. Construire d’abord le trajet tactile RX102. Appeler le même service depuis le lecteur du clip. Passer par la confirmation avec un vrai clic.
4. Découpler la source couloir. Ne jamais dériver de minutes d’attente d’un pourcentage de pixels modifiés. Dans le banc, la règle peut être désactivée.
5. Déposer l’ancien moteur de calcul du client intégré une fois les quatre trajets vérifiés. Garder son code de référence pour les comparaisons historiques.

## Questions à trancher en atelier

- Qui approuve les horaires simulés, la marge de confort et la formulation « vérifier avec un agent » ?
- Quel écran, quelle distance de lecture et quelles langues feront l’objet de la première recette ?
- Quel résultat doit rester visible si la source de vol devient périmée, si la porte change ou si la caméra est indisponible ?
- Qui fournit le relevé des trajets, les procédures et le plan du site si le pilote est retenu ?

Les hypothèses du dossier permettent de commencer en laboratoire en attendant les réponses relatives au terrain.
