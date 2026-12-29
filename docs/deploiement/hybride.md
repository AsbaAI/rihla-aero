# Déployer le kit plan en architecture hybride

[Retour au choix des profils](README.md) · [Plan local](plan.md) · [Configuration facultative](../../deploy/hybride.env.example)

**Périmètre** · le graphe, les décisions de guidage et les réponses sensibles restent sur le site. Le système d’affichage des informations de vol (FIDS) et le sélecteur de formulation sont deux dépendances indépendantes. Les activer séparément pour attribuer les pannes et les coûts.

![Le service est calculé localement. Un vol demande la validation de la porte auprès de la source autorisée. Une salutation peut utiliser le sélecteur distant.](schemas/hybride.svg)

[Source du schéma](schemas/hybride.dot). Les appels distants sont en pointillé. Si une porte est invalide, le kit refuse le guidage du vol. Les trajets vers les services locaux restent disponibles.

## 1. Établir le contrat et le réseau

- Séparer la borne, le réseau d’exploitation et le service qui expose les données. Utiliser une passerelle en lecture seule normalisant un environnement FIDS de **recette**. N’accorder aucun accès direct à une base de production.
- Autoriser uniquement les destinations HTTPS approuvées par DNS et pare-feu. Prévoir l’heure synchronisée, la chaîne de confiance, des délais d’attente, des limitations de débit et la révocation. Tester la confiance depuis le processus Python. Un navigateur qui accepte un certificat ne garantit pas la confiance du client HTTP Python.
- Enregistrer pour chaque dépendance son propriétaire, sa région, le sous-traitant éventuel, les données admises, la durée de conservation et le coût maximal dans la [fiche site](modeles/site.md). Définir les conditions de suspension et un responsable d’astreinte.
- Les exemples `example.org` sont réservés. Faire générer `/etc/nouria/hybride.env` par le gestionnaire de secrets, propriété root, mode 0600. Supprimer les variables non utilisées. Ne jamais coller de jeton dans le dépôt, une URL, une commande ou une capture. L’[unité plan](../../deploy/nouria-plan.service) charge ce fichier après `plan.env`.

## 2. Départs uniquement

Créer une **nouvelle révision** du plan, `flights=true`, avec des portes qui existent dans le flux. Maintenir le sélecteur à 0. Le fichier complémentaire ne contient que `RIHLA_FIDS_URL` et, si nécessaire, `RIHLA_FIDS_TOKEN` pour le jeton Bearer. Utiliser une URL complète, sans identifiants, paramètres ni fragment. HTTP est réservé à la boucle locale. Exclure redirections et compression. Le flux JSON est limité à 512 Kio et 1 000 départs.

**Contrat d’un instantané**, exemple documentaire à régénérer avec l’heure de la source à chaque requête.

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

`as_of` doit dater de moins de 60 s et ne pas dépasser l’heure du serveur de plus de 5 s. Date et heure avec décalage obligatoire. Chaque identifiant est unique et stable. Maintenir une révision croissante en cas de changement, ou des horodatages ordonnés sans révision. La mémoire des versions se perd au redémarrage. Exiger aussi l’ordre côté source. Un départ doit être `PLANNED`, futur, de code non ambigu et de porte joignable. Une liste vide peut être valide.

### Exercice autonome de rupture de flux

Utiliser une copie de travail de la recette hors service, sans instance existante sur 8770 ou 8771. Dans un premier terminal à la racine du dépôt multimédia, lancer le [simulateur](../../examples/airport_feed.py).

```bash
python3.12 -B examples/airport_feed.py --port 8771 --scenario normal
```

Dans un deuxième terminal, utiliser le kit plan installé. La substitution suivante sert uniquement à relier la porte fictive A03 du simulateur à notre exemple de plan.

```bash
cd /opt/nouria/current
TEST=$(mktemp -d)
sed 's/C12/A03/g;s/"flights": false/"flights": true/g;s/exemple-fictif-01/recette-flux-02/g' \
  deploy/site-exemple.json > "$TEST/flux.json"
export NOURIA_MODE=integration NOURIA_SITE_FILE="$TEST/flux.json" NOURIA_KIOSK_ID=B01
export NOURIA_LLM_SELECTOR=0 RIHLA_LLM_CALLS_PER_MIN=0
export RIHLA_FIDS_URL=http://127.0.0.1:8771/departures
.venv/bin/python -B -m services.integration --probe
.venv/bin/python -B -m services.integration --port 8770
```

