# Héberger la démonstration RIHLA sur Render

[Déployer la démo personnelle sur Render](https://render.com/deploy?repo=https://github.com/AsbaAI/rihla-aero/tree/rihla-render-private)

La branche `rihla-render-private` sert de point d’entrée pour le bouton de déploiement. Son fichier [render.yaml](../render.yaml) reprend la configuration privée validée. Le service déploie le code de `feat/rihla-v2` après la réussite des contrôles GitHub. Si la configuration du service change, actualiser aussi le fichier de cette branche. Le dépôt peut rester privé.

## Démo personnelle sur téléphone et ordinateur

1. Dans [Render](https://dashboard.render.com/), choisir un espace Hobby et autoriser la lecture du seul dépôt GitHub `AsbaAI/rihla-aero`.
2. Ouvrir le lien de déploiement ci-dessus ou, dans **New → Blueprint**, sélectionner le dépôt, la branche `rihla-render-private` et le fichier `render.yaml` à la racine. Si le service existe déjà, ouvrir son Blueprint et synchroniser la dernière révision au lieu de le recréer.
3. Vérifier le récapitulatif. Il doit indiquer **rihla-prive**, une seule instance Web **Free** à Francfort, sans base, disque ou groupe de variables partagé. Si le prix est nul, choisir **Deploy Blueprint**. Render télécharge les modèles pendant la compilation et vérifie leurs empreintes.
4. Quand le statut est **Live**, ouvrir **rihla-prive → Environment**. Copier le mot de passe généré dans `RIHLA_ACCESS_PASSWORD`. Ne le placer ni dans un lien ni dans Git. Toute personne disposant du mot de passe peut utiliser la borne. Pour révoquer les accès, remplacer la valeur par une nouvelle chaîne aléatoire de 32 caractères ou plus et redéployer.
5. Dans Safari ou Chrome, ouvrir l’adresse HTTPS affichée par Render. Saisir **rihla** comme identifiant et le mot de passe de l’étape 4. Autoriser le micro après avoir choisi **Parler à Rihla**. Demander « Où est le café ? ». Ouvrir **Caméra → Flux → Accepter et activer**, vérifier la mention **OpenCV · YOLO** puis couper la caméra. Pour le scanner, afficher le QR fictif RX102 sur le deuxième appareil. [Parcours détaillé](demo-interactive.md).

### Vérification et confidentialité

- En navigation privée sans identifiants, la racine et `/v2/status` doivent demander un mot de passe. Seul `/health` répond librement avec `status = ok` et `mode = simulation`. Après connexion, `/v2/status` indique `interactive`, `transcription`, `vision` et `scan` à `true`. La console et les connecteurs métier restent bloqués.
- Render termine la connexion HTTPS. Le serveur reçoit les extraits audio et les images uniquement après activation. L’application les traite en mémoire sans les enregistrer. Utiliser des billets fictifs et cadrer uniquement des volontaires. **Terminer** coupe les capteurs et efface la session applicative. Fermer toutes les fenêtres privées pour supprimer les identifiants mémorisés par le navigateur.
- Whisper Tiny multilingue et YOLO11n s’exécutent sur l’instance gratuite. Les temps de réponse dépendent de sa charge. En cas de lenteur, arrêter la caméra avant de parler ou utiliser la saisie texte. Le dialogue est simulé avec des règles aéroportuaires. Aucun vol réel ni appel de secours. Vérifier les licences des modèles avant tout usage commercial.
- Garder `RIHLA_RENDER_PRIVATE=1` et `RIHLA_INTERACTIVE=1` ensemble. Si un modèle manque, relancer la compilation et consulter les journaux. En cas de configuration incomplète, corriger les variables du service privé. Ne jamais transférer de secrets vers le service public.

## Limites de l’offre gratuite

L’offre consultée comprend 0,1 CPU et 512 Mo par instance, avec 750 heures d’instances gratuites, 5 Go de trafic sortant et 500 minutes de compilation standard par mois partagés dans l’espace Hobby. Les vidéos consomment rapidement le trafic inclus. Vérifier les quotas et les limites de facturation dans **Billing**. Au-delà des quotas, les services peuvent être suspendus ou des frais peuvent s’appliquer si un moyen de paiement est enregistré.

Après 15 minutes sans trafic entrant, le service peut se mettre en veille. Fermer les onglets après les essais et ouvrir la démo deux minutes avant une présentation. Pour une borne en aéroport, conserver le traitement vidéo sur site et prévoir un fonctionnement hors connexion, des accès protégés, une validation des itinéraires et une supervision adaptés au site.

[Tarifs](https://render.com/pricing) · [Offre Free](https://render.com/docs/free) · [GitHub](https://render.com/docs/github) · [Blueprints](https://render.com/docs/blueprint-spec) · [Sondes HTTP](https://render.com/docs/health-checks)
