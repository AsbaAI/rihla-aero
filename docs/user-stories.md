# User stories et critères de recette

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

[Résumé du projet](../README.md) · [Parcours](parcours.md) · [Orchestration](orchestration.md) · [Audit V2](audit-parcours.md) · [53 cas de dialogue](../tests/fixtures/parcours.json)

Les **33 histoires US01 à US28 et US35 à US39** ont chacune un contrôle automatisé de référence. Le contrôle porte sur le critère cité, dans un environnement simulé. Les **six histoires US29 à US34** décrivent des travaux avant un pilote. Les priorités proposées sont P0 pour une décision de guidage ou une fonction critique, P1 pour le fonctionnement courant et P2 pour le confort ou l’optimisation.

## 1. Accueil et dialogue

| ID | Priorité | Besoin | Résultat observable | Contrôle |
| --- | --- | --- | --- | --- |
| US01 | P1 | Comme visiteur, je veux être accueilli quand je m’approche. | Le clip 01 déclenche la présence puis son retrait. | `test_clip_arrival_and_departure` |
| US02 | P1 | Comme voyageur, je veux poser ma question en français, anglais ou arabe. | La langue et le vol sont reconnus sur les exemples, avec repli sur la langue sélectionnée. | `test_language_and_selection` |
| US03 | P0 | Comme passager, je veux corriger ma destination sans reprendre un ancien vol. | Après RX101 puis « Mon vol ZZ 999 », aucune ancienne porte n’est proposée. | `test_reuse_only_for_a_recognized_follow_up` |
| US04 | P0 | Comme voyageur, je veux départager deux vols pour une même ville. | La ville seule demande une précision. Le numéro compatible lève l’ambiguïté. | `test_explicit_number_resolves_repeated_city_only` |
| US05 | P1 | Comme visiteur, je veux trouver une porte sans billet. | La demande « Porte A03 » donne un lieu du plan, sans numéro de vol ni droit au transfert. | `test_manual_gate_is_not_a_flight` |
| US06 | P1 | Comme usager, je veux trouver le bon mode de transport. | « Gare routière » et « bus station » restent distincts de l’accès ferroviaire. | `test_compound_service_needs_no_llm` |

## 2. Billet, trajet et continuité

| ID | Priorité | Besoin | Résultat observable | Contrôle |
| --- | --- | --- | --- | --- |
| US07 | P0 | Comme voyageur, je veux vérifier le vol lu avant d’accepter. | La webcam logicielle donne RX102, l’image disparaît, puis la confirmation ouvre A01. | `fake_camera` |
| US08 | P0 | Comme passager en correspondance, je veux éviter une mauvaise lecture de billet. | Un code BCBP multi-tronçon détecté empêche la sélection automatique par OCR sur cette image. | `test_multiple_legs_block_ocr_fallback` |
| US09 | P0 | Comme passager pressé, je veux connaître ma marge. | Pour Paris, la marge est de −13 min à B01 et de −5 min à B02. La pause reste indisponible. | `test_flight_matrix` |
| US10 | P1 | Comme voyageur en avance, je veux une pause réversible. | À B01 vers Séoul, accepter puis retirer le café fait passer le temps de 30 à 48 puis à 30 min. | `exercise` |
| US11 | P0 | Comme personne à mobilité réduite, je veux éviter les marches. | Tous les segments du trajet sans marches évitent les deux arcs centraux, y compris après fermeture. | `test_flight_matrix` |
| US12 | P1 | Comme visiteur, je veux accéder à un service depuis chaque borne. | Les cinq services et les trois portes sont vérifiés, y compris les cas sans chemin. Aucun horaire de vol n’est inventé. | `test_place_matrix` |
| US13 | P1 | Comme voyageur, je veux voir la prochaine étape. | La visite 3D s’ouvre et le bouton suivant affiche l’étape 2 sur 4 du trajet direct vers Séoul. | `exercise` |
| US14 | P0 | Comme voyageur, je veux reprendre ma route à B02. | Le code court est utilisable une fois. Le trajet vers Séoul depuis B02 prend 22 min sur l’horloge figée. | `test_one_time_transfer_recalculates` |
| US15 | P0 | Comme passager, je veux être averti si ma porte change. | RX101 passe de A03 à B04. Une annulation retire la carte. Un autre départ réutilisant le numéro impose une nouvelle sélection. | `exercise_feed` |
| US16 | P0 | Comme voyageur, je veux que le couloir derrière moi cesse d’influencer le trajet. | Une affluence centrale ne supprime plus la pause à B02. | `test_congestion_only_affects_reachable_corridor` |

## 3. Assistance, exploitation et intégration

