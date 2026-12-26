# NOURIA · Préproduction et recette sur borne fixe

**Usage interne avec un plan d’essai.** Ce kit sert à tester la préparation du site sans modifier la démo Render. Il ne doit pas guider les passagers d’un aéroport en service. Le démarrage utilise uniquement la boucle locale de la borne. Les identifiants fournis dans l’URL ne changent jamais son emplacement.

## Installer le kit

Extraire le ZIP sur un poste Linux de recette équipé de Python 3.12 et de la base des fuseaux horaires du système. Ouvrir un terminal dans le dossier extrait. L’installation des dépendances nécessite un accès au dépôt de paquets ou à son miroir interne.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-integration.txt
export NOURIA_MODE=integration
export NOURIA_KIOSK_ID=B01
export NOURIA_SITE_FILE="$PWD/examples/site-integration.json"
python -m services.integration --check
python -m services.integration --probe
python -m services.integration --port 8770
```

Ouvrir [la borne de recette](http://127.0.0.1:8770/) depuis le même poste. La première commande de contrôle valide la configuration hors ligne. La seconde contrôle aussi la source des vols si elle est activée. Un échec donne un code de sortie non nul. Ne pas utiliser `start.py`, ce lanceur reste réservé au laboratoire. Ne pas partager de variables avec une instance Render ou la démo interactive.

## Recette de dix minutes

1. Vérifier les mentions « Intégration · Plan d’essai » et « XXX · B01 · Entrée ». Le tableau des départs doit être absent. Une recherche de RX103 ne doit pas afficher un vol de simulation.
2. Rechercher la pharmacie. Le plan d’essai prévoit trois minutes avec marches. Cocher « Trajet sans escalier » puis recommencer. Le trajet doit passer par le point information et annoncer cinq minutes.
3. Basculer en arabe pendant le guidage. Comparer le tracé et les indications avec le français. Les gestes gauche et droite conservent leur sens physique.
4. Terminer. Vérifier l’effacement du texte, du trajet et de la préférence d’accessibilité. Après 60 secondes sans interaction, la langue revient au français.
5. Saisir « J’ai perdu mon enfant ». La borne indique sa position et invite à solliciter le personnel. **Aucun appel n’est envoyé.** Vérifier que le bouton d’aide affiche toujours ces consignes si le réseau est coupé après chargement.
6. Arrêter le processus avec Ctrl+C. Relancer avec `NOURIA_KIOSK_ID=B02`. L’information est derrière le passager au départ de B02. Le navigateur ne peut pas choisir une autre borne.

## Questions et formulations

La borne d’intégration reste textuelle. Le profil d’essai n’ouvre ni caméra ni micro. La réponse `decision=reply` affiche une phrase contrôlée, sans ouverture de trajet. Les alertes passent par la décision `staff` avec `delivered=false`. Le bouton d’aide reste opérationnel hors connexion après le chargement.

Par défaut, les questions, le catalogue et le choix de formulation sont traités localement. Pour une recette autorisée du sélecteur, renseigner côté serveur `NOURIA_LLM_SELECTOR=1`, `RIHLA_LLM_URL` (URL HTTPS complète d’un point de terminaison compatible Chat Completions ou Responses), `RIHLA_LLM_MODEL` et le secret `RIHLA_LLM_TOKEN` si nécessaire. Utiliser un modèle compatible avec l’API et les paramètres demandés. Pour Responses, vérifier la prise en charge de `reasoning.effort=low`. Le paramètre `RIHLA_LLM_CALLS_PER_MIN` fixe la limite par processus, huit par défaut. La valeur zéro suspend les sélections.

Le champ `selector_config` de `/ready` vaut `local`, `unavailable` ou `ready`. Il décrit la configuration, sans vérifier la clé ni la disponibilité du fournisseur. Une panne de ce module facultatif ne bloque ni le guidage ni l’aide. Seules six intentions de courtoisie en français peuvent utiliser le sélecteur. Il reçoit un sujet, deux formulations, la langue et une liste d’historique vide. Un délai de 650 ms, une clé invalide ou une erreur conserve la réponse locale. Aucun texte libre du modèle n’est affiché. La désactivation consiste à retirer `NOURIA_LLM_SELECTOR` puis à redémarrer le service.

Pour la recette, essayer « Qui êtes-vous ? », « J’ai une poussette », « J’ai perdu mon enfant » et « Quel temps fait-il à Dakar ? ». Seule la première demande est admissible au sélecteur. La dernière ne doit pas guider vers un vol. Le catalogue reste à faire approuver par l’exploitant avant tout usage réel.

Les 30 cas du rapport servent aussi de tests HTTP. Avec le plan d’essai sans vols, la pharmacie est cartographiée et le trajet est disponible. Le comptoir d’enregistrement doit être vérifié sur l’écran des départs. La gare ne figure pas sur le plan et la borne demande de choisir un service disponible. Les cas 12 et 13 renvoient tous deux `flights_offline`.

## Préparer les données du site

Dupliquer `examples/site-integration.json` hors du dépôt et pointer `NOURIA_SITE_FILE` vers sa copie en lecture seule. Affecter un nouvel identifiant `revision` à chaque modification. L’exemple XXX ne représente pas Casablanca. Le format 1 décrit un schéma à un seul niveau, sans localisation continue.

| Champ | Contrôle avant la recette |
|---|---|
| `airport`, `timezone` | Code à trois lettres, fuseau IANA du tableau des départs. Vérifier aussi l’horloge système. |
| `kiosks` | Origine et direction du regard du visiteur face à l’écran. Confirmer physiquement chaque position. |
| `points` | Coordonnées distinctes de 0 à 100, x vers l’est, y vers le sud. Libellés en français, anglais, arabe, espagnol et darija. |
| `links` | Un sens par liaison. Uniquement des segments horizontaux ou verticaux. Durée en minutes entières, ouverture et absence de marches explicites. |
| `poi.help` | Au moins un chemin ouvert sans marche depuis chaque borne. Un plan qui ne le garantit pas empêche le démarrage. |
| `reserve_min` | Marge à convenir avec l’exploitant pour l’avertissement de temps limité. Ce réglage ne certifie aucune correspondance. |

Le moteur cherche le trajet ouvert le plus court. Il exclut chaque liaison avec marches sur demande. Le choix « sans escalier » ne garantit pas l’accessibilité complète d’un chemin. Les contrôles de largeur, de pente, de circulation autorisée et de disponibilité des ascenseurs restent à réaliser sur site. Seuls les trajets validés par l’exploitant doivent figurer dans le plan. Les fermetures sont statiques. Après modification, contrôler le fichier, redémarrer la borne, recharger le navigateur et vérifier les deux sens de chaque trajet concerné.

## Tester le connecteur de départs

Le profil fourni fixe `flights` à `false`. Il n’accepte aucune variable FIDS. Pour tester un flux de recette autorisé, passer ce champ à `true` dans une copie du plan, adapter les portes et définir `RIHLA_FIDS_URL` côté serveur. Le connecteur attend du JSON normalisé via HTTPS. HTTP est réservé à la boucle locale. Un éventuel jeton Bearer `RIHLA_FIDS_TOKEN` doit provenir du gestionnaire de secrets de l’exploitant. Aucun secret dans le plan, le ZIP, le navigateur ou le dépôt.

Exemple de structure fictive à remplacer par un instantané horodaté par la source.

```json
{
  "as_of": "2026-01-01T12:00:00Z",
  "revision": 12,
  "flights": [
    {"id":"test-745","code":"XX745","city":"Dakar","gate_id":"gate.C12",
     "boarding_at":"2026-01-01T14:00:00Z","state":"PLANNED"}
  ]
}
```

Un instantané de plus de 60 secondes ou daté de plus de 5 secondes dans le futur est refusé. L’exemple ci-dessus est purement documentaire. Chaque départ doit avoir un identifiant stable et unique. Conserver la progression des révisions entre instantanés. En l’absence de révision, l’ordre repose sur les horodatages. Le contrôle des retours en arrière est en mémoire et repart au redémarrage. Le flux doit déjà correspondre au bon aéroport. Aucun filtrage multi-aéroports n’est réalisé.

Seuls les départs `PLANNED` avec code non ambigu, embarquement futur et porte accessible depuis la borne sont proposés. Une modification de porte, d’identité ou d’heure retire le guidage affiché au prochain contrôle. Le navigateur interroge le serveur toutes les cinq secondes environ. Le serveur conserve un instantané jusqu’à cinq secondes, ou trois secondes après erreur. Le délai dépend du réseau. La borne n’ajoute jamais de départ de démonstration en cas de panne.

## Supervision et retour arrière

| Vérification | Résultat attendu |
|---|---|
| `GET /health` | 200 si le processus répond. Le champ `production_ready` reste faux. |
| `GET /ready` | 200 si le profil demandé est disponible, 503 si le flux demandé est indisponible. Un tableau vide peut être valide. |
| Perte du flux | Les services du plan restent utilisables. L’opérateur doit être averti. Ne pas retirer toute la borne du service sur le seul 503. |
| Mauvaise borne ou plan refusé | Laisser l’écran hors service et remettre la dernière paire de versions du kit et du plan contrôlée ensemble. Relancer les deux contrôles. |
| Défaut constaté sur place | Suspendre le guidage sur les bornes touchées et orienter vers le personnel. Ne jamais basculer vers la démo. |

La recette est tactile et textuelle, avec un avatar local et un schéma numéroté. Le profil isolé ne propose ni capture audio ou vidéo, ni analyse des passagers, ni scan du billet, ni reprise par QR, ni console opérateur. La démo existante conserve ces fonctions dans son environnement. Aucune conversation n’est enregistrée par ce service. Le processus ne journalise pas les accès HTTP par défaut.

## Conditions pour un pilote en aéroport

- Faire signer par l’exploitant le plan, les cheminements autorisés par zone, les traductions, les durées et la procédure de fermeture de trajet. Prévoir les étages et les mises à jour en exploitation.
- Valider le raccordement au système de vols de recette, les changements de porte, les annulations, les ambiguïtés et les pertes réseau. Vérifier la reprise après redémarrage et l’absence d’itinéraire périmé.
- Définir une prise en charge humaine supervisée avec accusé de réception, localisation de borne et procédure de secours. Tester avec des agents habilités en exercice.
- Définir le durcissement du poste, l’authentification de la borne, le chiffrement, la supervision, les mises à jour, les alertes et le retour arrière avec l’équipe informatique du site.
- Avant toute activation du micro, de la caméra ou de la continuité entre bornes, valider finalités, information des voyageurs, conservation, hébergement et formalités applicables avec le responsable de traitement et les interlocuteurs CNDP compétents.
- Faire une recette matérielle avec voyageurs et personnel, notamment en fauteuil, en ambiance bruyante, à faible vision et en cas de refus des capteurs. Le test Chromium ne constitue pas une validation terrain.
