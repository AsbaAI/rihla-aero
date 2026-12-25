# Carnet de développement NourIA Aéro

> Document initial du Sprint 0. Le [guide de la version 0.2](../exploitation.md) précise les fonctions effectivement intégrées.

Propositions à attribuer. État de départ • à faire, sauf B01 pour lequel les observations ont été produites et restent à importer. P0 indique une condition de la première version intégrée. P1 complète la qualité du laboratoire ou conditionne une fonction qu’on peut désactiver. L’ordre des lots indique les dépendances, sans engagement calendaire.

| ID | Priorité | Lot et responsable | Travail | Dépend de | Preuve de fin |
| --- | --- | --- | --- | --- | --- |
| B01 | P0 | 0 · QA | Versionner les deux références et les constats. | — | Rejeu indépendant sur poste neuf avec vidéo RX102 et HTTP 400 historique. |
| B02 | P0 | 0 · Produit | Acter D01 à D10, lexique et seuils de simulation. | — | Compte rendu daté et approbateur, exceptions écrites. |
| B03 | P0 | 0 · Tech | Dépôt unique, versions d’outils, construction reproductible et intégration continue. | B01 | Clonage, contrôle des dépendances, tests et paquet sur un poste vierge. |
| B04 | P0 | 0 · Données | Figer les trois occurrences de vol, les onze arcs, la date, la zone, le mode simulation et les versions. | B02 | Graphes invalides, références absentes et doublons refusés. |
| B05 | P0 | 0 · API | Définir les commandes, erreurs, sessions et observations dans OpenAPI et JSON Schema. | B02, B04 | Quatre trajets, trois décisions sans trajet, cinq observations et huit cas invalides de ce dossier. |
| B06 | P0 | 1 · Domaine | Migrer le parcours orienté. Distinguer liaisons requises, options et fermetures. | B03–B05 | R01, R02, R03. Seules les routes réalisables sont proposées. |
| B07 | P0 | 1 · Domaine | Résoudre l’occurrence, l’état, la porte, les révisions, le changement de date et la réserve. | B05, B06 | R04, R05, R06, R15 et R16. |
| B08 | P0 | 1 · Interface | Parcours tactile de bout en bout, refus de billet et arrêt. | B06, B07 | R04 et R07 sans caméra. Aucun vol initial. |
| B09 | P0 | 1 · Domaine et interface | Isoler chaque session, temporiser un départ, cacher puis purger, annuler les traitements tardifs. | B05 | R08, R09, R17. Aucun résultat de A chez B. |
| B10 | P0 | 2 · Vision | Lecture locale des trois clips, rôle fixe, état de calibration et images distinctes. | B03, B05 | R10 et R11. Aucun accueil du capteur de couloir. |
| B11 | P0 | 2 · Intégration | Faire confirmer RX102 puis appeler le même domaine que le tactile. | B07–B10 | R04 et R05 depuis le clip 02 avec un clic réel. |
| B12 | P0 | 2 · Données | Occupation par tronçon, dédoublonnage, durée de validité, reprise et recalcul. | B06, B10 | R12 et R13. Retour au trajet de référence en simulation. |
| B13 | P0 | 2 · Domaine | Calculer pauses, détours, priorités, explications et suppression d’une pause devenue risquée. | B07, B12 | R01, R03 et R18. |
| B14 | P0 | 2 · Interface | Unifier texte et carte. Désactiver tout film sans manœuvres ou incompatible. | B06, B08 | R14. Vérification manuelle de l’écran horizontal et au clavier. |
| B15 | P0 | 3 · QA | Rejouer les scénarios sur le paquet à livrer. Vérifier le débit de lecture, la purge, les pannes et les régressions. | B09–B14 | Rapport des 18 cas avec preuves et aucune décision de porte erronée sur le jeu convenu. |
| B16 | P1 | 3 · Exploitation | Installer hors ligne, journaliser les métriques techniques, retourner à la version précédente. | B15 | Exercice de coupure, restauration et contrôle des versions. |
| B17 | P1 | 3 · UX | Préparer FR, AR, darija et EN, mise en page RTL, contraste, aide écrite, sans gestes obligatoires. | B08 | Relecture par locuteurs et tests sur dimensions du matériel visé avant pilote public. |
| B18 | P1 | Terrain · Site | Acquérir plans approuvés, règles d’accès, données de test de vol et validation des traitements. | Accord du site | Dossier de faisabilité du pilote et critères de suspension documentés. |

## Critère de fin pour chaque modification

- Critère métier associé à une preuve vérifiable, cas nominal et cas de repli.
- Relecture par une deuxième personne si disponible, tests automatisés et contrôle du rendu si l’écran change.
- Aucune donnée voyageur dans une trace, capture ou donnée de test. Aucune décision expirée réaffichée.
- Documentation des valeurs par défaut et de leur provenance. Versions du plan, des règles et des contrats visibles dans le dossier de recette.
- Un résultat obtenu par confirmation simulée est étiqueté comme tel et reste distinct d’un essai humain.

## Sujets volontairement différés

L’extension aux gares, stades, publicités, échanges de contexte entre bornes, reconnaissance faciale ou vestimentaire, comptage de personnes, langue des signes automatisée et fonctionnement de secours forme un carnet distinct. Le support humain et l’accès tactile restent utilisables sans IA. Une éventuelle intégration de modèle n’aura aucun pouvoir de modifier un trajet ou une affectation de porte.
