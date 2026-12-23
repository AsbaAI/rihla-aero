# Revue de cohérence du 23 décembre 2026

> **Archive de la version 0.2.1** · Consulter le [nouvel audit de préparation V2](audit-parcours.md) pour la décision actuelle.

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

[Résumé du projet](../README.md) · [Parcours](parcours.md) · [Orchestration](orchestration.md) · [User stories](user-stories.md)

**Décision proposée pour la version 0.2.1** — Démonstration locale avec données fictives. Le passage en exploitation publique reste conditionné à une recette sur site. Cette revue vérifie la cohérence fonctionnelle du code et des scénarios. Elle ne constitue ni une certification ni une évaluation exhaustive des formulations en langage naturel.

## 1. Anomalies corrigées

| Observation avant correction | Comportement attendu en 0.2.1 | Preuve de régression |
| --- | --- | --- |
| Après Séoul, un numéro inconnu avec espaces pouvait reprendre RX101. Un contexte caché pouvait survivre à une clarification. | « Mon vol ZZ 999 » efface la sélection. « Où est ma porte ? » nécessite une nouvelle précision. | `test_ask_clears_outdated_selection` et navigateur |
| Un mot de salutation pouvait masquer une destination. Deux vols pour la même ville restaient ambigus même avec un numéro cohérent. | Une salutation seule accueille. Avec une ville, l’assistant résout la destination ou demande un numéro. | `test_explicit_number_resolves_repeated_city_only` |
| « Je cherche un petit café » pouvait être pris pour la perte d’un enfant. Une demande d’aide simple en anglais pouvait être rejetée. | Distinguer recherche d’un lieu, perte d’un bien, personne disparue et appel au personnel. | `test_family_and_object_loss`, `test_staff_and_exit_queries` |
| Une gare routière pouvait être confondue avec le train. Une demande de dépôt des bagages créait deux intentions. | Une intention unique suffit dans les exemples couverts et économise un appel au modèle. | `test_compound_service_needs_no_llm` |
| Un autre départ portant le même numéro pouvait remplacer le départ initial. | Lier le trajet à `flight_id`, y compris en reprise. Accepter le changement de porte du même départ, retirer le plan pour un autre départ. | `test_transfer_keeps_flight_identity_and_rechecks_gate`, `exercise_feed` |
| Un code arrivant à échéance pendant sa consommation pouvait laisser une session invalide. | Vérifier la validité pendant la reprise. Retirer la session créée si le code a disparu. | `test_transfer_expiring_during_resume` |
| Le guide, l’annonce et les listes des vols divergeaient une fois l’heure d’embarquement atteinte. Les libellés de retard pouvaient apparaître en anglais technique. | Appliquer la même limite à la borne et au serveur MCP. Désactiver les choix non confirmés et traduire le statut. | `test_mcp_boarding_cutoff_and_clock`, `test_status_retires_departure_and_targeted_ad`, `exercise_feed` |
| Une panne du programme dynamique ramenait les services à la date fictive. La durée de validité du plan pouvait dépasser celle de la source. | Garder l’heure courante pour les services. Borner la validité du plan par le programme et l’heure d’embarquement. | `test_outage_keeps_services_on_current_clock`, `test_fids_ttl_limits_guidance` |
| La présence de monde avant B02 pouvait encore supprimer une pause à B02. | Appliquer la pénalité uniquement si le centre est atteignable et autorisé. | `test_congestion_only_affects_reachable_corridor` |
| Des lignes OCR contradictoires ou un billet multi-tronçon décodé pouvaient laisser proposer un seul vol. | Renvoyer au choix manuel sur l’image ambiguë. Le candidat de billet reste à confirmer. | `test_multiple_legs_block_ocr_fallback`, `test_ocr_conflicting_candidates_require_manual_selection` |
| L’ordre de détection de deux silhouettes pouvait produire une fausse sortie. Une lecture à cadence réduite pouvait finir avant la durée du clip. | Prioriser les correspondances les plus proches et respecter la durée du clip. | `test_line_independent_of_detection_order`, `test_clip_duration_and_no_background_scan` |

## 2. Ce que couvrent les contrôles

| Contrôle | Portée |
| --- | --- |
| Python | 9 tests du moteur historique, 19 des agents, 20 du terminal, 16 de vision, 2 matrices de navigation, 1 contrôle documentaire et 3 relectures des vidéos. Soit 70 méthodes de test. |
| Matrice du graphe v2 | 23 632 combinaisons à l’intérieur des deux méthodes. Elles ne s’ajoutent pas aux 70 tests. |
| JavaScript et contrats | Vérification de la syntaxe des scripts, scénarios du budget, schémas et exemples v1. Ces schémas historiques ne valident pas les réponses v2. |
| Navigateur | Trois vidéos, caméra logicielle, scan confirmé, deux bornes, arabe, écran étroit, pause, mode sans marches, visite 3D, console et suspension par exercice. |
| Intégrations locales | Serveur HTTP de vols, changement de porte pendant une session, annulation, retard, réattribution du numéro, transport MCP stdio, RTSP local avec reconnexion. |

