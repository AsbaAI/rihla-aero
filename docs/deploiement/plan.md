# Intégrer un plan de site

[Parcours de livraison](README.md) · [Gabarit JSON complet](../../deploy/site-exemple.json) · [Documentation du kit figé](https://github.com/AsbaAI/rihla-aero/blob/8b8183faa8fe2aeb1c458a156c63a7222bdf2ddc/docs/integration.md)

Le kit de préproduction est **tactile**. Il permet de modifier le graphe sans recompiler l’interface et de tester les départs. Il ne contient ni le micro, ni la caméra, ni la lecture du billet, ni la reprise interbornes du multimédia. Les données de l’exemple décrivent un site fictif XXX. Le mode `integration` conserve `simulation=true` et `production_ready=false`.

## Construire le kit

Depuis le [bloc 1 de l’installation](sur-site.md) avec `PROFIL=plan`, sur la machine de construction. Le dépôt doit pouvoir lire la branche préproduction. Garder les deux arbres Git séparés. Le paquet produit et les dépendances sont spécifiques à ce logiciel.

```bash
test "$PROFIL" = plan
PIN=8b8183faa8fe2aeb1c458a156c63a7222bdf2ddc
git cat-file -e "$PIN^{commit}" 2>/dev/null || git fetch origin feat/nouria-preproduction
BUILD=$(mktemp -d)
git worktree add --detach "$BUILD/src" "$PIN"
test "$(git -C "$BUILD/src" rev-parse HEAD)" = "$PIN"
python3.12 -m venv "$BUILD/venv"
(
  cd "$BUILD/src"
  "$BUILD/venv/bin/python" -m pip install -r requirements-integration.txt
  "$BUILD/venv/bin/python" -B tools/package_integration.py
  unzip -q dist/NOURIA-integration.zip -d "$LOT/app"
)
printf '%s\n' "$PIN" > "$LOT/app/revision-kit"
cp "$LOT/app/deploy/site-exemple.json" "$LOT/app/site.json"
printf '%s\n' '-r requirements-integration.txt' > "$LOT/app/installation.txt"
```

Pour une autre implantation de recette, remplacer uniquement `$LOT/app/site.json` par le fichier approuvé et reporter le même code de borne dans `plan.env` lors de l’installation. Ne jamais déposer les plans sensibles dans le dépôt. Après construction, conserver le SHA du kit et celui des gabarits dans le [procès-verbal](modeles/livraison.md).

## Relever la géométrie

1. Repérer l’emplacement exact de la borne, orientée comme l’usager face à l’écran. Relever le nord du plan et le premier changement de direction en sortant de l’emplacement.
2. Marcher chaque tronçon autorisé dans les deux sens, à plusieurs heures, avec l’exploitant et un référent accessibilité. Relever la durée, les obstacles, les restrictions de zone et les repères visibles. Utiliser le [registre des liaisons](modeles/liaisons.csv).
3. Décomposer tout coude en nœuds orthogonaux. Deux chemins qui se coupent sans jonction n’ont aucun nœud commun. Exclure les correspondances entre étages et les zones à accès conditionnel tant que le moteur ne les gère pas.
4. Reporter les libellés validés dans les cinq langues. Relire le sens des indications en arabe et en darija sur l’écran physique. Créer une révision unique à chaque changement, fermeture comprise.
5. Contrôler chaque origine et refaire les essais sans escalier. Si le point d’aide devient inaccessible, suspendre la borne concernée.

| Champ | Exigence du kit |
|---|---|
| Fichier | Chemin absolu, JSON UTF-8 ≤ 1 Mio, `version` égale à la chaîne `"1"`, aucun champ libre |
| Site | `airport` sur trois majuscules, fuseau IANA, `revision` de 1 à 48 caractères alphanumériques ASCII ou `._-` |
| Postes | De 1 à 64. Identifiant sur 2 à 12 caractères, initiale A à Z, puis majuscules ou chiffres. `origin` de type `node.*`, `facing` parmi `north east south west` |
| Points | De 2 à 512. Coordonnées entières uniques 0–100, x vers l’est, y vers le sud. Libellés `fr en es ar ma` de 1 à 64 caractères |
| Identifiants | `node.` et 1 à 30 minuscules, chiffres ou traits de soulignement. `gate.` et 1 à 8 majuscules ou chiffres. Services admis `poi.help`, `poi.wc`, `poi.pharmacy`, `poi.prayer`, `poi.cafe`, `poi.train` |
| Liaisons | De 1 à 2 048. `origin` → `destination` unique, horizontale ou verticale, durée entière de 1 à 60 min, booléens `open` et `step_free`. Ajouter explicitement le sens retour quand il est autorisé |
| Départs | `flights=false` exclut les variables FIDS. Avec `true`, chaque poste doit atteindre au moins une porte. `reserve_min` de 0 à 120. Toujours garantir une route sans escalier vers `poi.help` |

## Valider avant l’emballage

Exemple hors ligne avec les départs désactivés. Le kit refuse les variables de démo Web et le mélange de profils. Ouvrir un terminal propre pour ce travail.

```bash
(
  cd "$LOT/app"
  export NOURIA_MODE=integration NOURIA_SITE_FILE="$PWD/site.json"
  export NOURIA_KIOSK_ID=B01 NOURIA_LLM_SELECTOR=0 RIHLA_LLM_CALLS_PER_MIN=0
  "$BUILD/venv/bin/python" -B -m services.integration --check
  "$BUILD/venv/bin/python" -B -m services.integration --probe
)
```

Attendre `configuration=ok` puis `ready=true` et `source=disabled`. Reprendre [l’étape 2 de l’installation](sur-site.md#2-préparer-les-dépendances-hors-ligne). Pour un flux externe, suivre le [guide hybride](hybride.md).

## Tester le poste installé

```bash
curl -fsS http://127.0.0.1:8770/v2/status
curl -fsS -H 'X-Nouria: 1' -H 'Content-Type: application/json' \
  -d '{"kiosk":"B01","lang":"fr","revision":"exemple-fictif-01","step_free":true,"service":"poi.pharmacy"}' \
  http://127.0.0.1:8770/v2/guidance
```

Le corps JSON est limité à 2 048 octets. Indiquer une seule entrée parmi `service`, `text` (180 caractères maximum) et `flight_id`. Dans l’exemple, la pharmacie depuis B01 demande 5 minutes sans escalier contre 3 minutes en trajet standard. Vérifier `decision=guide`, `route.target`, `route.minutes` et les instructions de chaque étape. À B02, vérifier le demi-tour vers l’aide. Une révision obsolète doit renvoyer `reload`. En cas de `no_path` ou `unavailable`, orienter vers un agent. `staff` avec `delivered=false` n’appelle personne.
