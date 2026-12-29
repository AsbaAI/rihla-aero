# Architecture et circulation des données

[Choisir un profil](README.md) · [Installation](sur-site.md) · [Dépendances hybrides](hybride.md)

## Où placer les composants

![Le navigateur admis par le frontal HTTPS atteint un seul processus local, soit le multimédia et ses modèles, soit le kit plan et son graphe. Seul le kit peut interroger les départs.](schemas/site.svg)

[Source du schéma sur site](schemas/site.dot). Les branches A et B sont exclusives. Les flèches en pointillé indiquent des échanges facultatifs. Déployer un hôte dédié par borne de recette et figer son identifiant. Le navigateur peut être installé sur cet hôte. Sur un réseau, le navigateur ne doit atteindre que le frontal. Le serveur repose sur la sécurité du poste et l’isolation de la boucle locale.

| Frontière | Autoriser | Contrôler et bloquer |
|---|---|---|
| Poste → frontal | HTTPS 443, certificat client individuel, nom DNS interne exact | Refus sans certificat ou avec autre nom. Aucun accès public ni HTTP clair |
| Frontal → processus | TCP local 8765 **ou** 8770 avec `Host: 127.0.0.1` | Une seule cible. Aucun port applicatif sur une adresse réseau. Interdire tout compte local non approuvé |
| Hôte → infrastructure | DNS et heure du site, services de validation des certificats selon politique | Aucune sortie Internet en mode isolé. Dépôts et téléchargements limités à la préparation des lots |
| Kit plan → systèmes externes | HTTPS 443 vers destinations nominatives approuvées, lecture des départs et éventuellement sélection de formule | Séparer les jetons, bloquer les redirections et sorties libres, limiter par pare-feu. [Qualification hybride](hybride.md) |
| Exploitation → hôte | Réseau de gestion distinct, comptes nominatifs via bastion | Ni console de laboratoire ni accès administratif depuis le VLAN des visiteurs |

### Ce qui fait autorité

- **Multimédia** · [initialisation](../../services/main.py), [profil web](../../services/web_demo.py), [API](../../services/terminal/api.py) et [jeu de données](../../fixtures/aero-demo-v1.json). Les origines B01, B02 et B03 désignent respectivement `node.b01`, `node.checkin` et `node.hallB`. Le serveur exige un jeu simulé. `passenger` agit sur l’écran, la restriction d’accès provient du profil web et du frontal.
- **Plan** · [service dédié](https://github.com/AsbaAI/rihla-aero/blob/8b8183faa8fe2aeb1c458a156c63a7222bdf2ddc/services/integration.py) et [validateur de graphe](https://github.com/AsbaAI/rihla-aero/blob/8b8183faa8fe2aeb1c458a156c63a7222bdf2ddc/services/terminal/site.py). L’origine dépend du fichier validé. Deux identifiants B01 dans deux profils ne garantissent pas la même position physique.
- **Console** · le [laboratoire](../exploitation.md) administre ses propres réglages. Le [centre de contrôle](../../control-center/README.md) est une simulation indépendante. Pour gérer plusieurs machines, prévoir l’inventaire, la distribution et la supervision via les outils de l’exploitant.

## Où passent la voix et l’image

![L’utilisateur choisit les signes sans micro ou la voix. La voix utilise Whisper sur le serveur de site. Le chemin facultatif de Render privé envoie le micro directement à OpenAI.](schemas/voix.svg)

[Source du schéma vocal](schemas/voix.dot). Les pointillés dorés concernent uniquement l’autre configuration, Render privé. Le SDP est la description technique de la connexion WebRTC. Aucun chemin direct du kit plan vers la voix n’existe.

| Utilisation | Contenu et destination | Vérification |
|---|---|---|
| Signes | Modèles dans le navigateur, micro coupé, commande reconnue vers le parcours | Tester MoSL, LSF et ASL sur les commandes prises en charge. Ce vocabulaire limité ne permet pas une traduction libre. Prévoir un clavier et un relais humain |
| Présence et scan multimédia | Images JPEG vers le serveur du profil. `/v2/vision/frame` jusqu’à 512 Kio, `/v2/vision/proximity` jusqu’à 128 Kio | Masquer les tiers dans le champ, utiliser uniquement les billets fictifs, vérifier l’arrêt des pistes. Pas de preuve d’identité, d’âge ni de handicap |
| Transcription locale | Filtrage audio du navigateur, puis `/v2/transcribe` en PCM signé 16 bits mono 16 kHz, 9 600 à 320 000 octets | Tester silence, bruit et refus d’autorisation. Qualifier les voix et la reconnaissance du système d’exploitation, qui peuvent utiliser Internet indépendamment du serveur |
| GPT Live | Via Render privé, `/v2/realtime` traite l’offre SDP. Le navigateur transmet le son directement à OpenAI par WebRTC | Les images ne passent pas par cet échange audio. Vérifier séparément les flux image vers le serveur Render, les transcriptions et tout dialogue distant |

## État et durée de vie

**Borne multimédia** · un seul processus, au plus 32 sessions en mémoire par borne (96 sur les trois bornes), expiration côté serveur après 120 s d’inactivité. Un redémarrage invalide la session. Une requête de test peut réchauffer le moteur vocal et modifier les compteurs. Ne pas répartir les requêtes d’une session entre plusieurs réplicas.

**Reprise interbornes** · exclue des deux gabarits sur site. L’[essai de reprise](../pilote.md) demande un serveur partagé en laboratoire ou un profil privé compatible. Le stockage SQLite facultatif `NOURIA_HANDOFF_DB` exige une clé stable distincte `NOURIA_HANDOFF_KEY` d’au moins 32 octets. Chemin privé absolu, fichier 0600, support chiffré. Le code est protégé par empreinte, les préférences du trajet restent lisibles dans la base. Ne jamais restaurer des autorisations expirées ou révoquées. Distinguer le code de reprise de la fiche de trajet pour téléphone. Un lien de trajet activé par `NOURIA_ROUTE_HOST` est sensible et temporaire. Ne jamais le journaliser.

**Kit plan** · fichier de site en lecture seule et cache des départs en mémoire. Aucun serveur SQL externe à provisionner pour les deux installations décrites. Recalculer le trajet après changement de révision.

## Mettre à jour les dessins

Les sources Graphviz sont dans [schemas](schemas/). Depuis la racine du dépôt avec Graphviz installé, régénérer les quatre SVG puis vérifier les libellés, les pointillés et les flèches sur fond clair et sombre.

```bash
set -eo pipefail
for f in docs/deploiement/schemas/*.dot; do
  dot -Tsvg "$f" | sed 's/[[:blank:]]*$//' > "${f%.dot}.svg"
done
git diff --stat -- docs/deploiement/schemas
```