### Reproduire le nombre de cas

Le plan comprend 20 arcs. Tester aucune fermeture, chacune des 20 fermetures simples et chacune des 190 paires donne 211 configurations. Pour chaque configuration, on combine deux bornes, deux niveaux d’affluence, deux choix d’accessibilité et 14 demandes (trois vols avec ou sans café, cinq services et trois portes seules). Le produit vaut **211 × 2 × 2 × 2 × 14 = 23 632**.

Le [test de cohérence](../tests/test_coherence.py) énumère les chemins simples disponibles sans rappeler Dijkstra. Il compare le plus court aux trajets sans pause. Pour chaque guidage, il vérifie l’origine, les segments, la destination, les fermetures, l’arrivée et la marge. Une pause acceptée doit inclure le café, 10 minutes de pause et une marge positive. Les restrictions de marche sont vérifiées indépendamment des libellés de la carte. Ce test partage le plan fictif avec le logiciel. Il ne valide donc ni la géométrie physique ni l’exactitude des durées sur le terrain.

## 3. Recette en binôme

Commencer avec la configuration par défaut et un processus dédié aux tests. Le guide de [démarrage](../README.md) indique les commandes. Une personne joue le voyageur et l’autre pilote la console.

| Étape | Action | Critère de réussite |
| --- | --- | --- |
| 1 | B01, Essais vidéo 02, annuler puis recommencer et confirmer | Paris est proposé. Aucune porte avant confirmation. Ensuite A01, 29 min, marge −13 min. |
| 2 | Terminer, choisir RX101, ajouter le café | A03, 48 min et marge +37 min. |
| 3 | Activer la forte affluence en console, puis la retirer | 36 min par l’Est pendant l’affluence. Retour au direct à 30 min. Le choix du café peut être refait. |
| 4 | Demander le transfert et noter le code. Ouvrir B02 et le saisir | Un nouveau trajet de 22 min remplace celui de B01. Une seconde utilisation du code échoue. |
| 5 | Demander « Je cherche un petit café », puis « Je ne retrouve pas ma fille » | D’abord un lieu, puis la proposition d’aide au bon numéro de borne. La confirmation ouvre une demande locale, que l’opérateur peut acquitter. |
| 6 | Activer un exercice pendant le guidage et le lever | Borne suspendue, puis accueil vierge. Aucun trajet actif restauré. |
| 7 | Vérifier les indicateurs et exporter le CSV | Le fichier contient les 60 dernières tranches d’une minute, avec des agrégats. Les passages estimés peuvent compter plusieurs fois la même personne. |

Les consignes de [développement](../README.md#développement) reproduisent les tests. Pour lancer seulement les deux matrices, exécuter `python -B -m unittest discover -s tests -p "test_coherence.py" -v`. [Les exécutions GitHub Actions](https://github.com/AsbaAI/rihla-aero/actions) fournissent le résultat de chaque révision.

## 4. Points ouverts et décision de passage

- **Matériel.** Les tests emploient des images synthétiques, une webcam virtuelle, un serveur RTSP de test et un petit graphe ONNX. Précision de comptage, éclairage, foule, lecture de vrais formats, caméra USB physique et modèle entraîné nécessitent une mesure autorisée.
- **Dialogue.** Les réponses des fournisseurs de modèles sont simulées. La voix dépend du navigateur. Les phrases en darija sont partielles et la traduction de la langue des signes reste à concevoir avec les usagers concernés.
- **Exploitation.** Carte, vols et durées sont fictifs. Les demandes d’assistance restent locales. L’état en mémoire, le serveur MCP isolé et l’absence de routage vers un service opérationnel limitent ce prototype à un laboratoire.
- **Mesures.** La console cumule les franchissements des capteurs serveur. Les recalculs augmentent le compteur de trajets. Ces compteurs ne donnent pas un nombre de passagers uniques. La consommation en MAD et kWh repose sur des hypothèses réglables.
- **Maintenance.** La suite locale signale une dépréciation de l’utilisation de `httpx` par `Starlette TestClient`. La version de test actuelle fonctionne. Vérifier la migration du client de test lors de la prochaine actualisation des dépendances.

Les [histoires US29 à US34](user-stories.md) décrivent les prochaines validations et les responsables proposés. La conclusion vaut uniquement pour les conditions couvertes par ces essais.