Dans un troisième terminal, contrôler la source et la présence de RX101.

```bash
cd /opt/nouria/current
.venv/bin/python -B deploy/verifier.py plan --revision recette-flux-02 --source fids
curl -fsS http://127.0.0.1:8770/v2/departures
```

Arrêter le simulateur avec Ctrl+C. Attendre six secondes pour dépasser le cache de succès puis vérifier les trois réponses.

```bash
curl -isS http://127.0.0.1:8770/ready
curl -fsS http://127.0.0.1:8770/v2/departures
curl -fsS -H 'Content-Type: application/json' -H 'X-Nouria: 1' \
  -d '{"service":"poi.help","revision":"recette-flux-02","kiosk":"B01","lang":"fr","step_free":true}' \
  http://127.0.0.1:8770/v2/guidance
```

Attendre HTTP 503 avec `source=unavailable`, aucun départ, puis `decision=guide` pour l’aide. Relancer la source, attendre au moins trois secondes après erreur, réessayer la sonde et exiger un instantané frais. Refaire avec `--scenario stale`, `--scenario cancelled` et `--scenario gate --after 45`. Vérifier la disparition du trajet périmé au prochain contrôle du navigateur. Les caches et le réseau interdisent de promettre une mise à jour instantanée.

## 3. Sélecteur de texte facultatif

Partir du [modèle hybride](../../deploy/hybride.env.example). Définir `NOURIA_LLM_SELECTOR=1`, `RIHLA_LLM_URL` (adresse HTTPS complète compatible Chat Completions ou Responses), `RIHLA_LLM_MODEL`, `RIHLA_LLM_CALLS_PER_MIN` et, si nécessaire, `RIHLA_LLM_TOKEN`. L’exemple limite les appels à quatre par minute. Fixer aussi un plafond chez le fournisseur. Ce compteur local ne plafonne pas la facture.

Seules six intentions de courtoisie en français sont admissibles. Le modèle reçoit le sujet, deux formulations prédéfinies, la langue et un historique vide. Sa réponse choisit une variante. Après 650 ms d’attente ou en cas de résultat invalide, conserver la formulation locale. Ne pas utiliser ce modèle pour déterminer une porte, une urgence ou un trajet.

Après validation de la configuration et redémarrage contrôlé, lancer `deploy/verifier.py plan --selector ready` avec le Python du lot. Ajouter `--source fids` si activé et `--revision` pour le fichier choisi. `selector_config=ready` atteste seulement que la configuration est reconnue. Faire un essai synthétique « Qui êtes-vous ? » et contrôler le compteur du fournisseur. « J’ai perdu mon enfant » et « Où est la pharmacie ? » doivent rester locales. Simuler un rejet 401, un délai et un quota épuisé. Retirer le sélecteur en cas de dérive, renouveler le secret et refaire les essais.

## 4. Cas distinct du dialogue temps réel

[Render privé](../hebergement-render.md) est le chemin déjà intégré pour GPT Live. Il faut un vrai service privé compatible, `RIHLA_RENDER_PRIVATE=1`, l’authentification, `OPENAI_API_KEY` côté serveur et `RIHLA_REALTIME=1`. La session négocie le SDP via `/v2/realtime`, puis le navigateur échange l’audio avec OpenAI. Valider chaque langue, le consentement, le quota, les restrictions réseau WebRTC et le repli clavier. Un modèle visible dans le diagnostic ne garantit aucune transcription. `RIHLA_REALTIME=0` seul peut laisser le dialogue texte distant actif. Pour isoler le poste, retirer les clés et montages de secrets, couper le budget et filtrer aussi le navigateur.

**Évolution à développer pour une installation hybride vocale sur site** · intégrer le moteur du plan à la borne multimédia, dissocier l’authentification du domaine Render, faire autoriser la signalisation et le trajet audio par le site, limiter les sessions par poste, imposer l’arrêt immédiat du micro en mode signes, puis qualifier l’absence de transfert non autorisé. Conserver la décision finale dans le moteur du site. Ne jamais simuler un domaine Render pour contourner les contrôles.
