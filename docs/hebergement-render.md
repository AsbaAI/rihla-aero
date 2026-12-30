# Héberger la démonstration NourIA sur Render

> Render héberge la démonstration. Pour garder le calcul sur site et autoriser uniquement certaines dépendances distantes, consulter le [guide hybride](deploiement/hybride.md).

Le dépôt GitHub peut rester privé. **Pour un essai personnel avec micro et caméra, sélectionner explicitement `render-private.yaml`.** Le fichier par défaut `render.yaml` correspond à une autre démonstration, publique et sans capteurs. Un seul service suffit.

## Démo personnelle sur téléphone et ordinateur

1. Dans [Render](https://dashboard.render.com/), choisir un espace Hobby et autoriser la lecture du seul dépôt GitHub `AsbaAI/rihla-aero`.
2. Dans **New → Blueprint**, sélectionner le dépôt et la branche `feat/rihla-v2`. Dans **Blueprint Path**, saisir [`render-private.yaml`](../render-private.yaml) à la racine. Si le service existe déjà, ouvrir son Blueprint et synchroniser la dernière révision au lieu de le recréer.
3. Vérifier le récapitulatif. Il doit indiquer **rihla-prive**, une seule instance Web **Free** à Francfort, sans base, disque ou groupe de variables partagé. Si le prix est nul, choisir **Deploy Blueprint**. Render télécharge les modèles pendant la compilation et vérifie leurs empreintes.
4. Quand le statut est **Live**, ouvrir **rihla-prive → Environment**. Copier le mot de passe généré dans `RIHLA_ACCESS_PASSWORD`. Ne le placer ni dans un lien ni dans Git. Toute personne disposant du mot de passe peut utiliser la borne. Pour révoquer les accès, remplacer la valeur par une nouvelle chaîne aléatoire de 32 caractères ou plus et redéployer.
5. Dans Safari ou Chrome, ouvrir l’adresse HTTPS affichée par Render. Sur la page **NourIA · Accès privé**, conserver l’identifiant **rihla**, saisir le mot de passe de l’étape 4 et toucher **Se connecter**. À l’ouverture, autoriser le micro et la caméra. Si nécessaire, toucher **Touchez pour démarrer la voix**. Pour tester le déclenchement par distance, choisir **Autres options → Mains libres** et suivre les indications. Pour la voix seule, choisir **Parler à NourIA**. Demander « Où est le café ? ». Ouvrir **Autres options → Caméra → Flux → Accepter et activer**, vérifier le compteur puis couper la caméra. Pour le scanner, afficher le QR fictif RX102 sur le deuxième appareil. [Parcours détaillé](demo-interactive.md).

### Si l’application ne s’ouvre pas

- Après une période de veille, Render peut afficher son propre écran de démarrage avant que le serveur reçoive la première requête. Sa sonde `HEAD /` doit obtenir HTTP 200 sans demande d’identifiants, sans cookie et sans contenu privé. En cas de page blanche dans un navigateur intégré, ouvrir directement l’adresse dans Safari ou Chrome.
- Le formulaire HTML privé fonctionne sans JavaScript et ne lance aucun capteur. Après connexion, un cookie de session signé, limité à cet hôte, sécurisé et inaccessible au JavaScript, est accepté pendant huit heures au maximum. La rotation du mot de passe invalide les sessions. Utiliser une fenêtre privée sur un appareil partagé et la fermer à la fin.
- Si le chargement d’un module échoue, toucher **Réessayer**. Une interruption temporaire de la première lecture du statut déclenche une nouvelle tentative automatique. En cas d’expiration, toucher **Se reconnecter**. Le lien de la borne ou du QR est conservé, sous réserve de la durée de validité de l’itinéraire.
- La vérification `python -B tests/browser_render_private.py` utilise un serveur HTTPS local et un secret temporaire. Elle teste le formulaire, la reprise après erreur et l’expiration. Utiliser `webkit` en argument pour le second moteur mobile.

### Vérification et confidentialité

- Sans identifiants, une navigation HTML vers la racine affiche uniquement le formulaire. Les API, les scripts et les autres ressources privées renvoient HTTP 401. Les clients HTTP existants peuvent toujours utiliser Basic sur HTTPS. Seul `/health` expose un état anonyme avec `status = ok` et `mode = simulation`. Quand Render fournit la révision Git, l’en-tête `X-Rihla-Release` de cette réponse donne les douze premiers caractères du commit en service. Après connexion, `/v2/status` indique `interactive`, `transcription`, `vision`, `proximity` et `scan` à `true` si les modèles locaux sont installés. La console et les connecteurs métier restent bloqués.
- Render termine la connexion HTTPS. Le serveur reçoit les extraits audio et les images uniquement après activation. L’application les traite en mémoire sans les enregistrer. Utiliser des billets fictifs et cadrer uniquement des volontaires. **Terminer** coupe les capteurs et efface la session applicative. Fermer toutes les fenêtres privées pour supprimer les identifiants mémorisés par le navigateur.
- Whisper Tiny multilingue, YOLO11n, YuNet et SFace ([reconnaissance volontaire](reconnaissance.md)) s’exécutent sur l’instance gratuite. La [veille de proximité](proximite.md) utilise la caméra au premier plan et génère des requêtes régulières même sans visiteur. Les temps de réponse dépendent de sa charge. En cas de lenteur, arrêter la caméra avant de parler ou utiliser la saisie texte. Les services et les trajets reposent sur les règles de la simulation. Aucun vol réel ni appel de secours. Vérifier les licences des modèles avant tout usage commercial.
- Garder `RIHLA_RENDER_PRIVATE=1` et `RIHLA_INTERACTIVE=1` ensemble. Si un modèle manque, relancer la compilation et consulter les journaux. En cas de configuration incomplète, corriger les variables du service privé. Ne jamais transférer de secrets vers le service public.

### Dialogue encadré sur la démo personnelle

Dans **rihla-prive → Environment**, enregistrer une clé de projet OpenAI en tant que secret `OPENAI_API_KEY`, puis redéployer. Utiliser une clé réservée à cet essai et surveiller sa consommation. Les requêtes peuvent être facturées. Ne jamais intégrer la clé à Git, à l’application cliente ni à une capture. La retirer ou définir `RIHLA_LLM_CALLS_PER_MIN=0` pour couper les appels. Le plafond par défaut de huit tentatives par minute est partagé avec le classifieur.

Sur le service privé (`RIHLA_RENDER_PRIVATE=1`), la variable d’environnement est prioritaire. Si elle est vide ou absente, NourIA peut lire un **Secret File** nommé exactement `OPENAI_API_KEY`, monté sous `/etc/secrets/OPENAI_API_KEY`. Le fichier doit contenir la clé seule, sans guillemets ni préfixe `OPENAI_API_KEY=`. Utiliser une seule source et redémarrer le service après rotation. La comparaison des couleurs et la proximité utilisent OpenCV sur le serveur et ne nécessitent aucune clé.

Pour les tests iPhone, garder le profil audio par défaut `near_field`. N’essayer `RIHLA_MIC_PROFILE=far_field` que pour un microphone éloigné sur une borne dédiée. Le réglage vaut pour toutes les nouvelles sessions Realtime du service. Comparer les deux profils sur place selon la [recette voix](recette-voix.md).

Par défaut, cette clé active aussi [le micro Realtime](agents.md#conversation-audio-sur-la-démo-privée) en mode personnel continu. Le plafond limite les ouvertures de sessions, sans limiter les minutes ni les tours audio facturables. `RIHLA_REALTIME_DAILY` fixe en plus un nombre maximal de sessions vocales par jour et par processus, 400 par défaut. Au-delà, la borne repasse sur la transcription locale jusqu’au lendemain. Définir `RIHLA_REALTIME=0` pour garder le sélecteur de formulations et la transcription classique. « Realtime ✓ » indique une session ouverte. « Whisper » signale le repli sur la transcription classique. Après une coupure en mode personnel, **Réessayer Realtime** utilise la même piste audio. En cas de limite temporaire, attendre avant de réessayer. Pour une erreur de quota, vérifier la [facturation de l’organisation API](https://platform.openai.com/settings/organization/billing/overview) et les [limites du projet](https://platform.openai.com/settings/organization/limits). L’abonnement ChatGPT ne finance pas l’API.

Le diagnostic privé `/v2/status` expose `voice_check`. La valeur `model_visible` confirme l’accès au descriptif du modèle, sans audio ni génération. Une clé limitée peut échouer à cette lecture tout en autorisant la voix. Le journal de démarrage indique le résultat synthétique et le relais signale séparément si OpenAI accepte l’ouverture de session. Vérifier ensuite la mention **Realtime ✓** et faire un essai parlé. Le [guide de vérification](recette-voix.md) détaille les erreurs et la procédure sur iPhone.

Le statut authentifié `cloud_chat=true` indique que le sélecteur est configuré. Il fonctionne sur certaines formules de courtoisie en français. Vérifier une inférence réelle avec « On peut discuter un moment ? » puis contrôler le champ `model` de la réponse à `/v2/ask`. Le succès affiche `gpt-6-luna`. Les valeurs `rules` et `fallback` indiquent une réponse locale. Voir [les données transmises](agents.md#dialogue-interactif). La configuration ci-dessous du classifieur est indépendante de cette clé.

### Modèle facultatif

Le déploiement personnel fonctionne sans compte IA externe. Par défaut, il utilise les règles locales et, si disponible, le modèle déjà installé dans le navigateur. Voir [les limites du dialogue interactif](agents.md#dialogue-interactif).

Pour le profil privé authentifié uniquement, ajouter ensemble dans Render **Environment** les variables `RIHLA_LLM_LIVE=1`, `RIHLA_LLM_URL` (URL HTTPS complète de Responses ou Chat Completions), `RIHLA_LLM_MODEL` et, si requis par le fournisseur, le secret `RIHLA_LLM_TOKEN`. Définir `RIHLA_LLM_CALLS_PER_MIN` entre 1 et 60, par défaut 8. Les appels au fournisseur peuvent être payants. Aucun secret dans Git ou dans le navigateur. Vérifier le champ `live_llm` sur `/v2/status` après authentification. Il indique une configuration active. Pour contrôler l’inférence, vérifier le champ `model` de la réponse à « Comment allez-vous ? » dans `/v2/ask`. Les valeurs `rules` et `fallback` indiquent un traitement local. Retirer ensemble les variables du fournisseur pour revenir aux réglages initiaux.

## Alternative publique sans capteurs

Le [Blueprint public](../render.yaml) relie la même branche GitHub à un service Python gratuit. Toute personne qui ouvre son adresse HTTPS peut utiliser les parcours fictifs.

1. Se connecter à [Render](https://dashboard.render.com/) et choisir un espace **Hobby**. Autoriser [Render sur GitHub](https://github.com/apps/render/installations/new) à lire le dépôt `AsbaAI/rihla-aero` uniquement.
2. Dans **New → Blueprint**, sélectionner le dépôt, la branche `feat/rihla-v2` et le fichier `render.yaml` à la racine. Créer un service neuf sans groupe de variables partagé.
3. Vérifier que le récapitulatif indique un seul service **Web Service · Free** à Francfort, sans disque ni base payante. Valider avec **Deploy Blueprint** si le tarif affiché est nul.
4. Une fois le statut **Live** obtenu, consulter `/health` sous l’adresse fournie en `.onrender.com`. Vérifier `status = ok`, `mode = simulation`, puis `web_demo = true` sur `/v2/status`.
5. À la racine, choisir **Démarrer la démo**. Pour un essai manuel, quitter la démo et ouvrir **Autres options → Départs**. Essayer **RX102 · Paris** pour le risque de retard. Terminer puis choisir **RX101 · Séoul** pour la pause et le QR fictif. Demander ensuite « Où est la salle de prière ? » pour contrôler le guidage.

Les prochains envois sur cette branche déclenchent le déploiement après la réussite des contrôles GitHub. Vérifier l’onglet **Events**. Si le dépôt ou la branche change, adapter également le champ `branch` dans le Blueprint.

Les deux fichiers Render utilisent le [mode présentation](pilote.md). Seul le service privé authentifié permet de tester le transfert avec un vrai QR de reprise.

### Ce que le profil public expose

L’avatar, le son, les cinq langues, la saisie de questions, les services, les itinéraires, les films fournis et les QR de démonstration sont disponibles. Utiliser uniquement des données fictives. Les questions sont traitées par le serveur. La console, les flux vidéo, le micro, les scanners, les transferts entre bornes, la caisse et les connexions externes sont désactivés. Aucun agent ni service de secours ne reçoit d’appel.

Uvicorn utilise le port fourni par Render et un seul processus. Les sessions et les bons restent en mémoire. Ils disparaissent au redémarrage. Le domaine Render exact est contrôlé à partir de `RENDER_EXTERNAL_HOSTNAME`. Ne pas ajouter de domaine personnalisé sans adapter la liste des hôtes et la sonde HTTP. Retirer les variables de caméra, les identifiants administratifs et les paramètres de connexion FIDS ou LLM. Leur présence peut empêcher le démarrage. Lancer la démo avec la commande du Blueprint. Le lanceur `start.py` est réservé à la borne locale.

Pour vérifier le profil hors ligne après installation des dépendances, sous Linux ou macOS, dans un environnement propre, lancer cette commande puis ouvrir [la démo locale](http://127.0.0.1:8765/).

```sh
RIHLA_WEB_DEMO=1 RENDER_EXTERNAL_HOSTNAME=rihla-demo.onrender.com \
  python -m uvicorn services.main:app --host 127.0.0.1 --port 8765 --workers 1 --no-access-log
```

## Limites de l’offre gratuite

L’offre consultée comprend 0,1 CPU et 512 Mo par instance, avec 750 heures d’instances gratuites, 5 Go de trafic sortant et 500 minutes de compilation standard par mois partagés dans l’espace Hobby. Les vidéos consomment rapidement le trafic inclus. Vérifier les quotas et les limites de facturation dans **Billing**. Au-delà des quotas, les services peuvent être suspendus ou des frais peuvent s’appliquer si un moyen de paiement est enregistré.

Après 15 minutes sans trafic entrant, le service peut se mettre en veille. Fermer les onglets après les essais et ouvrir la démo deux minutes avant une présentation. Pour une borne en aéroport, conserver le traitement vidéo sur site et prévoir un fonctionnement hors connexion, des accès protégés, une validation des itinéraires et une supervision adaptés au site.

[Tarifs](https://render.com/pricing) · [Offre Free](https://render.com/docs/free) · [GitHub](https://render.com/docs/github) · [Blueprints](https://render.com/docs/blueprint-spec) · [Sondes HTTP](https://render.com/docs/health-checks)
