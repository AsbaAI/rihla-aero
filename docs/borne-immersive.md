# RIHLA Aéro · Borne immersive 0.5.0-dev

Ce prototype fonctionne avec le terminal, les billets et les vols fictifs du dépôt. Il garde FastAPI et le navigateur local. Aucun service d’aéroport n’a été connecté pour ces essais.

## Parcours rapide

1. Lancer `python3.12 demarrer.py --demo` ou `py -3.12 demarrer.py --demo` sous Windows. Ouvrir [B01](http://127.0.0.1:8765/). Sélectionner la langue. La touche d’agrandissement active le plein écran. Pour un poste administré, configurer le démarrage en mode kiosque avec l’exploitant.
2. Ouvrir **… → Simuler une arrivée** pour déclencher le salut et son annonce. Cette commande de démonstration termine une éventuelle session précédente. Pour tester l’entrée et la sortie avec le capteur, sélectionner le clip **01** comme source de la borne B01 dans la console d’administration.
3. Toucher un départ ou saisir « Je cherche ma porte ». Rihla propose le vol, la ville ou le billet. « Je veux scanner » et « Je veux scanner mon billet » ouvrent le lecteur. La caméra demande une activation si son accès n’est pas déjà accordé. La fermeture, la fin de lecture ou le délai de 30 secondes arrêtent la capture de scan.
4. Avec la webcam, présenter un [billet de test](http://127.0.0.1:8765/tickets/). Sans matériel, le menu **… → Essais vidéo → 02** permet de faire lire RX102. Vérifier la ville, le vol et l’heure avant confirmation.
5. Tester « RX101 sans escaliers », puis « Puis-je prendre un café avant l’embarquement ? ». La contrainte sans marches reste active jusqu’à sa désactivation manuelle ou à la fin de la session. La pause dépend de la marge du vol. Sur RX102 à B01, le trajet direct vers A01 reste affiché. La porte et la première instruction priment sur la vidéo. Le mode de réduction des animations ouvre le plan.
6. **Accueil** clôt la session et revient au choix de destination dans la langue actuelle. **Terminer** réinitialise également la langue. Vérifier que « Où est ma porte ? » ne redonne plus le vol précédent.

## Rendu et voix

Le personnage est assemblé dans `apps/terminal/avatar3d.js` à partir de volumes, de matériaux et d’articulations Three.js. L’écran utilise un fond ivoire, des accents rouge, vert et or et des motifs géométriques. Les fontes Manrope, Fraunces et Noto Kufi Arabic sont livrées avec leurs licences. Le [module Three.js](../apps/terminal/vendor/README.md) est local. Un écran sans WebGL 2 conserve les actions, l’illustration SVG et les consignes textuelles. La bouche bouge durant les annonces, sans synchronisation phonème par phonème.

Les six fichiers de `apps/terminal/voice/` sont des annonces synthétiques originales de salut et de scan. Vérifier la diction arabe avec des locuteurs avant un pilote, en particulier « مساعدتك » et « هنا ». Pour l’accueil sans clic, vérifier les autorisations de lecture automatique avec l’administrateur du navigateur. Certains postes interdisent le son avant la première interaction. Les sous-titres et les boutons restent disponibles.

Les réponses dynamiques utilisent la synthèse du navigateur. Le micro demande un accord initial par session, écoute une seule phrase et s’arrête au plus tard au bout de 14 secondes. Après accord, la confirmation d’un vol peut aussi se faire via **Répondre à voix haute**, puis « oui » ou « non ». La reconnaissance vocale Web Speech peut envoyer le son au fournisseur du navigateur. Désactiver la voix depuis la console si cette configuration ne convient pas. La borne n’enregistre pas les conversations dans une base.

## Présence sans clic

- Choisir une source de borne dans la console, ou définir `RIHLA_USB_KIOSK=B01` et `RIHLA_USB_INDEX=1` dans l’environnement du processus avant de démarrer pour ouvrir automatiquement une caméra USB dédiée à l’indice 1. Vérifier l’indice et les autorisations sur le poste. Une seule source de présence par processus, associée à B01 ou B02. Utiliser un périphérique distinct pour les billets.
- Par défaut, le détecteur compare l’image à un fond fixe. Avec `--yolo`, vérifier dans la console que le moteur actif reste YOLO. Les mesures indiquent une présence dans le champ de la caméra. Elles ne mesurent pas la distance ni l’intention. Restreindre et tester ce champ hors du flux des passants. Aucun capteur ToF n’a été validé.
- Le serveur publie les transitions stabilisées par événements SSE sur `GET /v2/presence?kiosk=B01`. Il exige des observations positives durant au moins 0,4 s après le premier filtrage et négatives durant au moins 0,8 s pour l’absence. Le navigateur laisse 2,6 s supplémentaires pour une brève perte de suivi. Une panne seule ne vaut pas départ. Le délai normal d’inactivité reste de 90 s.
- Le test séparé **… → Accueil caméra** utilise YuNet, préparé via `--accueil`. Il exige quatre secondes de frontalité et s’arrête après 30 s d’attente. Il n’est pas nécessaire au réveil automatique.

## Lecture et données

Le mode [lecteur USB](http://127.0.0.1:8765/?reader=usb) attend un lecteur 2D configuré en clavier avec terminaison Entrée. Dans la fenêtre de scan, le champ masqué reçoit une ligne. Pour simuler un lecteur, taper `RX101` et Entrée. `POST /v2/vision/code` renvoie seulement le numéro de vol candidat. Le clavier doit correspondre au codage du lecteur. La webcam suit une autre voie, via `POST /v2/vision/frame?role=kiosk&scan=true` qui renvoie `model=ticket` et ne calcule pas l’occupation. Les images du billet ne chargent pas YOLO. Aucun de ces modes n’authentifie le passager ni le titre de transport. Seuls les codes simples et certains BCBP à un tronçon sont compris. La concordance de date et de trajet doit encore être vérifiée pour des billets réels.

La source FIDS de test refuse les retours de version et les contenus contradictoires à version identique. Le dernier repère accepté reste en mémoire jusqu’au redémarrage ou au changement d’URL. Le graphe est fictif. Le code court de transfert de 3 minutes reste adapté uniquement à la démonstration à deux postes voisins.

## Recette automatisée

La recette `tests/browser_smoke.py` lance aussi `tests/browser_immersive.py` lorsque `RIHLA_TEST_ADMIN=1` et `RIHLA_TEST_CLIPS=1` sur une instance locale jetable avec la même clé de console. Le test utilise un clip comme source, un micro simulé et un champ de lecteur USB alimenté au clavier. Il charge les MP3 dans Chromium, vérifie les poses et le renouvellement de session. Les options Chromium du test sont réservées au processus automatisé.

Avant un vrai pilote, vérifier le son sur haut-parleur, le bruit de fond, la portée des gestes, les déclenchements intempestifs, la lisibilité en fauteuil et la fluidité sur le GPU choisi. Faire valider la collecte des données, les chemins et les durées par l’exploitant.
