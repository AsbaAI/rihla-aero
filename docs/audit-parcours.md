# Audit NourIA V2 · Préparation de la version finale

**Décision du 23 décembre 2026**. L’équipe peut démarrer les développements de la version finale sur le laboratoire. La mise à disposition du public en aéroport reste bloquée. Un trajet fictif et une demande d’assistance sans destinataire opérationnel seraient dangereux sur une borne en libre-service.

La référence de départ est [47fb63f](https://github.com/AsbaAI/rihla-aero/commit/47fb63f). Cette revue porte sur la borne V2, l’API, la vision, les agents, la console, le simulateur de parc et leur documentation. Le client du Sprint 0 et les supports filmés précédemment sont des archives. Le [parcours](parcours.md) fait foi pour la version actuelle.

## 1. Parcours observé

| Étape et preuve | Observation dans la version candidate | Point restant à vérifier |
| --- | --- | --- |
| [01 · Écran initial](apercus/audit-v2/01-accueil.webp) et [02 · Salut](apercus/audit-v2/02-salut.webp) | Cinq langues, voix, clavier et tactile. Le salut en grand se retire à la première interaction. | Calibrer le champ pour distinguer un passant d’un visiteur. Tester le volume dans le hall. |
| [03 · Couleurs](apercus/audit-v2/03-couleurs.webp) et [04 · Match](apercus/audit-v2/04-match.webp) | Indice de couleur simulé à l’écran. Correction manuelle prioritaire, y compris sans préférence. | Un vêtement uni peut ressembler au maillot. L’opérateur renseigne le score. |
| [05 · Double demande](apercus/audit-v2/05-services.webp) | Les deux choix sont explicités. Fermeture sans choix, sans ancien plan. | Seul le couple toilettes et prière possède cette sélection dédiée. Les combinaisons générales et le guidage à plusieurs étapes restent à concevoir. |
| [06 · Prière](apercus/audit-v2/06-priere.webp), [07 · Flèche](apercus/audit-v2/07-gauche.webp) et [08 · Toilettes](apercus/audit-v2/08-toilettes.webp) | Plan et texte cohérents avec la première direction. Flèche rejouable. L’écriture de droite à gauche ne change pas la direction physique. | Vérifier l’orientation du passager à chaque implantation, les étages et les temps réels. |
| [09 · Enfant perdu](apercus/audit-v2/09-enfant.webp) | L’alerte interrompt le trajet et indique la borne. Un enregistrement volontaire est local. | Aucune intervention externe. Établir un circuit humain avec un responsable et un délai contractuel. |
| [10 · Embarquements](apercus/audit-v2/10-embarquement.webp) | Tri chronologique, filtrage par destination et nouveau contrôle avant affichage de la porte. | Le schéma fournit l’embarquement. Ajouter un horaire distinct si le site souhaite annoncer un décollage. |
| [11 · Marge insuffisante](apercus/audit-v2/11-prioritaire.webp) et [12 · En avance](apercus/audit-v2/12-avance.webp) | Une marge nette négative privilégie la porte. Une pause ne peut être proposée qu’après vérification du temps. | Valider les réserves, files, clôtures de porte et bons avec les partenaires. |
| [13 · Arabe](apercus/audit-v2/13-arabe.webp) et [14 · Confort](apercus/audit-v2/14-confort.webp) | Lecture RTL en 390 × 844 et options accessibles en portrait 1080 × 1920. | Tester la portée physique, le lecteur d’écran et la compréhension avec un panel de voyageurs. |
| [Console · Flux](apercus/audit-v2/flux.webp), [agents](apercus/audit-v2/agents.webp) et [parc autonome](apercus/audit-v2/parc.webp) | Mesures de test par zone et configuration de la borne dans la console. Le parc affiche une simulation séparée. | Valider les comptages et définir l’autorité de commande du futur parc. |

![L’écran indique qu’aucun service externe n’a été contacté et affiche la borne B01.](apercus/audit-v2/09-enfant.webp)

## 2. Anomalies et corrections

P0 concerne la sécurité ou une indication de trajet incorrecte. P1 désigne un parcours perturbé. P2 concerne le confort ou la lisibilité.

| Priorité | Reproduction ou constat | Correction et contrôle de régression |
| --- | --- | --- |
| P0 | Le bouton Assistance pouvait laisser réapparaître le trajet après le signalement d’un enfant perdu. La réponse écrite laissait aussi le message d’attente derrière la fenêtre. | Effacement du plan, du contexte transférable et du texte d’attente. Numéro de borne explicite, rappel du caractère local, bouton réessayable en cas d’échec. `test_touch_urgent_help_retires_route`, `browser_passenger.py`. |
| P0 | La détection linguistique confondait certaines recherches de services avec une disparition et manquait des variantes familiales. | Gestion prioritaire des enfants isolés et des parents introuvables. Les tests incluent « Où sont mes parents ? », les pertes d’objet et les demandes mixtes. « Je ne trouve pas les toilettes pour mon fils » mène aux toilettes. L’assistance prioritaire ne consulte ni les vols ni le modèle. `test_passenger_questions.py`. |
| P1 | [Avant, le prochain vol redemandait un numéro](apercus/audit-v2/avant-0.webp). L’accueil n’était pas trié chronologiquement. | Liste des embarquements confirmés, départ lié à son identifiant, traitement des ex æquo, de minuit, des doublons et du flux expiré. La sélection se ferme si le tableau change. |
| P1 | [Avant, une double demande ouvrait seulement les toilettes](apercus/audit-v2/avant-2.webp). | Deux choix dans l’ordre demandé, sans classement externe. La préférence sans marches est conservée. Test de l’invalidation du trajet précédent. |
| P1 | Le clip billet a déclenché une proposition indisponible pendant une passe Chromium. Le code exact à l’origine de cet échec intermittent n’a pas été enregistré. | Deux lectures OCR concordantes avant proposition. La vidéo poursuit la capture pour un numéro inconnu. Un code optique exploitable reste prioritaire. `test_partial_text_never_supersedes_a_barcode`, clip 02 et webcam virtuelle. |
| P1 | [Avant, le dialogue Match demandait d’autoriser une caméra supplémentaire](apercus/audit-v2/avant-match.webp). | Détection locale sur la caméra d’accueil configurée. Révocation au changement de match. Suppression de l’ancien message audio. `test_jersey.py`, `browser_match.py`. |
| P1 | Le simulateur de parc levait une erreur au clic sur un graphique sans données. Pour le 30 juin, les vues 24 h, 7 j et 30 j indiquaient respectivement 7 825, 10 661 et 7 166 conversations. | Écouteur retiré sur graphique vide. Les trois vues agrègent les mêmes heures et indiquent 7 825 conversations fictives le 30 juin. `control-center/fleet.test.cjs` et `browser_test.py`. |
| P2 | Le libellé Assistance disparaissait après interaction, même sur grand écran. | Le texte reste visible à partir de 1 280 px. Sur petit écran, contrôler en situation réelle la compréhension du pictogramme. |

## 3. Conditions de vérification

- **Code et API**. Python 3.12, contrats, tests du moteur et du serveur, lecture des clips, syntaxe JavaScript, budget et tests Node du parc. Les [53 formulations](../tests/fixtures/parcours.json) sont des sous-cas du routeur. Elles ne constituent pas 53 visites intégrales de la borne.
- **Navigateur**. Chromium sur des serveurs temporaires. Les [captures numérotées](apercus/audit-v2) proviennent de cette recette avec données fictives et événements de présence injectés. La direction a été rejouée en mouvement réduit. Les scénarios dédiés testent également l’animation normale, le micro simulé, les changements de porte via HTTP, la caméra virtuelle, deux bornes, les offres et l’administration. Les captures de flux utilisent des clips et un historique de test.
- **Vision**. Diagnostic avec les poids locaux YuNet et YOLO11n, OpenCV 5.1, Tesseract, trois clips et 48 films de guidage. Inférences du détecteur de personnes sans repli en mode mouvement sur les entrées testées. Modèle d’âge chargé sur une image vide, puis comportement du consentement vérifié sur des données synthétiques. Ni photo de passager ni caméra physique dans cette revue.
- **Limites**. Aucun accès au FIDS de l’aéroport, aux agents terrain, à une caisse de partenaire ou à une API payante de modèle. Aucune validation de précision statistique, de tenue en charge prolongée, de conformité réglementaire, d’accessibilité complète ou de cybersécurité en production. Le graphique de flux compte des passages estimés. Une personne peut contribuer plusieurs fois.
- **Reproduction**. Voir [README](../README.md), les [commandes de CI](../.github/workflows/tests.yml), le [contrôle du parc](../.github/workflows/control-center.yml) et la [procédure de vision](vision.md). Consulter le résultat de la CI du commit livré pour les versions installées et les tests optionnels ignorés.

## 4. Lots à développer et conditions de passage

| Ordre et responsable proposé | Travail attendu | Preuve requise avant ouverture |
| --- | --- | --- |
| 1 · Exploitation et assistance | Définir la procédure enfant perdu, urgence médicale et assistance. Raccorder la file au poste habilité, avec accusé, relance, indisponibilité et consigne hors ligne. | Exercice de bout en bout dans chaque langue. Aucun statut de remise sans accusé vérifiable. Délai et secours de remplacement approuvés par le site. |
| 2 · Opérations aériennes et cartographie | Raccorder le programme réel via un adaptateur FIDS/AODB en lecture seule. Modéliser les zones autorisées, contrôles, ascenseurs, fermetures, portes et temps. | Parcourir chaque trajet dans les deux configurations d’accessibilité. Rejouer annulation, panne, horaire modifié et réattribution d’un vol. Retirer toute indication invalide. |
| 3 · Infrastructure et données | Conserver la capture et les modèles sur un poste local administré. Versionner les plans et profils. Prévoir un service de site authentifié, des rôles et un journal d’exploitation. | Redémarrage, perte réseau, reprise, restauration et retour arrière testés. Aucune clé dans le navigateur public. Revue des durées de conservation et de l’information fournie avant capture. |
| 4 · Expérience et vision | Essais en heures creuses et de pointe avec personnel, voyageurs volontaires et personnes à mobilité réduite. Vérifier caméra, son, gestes et langues. | Mesurer temps de réponse p50 et p95, faux réveils, erreurs de direction, erreurs de comptage par zone et faux positifs des couleurs sur une référence annotée. Faire approuver les seuils avant les essais. Désactiver toute option non concluante. |
| 5 · Parc, agents et commerce | Définir les commandes distantes, leur périmètre, leur confirmation et leurs journaux. Raccorder la caisse et les offres si retenues. Valider données, coûts et droits des modèles. | Tester la séparation des sites, le refus des commandes non autorisées, une double utilisation de bon et l’indisponibilité du modèle. Le pilote peut démarrer avec commerce et personnalisation désactivés. |

### Architecture de référence proposée

La maquette repose sur **un processus FastAPI**, un profil JSON local et de la mémoire volatile. Les sessions, codes, demandes, bons et compteurs sont perdus lors d’un redémarrage. La console locale règle la borne. Le [Control Center](../control-center/README.md) ne reçoit aucune télémétrie NourIA et ne lui envoie aucune commande.

Pour le pilote, conserver le rendu et la vision sur la borne. Placer l’API, les plans versionnés et l’adaptateur des vols sur le réseau administré du site. Envisager PostgreSQL pour les configurations, événements opérationnels et agrégats autorisés, et un cache à expiration pour les sessions si plusieurs processus doivent les partager. Séparer les clés d’administration, de caisse et de modèle. Garder les images hors des bases et des journaux.

Utiliser les règles locales pour les urgences, le vol et le calcul du chemin. Le classifieur facultatif reçoit des étiquettes de services, jamais le billet. La dictée du navigateur suit une autre chaîne technique et peut utiliser un service externe. Avant ouverture, faire approuver le traitement vocal ou le remplacer par une transcription locale. L’analyse d’âge reste réservée à l’essai privé volontaire. Le confort doit rester accessible indépendamment de toute estimation.

**Prochaine décision**. Organiser une recette fermée sur le matériel prévu, avec le responsable de l’assistance et le propriétaire du programme de vols. Chaque blocage P0 doit disposer d’une preuve de résolution et d’une procédure de repli avant une décision d’ouverture au public.
