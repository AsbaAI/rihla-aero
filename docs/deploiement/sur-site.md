# Installer sur site avec ou sans accès Internet

[Profils](README.md) · [Flux réseau](architecture.md) · [Repli](exploitation.md)

Exemple de référence pour une VM Linux dédiée par poste, Python 3.12 avec `venv`, Bash, systemd, NGINX avec TLS, `curl`, certificats internes et `tzdata` à jour. La machine de préparation doit avoir le même système, la même architecture et la même version Python que la cible. Prévoir Git, Graphviz si les schémas changent et `unzip`. Dimensionner le CPU, la mémoire et le matériel audio sur la [recette terrain](qualification.md).

Les blocs de préparation s’exécutent sous un compte de construction, ceux d’installation sous l’administrateur du serveur de recette. Ne pas utiliser un compte de service pour modifier sa propre version. Utiliser un terminal Bash propre sans jetons ni `PYTHONPATH` hérité. Exécuter les blocs d’une même machine dans le même terminal.

## 1. Construire un lot propre

Depuis la racine du dépôt avec les gabarits publiés, choisir **borne** ou **plan**. Bloquer en cas de fichiers modifiés et relever la révision complète.

```bash
set -euo pipefail
test -z "$(git status --porcelain)"
PROFIL=borne
SHA=$(git rev-parse HEAD)
LOT=$(mktemp -d)
mkdir -p "$LOT/app" "$LOT/wheels"
printf '%s\n' "$SHA" > "$LOT/revision"
printf '%s\n' "$PROFIL" > "$LOT/profil"
git archive "$SHA" deploy | tar -x -C "$LOT/app"
echo "$LOT"
```

### A. Borne multimédia

Exécuter uniquement avec `PROFIL=borne`. L’export exclut les secrets, les journaux et la configuration locale du développeur. La préparation des poids demande un accès aux sources listées dans [preparer_render.py](../../preparer_render.py), [preparer_yolo.py](../../preparer_yolo.py) et [preparer_visage.py](../../preparer_visage.py). Les trois empreintes sont vérifiées. Faire valider les droits d’usage et de redistribution, en particulier YOLO11n sous AGPL-3.0 et les médias.

```bash
test "$PROFIL" = borne
git archive "$SHA" apps services packages fixtures contracts docs/references-3d \
  preparer_visage.py preparer_yolo.py preparer_render.py essai_age.py \
  requirements.txt requirements-voice.txt | tar -x -C "$LOT/app"
(cd "$LOT/app" && python3.12 -B preparer_render.py)
printf '%s\n' '-r requirements.txt' '-r requirements-voice.txt' > "$LOT/app/installation.txt"
```

### B. Kit plan

