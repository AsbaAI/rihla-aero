# Héberger la démonstration RIHLA sur Render

Le [Blueprint](../render.yaml) relie une branche GitHub à un service Python gratuit. Le dépôt peut rester privé. L’adresse HTTPS de la démo est publique et toute personne qui l’ouvre peut utiliser les parcours fictifs.

## Première installation

1. Se connecter à [Render](https://dashboard.render.com/) et choisir un espace **Hobby**. Autoriser [Render sur GitHub](https://github.com/apps/render/installations/new) à lire le dépôt `AsbaAI/rihla-aero` uniquement.
2. Dans **New → Blueprint**, sélectionner le dépôt, la branche `feat/rihla-v2` et le fichier `render.yaml` à la racine. Créer un service neuf sans groupe de variables partagé.
3. Vérifier que le récapitulatif indique un seul service **Web Service · Free** à Francfort, sans disque ni base payante. Valider avec **Deploy Blueprint** si le tarif affiché est nul.
4. Une fois le statut **Live** obtenu, consulter `/health` sous l’adresse fournie en `.onrender.com`. Vérifier `status = ok`, `mode = simulation`, puis `web_demo = true` sur `/v2/status`.
5. À la racine, choisir **Simuler une arrivée**. Essayer **RX102 · Paris** pour le risque de retard. Terminer puis choisir **RX101 · Séoul** pour la pause et le QR fictif. Demander ensuite « Où est la salle de prière ? » pour contrôler le guidage.

Les prochains envois sur cette branche déclenchent le déploiement après la réussite des contrôles GitHub. Vérifier l’onglet **Events**. Si le dépôt ou la branche change, adapter également le champ `branch` dans le Blueprint.

## Ce que le profil expose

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
