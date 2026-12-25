# Control Center · socle multisectoriel

Ce dossier est indépendant des lanceurs, de la console et du serveur de NourIA. La première livraison est un simulateur local. Elle permet de valider les écrans et les règles de commande avant de créer le service de gestion du parc.

## Essai sans interrompre la borne

À partir de ce dossier avec Node.js 24, exécuter `node build.cjs` et ouvrir `dist/Control-Center.html` dans un navigateur. Le fichier inclut la police Manrope et sa licence. Il ne nécessite ni serveur, ni port, ni clé. Ne fournir aucune donnée réelle.

1. Filtrer **Atlas Motors → Casablanca · Showroom** puis ouvrir **Nora**. Choisir un profil, ajuster le modèle et les plafonds, appliquer, confirmer et consulter **Journal**. Rouvrir la fiche pour restaurer les réglages antérieurs.
2. Tester une pause, une reprise, un arrêt et un démarrage. Le journal liste les commandes confirmées et leur version. Une commande invalide ou fondée sur une révision obsolète est rejetée.
3. Sélectionner **NourIA**. La fiche ne propose aucune commande. Les graphiques d’activité n’attribuent aucune valeur à cette borne. Le statut « Protégé » décrit la politique du panel et ne confirme pas la disponibilité du service.
4. Utiliser **Réinitialiser** pour effacer les opérations locales. Les données de simulation sont temporaires et propres à l’onglet via `sessionStorage` si disponible. Après fermeture, elles peuvent disparaître. Si le navigateur interdit le stockage, elles restent en mémoire jusqu’au rechargement.

Les huit agents fictifs couvrent cinq secteurs. L’aéroport est représenté uniquement par NourIA. Les configurations, latences, volumes et coûts sont des exemples sans consommation réelle. Les filtres sont des outils de navigation. Ils ne constituent pas une gestion des droits.

### Modèle de données et limites

- `fleet.js` définit le catalogue, les règles de transition et la génération déterministe d’historique. Aucun client réseau. `panel.js` gère le rendu, les dialogues et le journal. Le navigateur interdit les connexions via `connect-src 'none'`. Aucun accès aux fichiers de réglages, commandes ou identifiants NourIA.
- Les états courants changent lors d'une action confirmée. Les séries historiques restent figées au 30 juin 2026, heure de Casablanca. Une période de 24 h contient 24 valeurs horaires. Les périodes de 7 et 30 jours additionnent les mêmes mesures horaires par journée. Le 30 juin conserve donc le même total dans les trois vues. La courbe pointillée représente la période précédente de même longueur. Le curseur donne les deux valeurs au clavier et au toucher.
- Chaque vue calcule ses agrégats sur le périmètre sélectionné. Latence et résolution sont pondérées par les conversations. Les coûts historiques sont estimés sur le modèle d’origine. Le graphique affiche au plus 60 points. Les filtres d’état et de recherche s’appliquent au tableau uniquement.
- Les profils proposent des valeurs de départ modifiables. Les plafonds, la facturation et la compatibilité des fournisseurs restent à faire respecter par le futur service. La configuration précédente est restaurable une fois. La version augmente à chaque commande.
- Un redémarrage représente la transition simulée jusqu’à son résultat, sans interruption d’un processus ni déconnexion. Aucun suivi en direct, aucune authentification réelle et aucune orchestration externe dans cette version.

## Recette

Exécuter dans ce dossier `node fleet.test.cjs` et `node build.cjs`. Pour la recette navigateur, installer Playwright dans un environnement Python séparé et exécuter `RIHLA_BROWSER=/chemin/vers/chromium python -B browser_test.py`. La recette intercepte la page en mémoire, échoue en cas de requête externe, vérifie la protection NourIA, les commandes, la restauration, les filtres et quatre largeurs d’écran. La variable facultative `CONTROL_SCREENSHOTS` accepte un dossier de captures existant. La validation GitHub dédiée ne lance aucun serveur NourIA.

## Plan de développement après validation de la simulation

| Lot | Périmètre et critère de sortie |
| --- | --- |
| 1 · Registre | Déployer une API FastAPI et une base PostgreSQL propres au panel. Séparer organisation, site, équipement, agent et déploiement. Ajouter l’identité OIDC, les rôles et un contrôle d’appartenance côté serveur. Un opérateur d’une organisation ne peut lire ni modifier les agents d’une autre. |
| 2 · Mesures | Un agent factice publie des mesures horodatées et des signaux de présence. Les tests couvrent doublons, retards, coupures et reprise. Conserver la dernière valeur connue avec son âge, marquer le signal périmé et laisser vides les périodes manquantes. Aucune conversation brute nécessaire. |
| 3 · Commandes | Raccorder seulement des agents de test isolés. Autoriser les commandes par cible et rôle. Tester accusé de réception, expiration, conflits de version, arrêt progressif, restauration et journal durable. L’arrêt immédiat demande un droit distinct et une confirmation explicite. |
| 4 · Configuration IA | Référencer des secrets dans un coffre côté serveur. Valider les capacités des modèles, quotas et budgets à chaque appel. Évaluer le profil en laboratoire sur des requêtes fictives avant publication progressive. |
| 5 · Pilote | Piloter un agent dédié hors NourIA. Simuler la perte totale du panel et vérifier que l’assistant continue de traiter ses sessions. Préparer un éventuel connecteur de télémétrie NourIA séparé, en lecture seule et désactivé par défaut. |

### Contrat cible pour les lots 1 à 3

Ces routes sont proposées pour le futur service du panel. Elles ne sont pas exposées par le simulateur.

| Opération | Comportement attendu |
| --- | --- |
| `GET /v1/agents?site_id=…` | Pagination, périmètre du compte, état constaté, dernière observation, révision et commandes permises. |
| `GET /v1/agents/{id}/metrics?from=…&to=…&step=…` | Séries UTC, compteurs, taux et couverture, sans identifiants de passagers. |
| `POST /v1/agents/{id}/revisions` | Valider un brouillon de configuration avec `If-Match`. Rejeter une révision dépassée avec HTTP 412. |
| `POST /v1/agents/{id}/commands` | Valider autorisation, cible, révision et date d’expiration. Utiliser une clé d’idempotence, renvoyer HTTP 202 et un identifiant de commande. Refuser toute cible protégée, y compris en traitement groupé. |
| `GET /v1/commands/{id}` | Distinguer demande acceptée, reçue par l’agent, exécutée, échouée et expirée. Seul l’accusé d’exécution change l’état constaté. |

**Continuité de service.** Le panel ne doit pas devenir une dépendance du parcours passager. L’agent conserve localement sa dernière configuration validée. Les mises à jour s’appliquent entre les sessions, avec contrôle de santé et retour à la version précédente en cas d’échec. Une commande expirée ne doit jamais se déclencher à la reconnexion. Conserver NourIA hors des groupes pilotables et sans canal de commande. Ne partager ni base de données, ni secret d’administration, ni processus de démarrage.