Avec `PROFIL=plan`, exécuter [la construction du kit](plan.md#construire-le-kit) à la place du bloc A. Revenir ici **avant** de constituer les empreintes.

## 2. Préparer les dépendances hors ligne

Sur la machine de préparation connectée au dépôt de paquets validé, construire le lot une seule fois. La liste des dépendances directes ne verrouille pas forcément toutes les versions transitives. L’ensemble des fichiers `wheels` et le manifeste signé identifient le lot réellement qualifié.

```bash
python3.12 -m pip download --only-binary=:all: -d "$LOT/wheels" -r "$LOT/app/installation.txt"
(
  cd "$LOT"
  find app wheels revision profil -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
  sha256sum -c --quiet SHA256SUMS
)
tar -C "$LOT" -czf "$LOT.tar.gz" app wheels revision profil SHA256SUMS
sha256sum "$LOT.tar.gz"
```

Si une roue manque, la produire sur une machine de construction approuvée puis refaire le lot. Ne pas ouvrir Internet sur la borne. Archiver le manifeste logiciel, l’analyse des vulnérabilités et les licences. Faire signer l’archive par la chaîne de livraison interne. Vérifier la signature et l’empreinte par un canal indépendant **avant** extraction. Les contrôles SHA seuls ne prouvent pas la provenance. Utiliser ce même lot en réseau connecté.

## 3. Installer dans un nouveau répertoire

Sur le serveur, avec l’archive approuvée déposée à `/var/tmp/nouria-lot.tar.gz`. Le compte système est dédié. Les chemins de version sont immuables, y compris pour un changement de plan. Ne jamais copier un environnement virtuel construit sur une autre machine.

```bash
set -euo pipefail
umask 027
LOT=$(mktemp -d)
tar --no-same-owner -xzf /var/tmp/nouria-lot.tar.gz -C "$LOT"
(cd "$LOT" && sha256sum -c --quiet SHA256SUMS)
PROFIL=$(cat "$LOT/profil")
[[ "$PROFIL" = borne || "$PROFIL" = plan ]]
ID="$PROFIL-$(date -u +%Y%m%dT%H%M%SZ)-$(cut -c1-12 "$LOT/revision")"
R="/opt/nouria/releases/$ID"
getent passwd nouria >/dev/null || useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin nouria
install -d -m 0755 /opt/nouria /opt/nouria/releases
install -d -m 0750 -o root -g nouria /etc/nouria
mkdir "$R"
cp -R "$LOT/app/." "$R/"
cp "$LOT"/{SHA256SUMS,revision,profil} "$R/"
python3.12 -m venv "$R/.venv"
"$R/.venv/bin/python" -m pip install --no-index --find-links="$LOT/wheels" -r "$R/installation.txt"
"$R/.venv/bin/python" -m pip check
chown -R root:nouria "$R"
chmod -R u=rwX,g=rX,o= "$R"
```

## 4. Fixer la borne et activer le service

Les commandes suivantes couvrent la **première installation**. Pour une mise à jour, sauvegarder d’abord la configuration et suivre la [bascule contrôlée](exploitation.md#changer-de-version). Le modèle B01 convient aux données fictives. Pour chaque autre poste, changer `NOURIA_KIOSK_ID` et vérifier physiquement l’orientation du premier virage. Laisser `/etc/nouria/hybride.env` absent en mode isolé.

```bash
test ! -e /opt/nouria/current
test ! -L /opt/nouria/current
test ! -e /etc/nouria/hybride.env
test ! -e "/etc/nouria/$PROFIL.env"
install -o root -g root -m 0600 "$R/deploy/$PROFIL.env.example" "/etc/nouria/$PROFIL.env"
ln -s "$R" /opt/nouria/current
install -m 0644 "$R/deploy/nouria-$PROFIL.service" /etc/systemd/system/
systemd-analyze verify "/etc/systemd/system/nouria-$PROFIL.service"
systemctl daemon-reload
systemctl enable --now "nouria-$PROFIL.service"
systemctl is-active "nouria-$PROFIL.service"
runuser -u nouria -- "$R/.venv/bin/python" -B "$R/deploy/verifier.py" "$PROFIL" --kiosk B01
```

Avec un plan personnalisé, ajouter `--revision NOM_DE_REVISION` à la dernière commande. Pour le profil hybride, voir les [options de sonde](hybride.md). L’unité [borne](../../deploy/nouria-borne.service) vérifie les poids, les options et les fichiers avant le démarrage. L’unité [plan](../../deploy/nouria-plan.service) valide le graphe. Le gestionnaire systemd lit les fichiers de configuration sous `/etc/nouria`. Les processus applicatifs s’exécutent sous `nouria`, en lecture seule, sans accès direct aux périphériques. La caméra et le micro sont ceux du navigateur. Sur la borne interactive locale, leur activation est manuelle.

## 5. Sécuriser la liaison au navigateur

Utiliser un frontal dédié sans autre serveur par défaut sur 443. Affecter un nom DNS interne, un certificat serveur avec ce nom en SAN, sa chaîne intermédiaire, une clé privée lisible uniquement par le maître NGINX et une autorité dédiée aux certificats des postes. Les déposer selon [nginx-borne.conf](../../deploy/nginx-borne.conf) dans `/etc/nouria/tls`. Distribuer un certificat client individuel et la confiance du serveur sur le poste via l’administration des terminaux. Configurer révocation et rotation avec la PKI du site. Le modèle seul ne révoque pas les certificats.

```bash
DNS=borne-recette.example.org
PORT=8765
if [ "$PROFIL" = plan ]; then PORT=8770; fi
sed -e "s/borne-recette.example.org/$DNS/g" -e "s/127.0.0.1:8765/127.0.0.1:$PORT/g" \
  "$R/deploy/nginx-borne.conf" > /etc/nginx/conf.d/nouria.conf
nginx -t
systemctl reload-or-restart nginx
ss -lnt | grep -E ':(443|8765|8770) '
```

Remplacer le nom d’exemple avant exécution. Le répertoire `conf.d` doit être inclus dans `http`. Conserver les vérifications de nom, le passage du Host local et le contrôle de certificat. Restreindre 443 au réseau des postes. Aucun accès réseau à 8765 ou 8770. Tester depuis un poste autorisé en utilisant les chemins sécurisés de ses certificats.

```bash
URL=https://borne-recette.example.org
curl --cacert ca-serveur.crt -sS -o /dev/null -w '%{http_code}\n' "$URL/health"
curl --cacert ca-serveur.crt --cert poste.crt --key poste.key -fsS "$URL/health"
curl --cacert ca-serveur.crt --cert poste.crt --key poste.key -sS -o /dev/null -w '%{http_code}\n' "$URL/admin/"
```

Attendre un refus, puis HTTP 200 et enfin HTTP 404. Tester aussi un mauvais certificat, un nom inconnu et le blocage depuis un autre VLAN. Ne jamais désactiver la validation TLS. Si le navigateur est installé sur la VM, verrouiller l’OS en mode kiosque, filtrer les sorties et interdire l’ouverture d’un autre site ou d’un terminal. Ne pas exposer `start.py` avec ce frontal.

## 6. Accepter ou bloquer

Ouvrir la racine HTTPS. Vérifier l’identifiant, les langues, le plan, la fin de session et le clavier de secours. Débrancher Internet en conservant le réseau local de recette. Vérifier que les parcours locaux fonctionnent et relever les éventuelles requêtes sortantes du navigateur. Appliquer la [matrice de qualification](qualification.md) avant tout pilote supervisé.