| ID | Priorité | Besoin | Résultat observable | Contrôle |
| --- | --- | --- | --- | --- |
| US17 | P0 | Comme parent séparé de mon enfant, je veux savoir à qui parler. | L’assistance prime sur les lieux cités et identifie la borne. Aucune transmission à un service externe. | `test_assistance_takes_priority` |
| US18 | P0 | Comme visiteur, je veux éviter une fausse alerte. | « Je cherche un petit café » mène au café. Une valise perdue par un enfant reste un sujet bagage. | `test_family_and_object_loss` |
| US19 | P0 | Comme agent d’accueil, je veux traiter une demande locale une seule fois. | Les demandes identiques en attente partagent une référence. L’opérateur peut acquitter celle-ci. | `test_assist_and_ack` |
| US20 | P0 | Comme responsable de site, je veux suspendre les interactions pendant un exercice. | La carte et l’annonce disparaissent. À la levée de l’exercice, l’ancienne session reste fermée. | `admin_exercise` |
| US21 | P0 | Comme visiteur, je veux une session indépendante de celle du précédent voyageur. | Les contextes restent séparés et le serveur refuse une session expirée. | `test_expiry_and_isolation` |
| US22 | P0 | Comme exploitant, je veux limiter l’assistant au service aéroportuaire. | Les exemples hors périmètre ou sensibles sont recadrés sans appel au fournisseur. | `test_scope_and_privacy` |
| US23 | P1 | Comme responsable IA, je veux borner les appels au modèle. | Un arbitrage ne reçoit que des étiquettes admises. Une réponse hors liste entraîne un repli local. | `test_llm_allowlist` |
| US24 | P1 | Comme superviseur, je veux mesurer des passages cohérents. | Une apparition voisine d’une silhouette immobile ne crée plus de fausse sortie dans la séquence testée. | `test_line_independent_of_detection_order` |
| US25 | P1 | Comme technicien, je veux récupérer un flux caméra interrompu. | Un serveur RTSP de test constate deux connexions successives après une rupture. | `test_loopback_rtsp_reconnect` |
| US26 | P0 | Comme exploitant, je veux isoler la panne d’information des vols. | Une source indisponible bloque le guidage de vol et garde le plan des services utilisable. | `test_closed_feed` |
| US27 | P2 | Comme opérateur, je veux afficher une annonce pertinente en veille. | L’annonce ciblée disparaît dès que l’heure d’embarquement est atteinte. | `test_status_retires_departure_and_targeted_ad` |
| US28 | P1 | Comme intégrateur, je veux interroger les fonctions du laboratoire via MCP. | Le client local ouvre une session stdio et vérifie les outils en lecture seule. | `test_stdio` |

Les contrôles sont regroupés dans les fichiers [agents](../tests/test_agents.py), [vision](../tests/test_vision.py), [terminal](../tests/test_terminal.py), [matrice](../tests/test_coherence.py), [navigateur](../tests/browser_smoke.py) et [programme dynamique](../tests/browser_feed.py). Le [contrôle documentaire](../tests/test_docs.py) repère les références devenues orphelines. Le [simulateur de coûts](../tests/budget.test.cjs) vérifie séparément les profils de consommation et les limites de saisie.

## 4. Travaux à valider avant un pilote

| ID | Priorité | Besoin restant | Condition d’acceptation proposée | Responsable pressenti |
| --- | --- | --- | --- | --- |
| US29 | P0 | Comme voyageur, je veux retrouver les vrais repères du terminal. | Carte versionnée, zones autorisées et parcours sans marches approuvés après une marche de vérification. | Exploitation et accessibilité |
| US30 | P0 | Comme compagnie, je veux que les portes suivent le programme officiel. | Comparer les flux de préproduction, traiter annulation, changement de date, doublon et interruption, puis faire signer la recette. | Intégration et exploitant |
| US31 | P0 | Comme agent, je veux recevoir une demande réelle. | Exercice autorisé de bout en bout avec destinataire identifié, accusé de réception, délai convenu et solution de secours en cas d’échec. | Responsable des opérations |
| US32 | P0 | Comme visiteur, je veux un usage compréhensible de la caméra et de la voix. | Vérifier l’information sur site, le mode sans caméra et micro, les traitements externes et les durées de conservation. | Responsable des données |
| US33 | P1 | Comme technicien, je veux dimensionner les bornes réelles. | Mesurer erreurs de comptage et de lecture sur scènes autorisées, latence p95, consommation à la prise et stabilité des sources USB, IP et YOLO. | Vision et infrastructure |
| US34 | P1 | Comme exploitant, je veux plusieurs bornes résilientes. | Tester concurrence, panne du serveur, reprise, droits des opérateurs, historique des réglages et cohérence des clients MCP et HTTP. | Plateforme et exploitation |

Les seuils de précision et de latence restent à convenir avec le site. Le suivi individuel par image et la traduction de la langue des signes ne font pas partie de cette recette.

## 5. Accueil et reprise entre les bornes

| ID | Priorité | Besoin | Résultat observable | Contrôle |
| --- | --- | --- | --- | --- |
| US35 | P0 | Je veux pouvoir m’arrêter devant l’écran et être salué. | Un visage frontal reste stable 4 s. Aucune validation à 3,999 s. | `test_four_seconds_of_continuous_attention` |
| US36 | P0 | Je veux passer sans déclencher le dialogue. | La perte de frontalité ou plusieurs visages annulent le délai. | `test_loss_of_attention_resets_timer` |
| US37 | P0 | Je veux conserver mes choix sur les trois bornes pendant une heure au plus. | Le code long restaure mes options, recalcule le trajet et peut être supprimé. | `exercise_return` |
| US38 | P0 | Je veux éviter qu’un inconnu voie mon vol. | Une seule tenue compatible peut suggérer la reprise. Le code reste obligatoire. Deux fiches compatibles écartent la suggestion. | `test_single_hint_requires_code_and_duplicates_suppress` |
| US39 | P1 | Je veux poursuivre après avoir dit merci. | La reprise vers un service reste possible après un remerciement. | `test_service_survives_thanks` |
