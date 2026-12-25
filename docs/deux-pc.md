# Tester l’accueil et la reprise sur deux PC

[Accueil](../README.md) · [Démo vidéo](demo.md) · [Lanceur du PC 2](../lancer_b02.py)

**Démarrer un seul serveur, sur le PC 1.** Les deux navigateurs partagent ainsi les codes et les préférences stockés dans la mémoire du même processus. Chaque poste utilise sa propre webcam. Les images que B02 envoie pour analyse transitent par le tunnel SSH vers le PC 1.

## Installer le banc d’essai

- **PC 1** — Python 3.12, le projet complet et une connexion au premier lancement pour installer les dépendances. Pour l’essai à deux postes, prévoir un serveur SSH déjà autorisé et accessible depuis le PC 2 sur le port 22, avec un compte de test permettant le transfert local vers `127.0.0.1:8765`.
- **PC 2** — Python 3.12, le client OpenSSH avec prise en charge de `-F none`, le fichier `lancer_b02.py` et le port local 8765 libre. Le lanceur utilise le nom réseau ou l’adresse IPv4 du PC 1 et ignore les alias de configuration SSH. Les dépendances de vision restent sur le PC 1.
- **Chaque poste** — Chrome ou Edge, webcam, éclairage frontal et son pour essayer la voix. Utiliser deux machines de confiance, un volontaire informé et des vols fictifs. Le tunnel donne accès à toute l’application locale. Conserver la clé d’administration sur le PC 1.

| Poste | Windows | macOS ou Linux |
| --- | --- | --- |
| PC 1, dossier du projet | `py -3.12 demarrer.py --demo --accueil` | `python3.12 demarrer.py --demo --accueil` |
| PC 2, dossier du lanceur | `py -3.12 lancer_b02.py demo@PC1` | `python3.12 lancer_b02.py demo@PC1` |

1. Sur le PC 1, ouvrir [B01](http://127.0.0.1:8765/). Vérifier que le [diagnostic HTTP](http://127.0.0.1:8765/health) indique `ok` et `simulation`. Ajouter `--yolo` au démarrage pour tester aussi le comptage YOLO. L’option `--accueil` télécharge YuNet au premier lancement. Le comptage YOLO et l’accueil sont indépendants.
2. Sur le PC 2, remplacer `demo@PC1` par le compte et l’hôte convenus. Vérifier l’empreinte de la clé SSH du PC 1 auprès de son administrateur avant de l’accepter. Suivre les invites OpenSSH dans le terminal. Le lanceur attend jusqu’à 90 secondes que la démo réponde puis ouvre [B02](http://127.0.0.1:8765/?kiosk=B02). Au besoin, ouvrir le lien à la main.
3. Laisser les deux terminaux ouverts. L’application reste à l’écoute sur la boucle locale du PC 1. Le lanceur n’installe aucun service et ne modifie aucune règle réseau.

**Pour simuler les deux postes sur un PC**, lancer uniquement la commande du PC 1. Ouvrir B01 et B02 dans deux profils de navigateur distincts. Avec une seule caméra, la libérer sur B01 avant de l’utiliser sur B02. Cette variante teste le partage de contexte, sans mesurer la latence du réseau entre deux machines.

Pour le [parcours à trois bornes](pilote.md), ouvrir aussi [B03](http://127.0.0.1:8765/?kiosk=B03) sur le même serveur.

## Recette avec le vol RX101

| Étape | Essai | Critère de réussite |
| --- | --- | --- |
| 1 | Sur B01, activer **Accueil caméra** et autoriser la webcam. Passer de dos, puis s’arrêter de face deux secondes et se retourner. | Aucun accueil automatique pendant ces deux passages. |
| 2 | Revenir seul, visage et buste bien cadrés, yeux visibles. Rester immobile de face quatre secondes puis attendre encore quelques secondes. | Un seul salut. Vérifier le texte et, si elle est activée et disponible, la synthèse vocale. |
| 3 | Demander la porte du vol RX101 vers Séoul. Choisir une langue et, au besoin, le trajet sans marches. Demander de continuer sur une autre borne. | Relever le code de six chiffres à usage unique. Garder le code privé. |
| 4 | Sur B02, reprendre le trajet dans l’heure avec le QR ou les chiffres. | Le calcul repart des formalités vers A03 avec les préférences choisies. Une seconde saisie du même code court échoue. |
| 5 | Recommencer en choisissant la reprise sur plusieurs bornes sur B01. Sur B02, essayer le code de douze chiffres après plus de trois minutes. | La reprise reste possible dans la limite d’une heure, tant que le processus du PC 1 conserve les données. |
| 6 | Pour l’essai de tenue, activer l’option avec accord du volontaire sur les deux bornes, dès l’accueil. Cocher aussi **Joindre les deux couleurs** au transfert réutilisable sur B01. Utiliser un haut uni, puis recommencer avec une autre personne vêtue de la même couleur. | Une ressemblance peut suggérer une reprise. Aucun vol ni préférence ne doit être révélé avant validation du code. Le code doit fonctionner même si la tenue change. |

Le système estime la frontalité. Un reflet sur les lunettes, une faible luminosité ou un réseau lent peuvent interrompre le décompte. Ce test ne mesure ni la direction précise des yeux ni l’identité du volontaire. En cas de difficulté, essayer à nouveau en pleine lumière ou utiliser les commandes tactiles.

## Arrêt et dépannage

- **Port occupé ou code inconnu** — contrôler que le PC 2 utilise le lanceur seul. Deux serveurs indépendants auraient deux mémoires distinctes.
- **B02 ne s’ouvre pas** — contrôler le diagnostic du PC 1, puis la disponibilité du compte SSH et du transfert convenu. Si l’accès manque, essayer les deux profils sur un seul poste.
- **Caméra indisponible** — vérifier l’autorisation du navigateur pour `127.0.0.1`, la caméra sélectionnée et les autres applications susceptibles de l’utiliser. Conserver la borne au premier plan.
- **Fin de l’essai** — fermer les onglets et appuyer sur Ctrl+C dans chaque terminal en commençant par le PC 2. L’arrêt du tunnel seul laisse le serveur du PC 1 en fonctionnement. L’arrêt du serveur efface les codes en mémoire.
