# NourIA Aéro · Borne immersive 0.5.0-dev

Ce prototype fonctionne avec le terminal, les billets et les vols fictifs du dépôt. Il garde FastAPI et le navigateur local. Aucun service d’aéroport n’a été connecté pour ces essais.

## Parcours rapide

1. Lancer `python3.12 demarrer.py --demo` ou `py -3.12 demarrer.py --demo` sous Windows. Ouvrir [B01](http://127.0.0.1:8765/). Sélectionner la langue. La touche d’agrandissement active le plein écran. Pour un poste administré, configurer le démarrage en mode kiosque avec l’exploitant.
2. Ouvrir **… → Simuler une arrivée** pour déclencher le salut et son annonce. Cette commande de démonstration termine une éventuelle session précédente. Pour tester l’entrée et la sortie avec le capteur, sélectionner le clip **01** comme source de la borne B01 dans la console d’administration.
3. Toucher un départ ou saisir « Je cherche ma porte ». NourIA propose le vol, la ville ou le billet. « Je veux scanner » et « Je veux scanner mon billet » ouvrent le lecteur. La caméra demande une activation si son accès n’est pas déjà accordé. La fermeture, la fin de lecture ou le délai de 30 secondes arrêtent la capture de scan.
4. Avec la webcam, présenter un [billet de test](http://127.0.0.1:8765/tickets/). Sans matériel, le menu **… → Essais vidéo → 02** permet de faire lire RX102. Vérifier la ville, le vol et l’heure avant confirmation.
5. Tester « RX101 sans escaliers », puis « Puis-je prendre un café avant l’embarquement ? ». La contrainte sans marches reste active jusqu’à sa désactivation manuelle ou à la fin de la session. La pause dépend de la marge du vol. Sur RX102 à B01, le trajet direct vers A01 reste affiché. La porte et la première instruction priment sur la vidéo. Le mode de réduction des animations ouvre le plan.
6. **Accueil** clôt la session et revient au choix de destination dans la langue actuelle. **Terminer** réinitialise également la langue. Vérifier que « Où est ma porte ? » ne redonne plus le vol précédent.

## Temps disponible et choix du passager

La borne soustrait le temps de trajet et 20 minutes de réserve à la durée avant l’embarquement. Ces seuils de démonstration restent à valider avec l’exploitant. L’horloge fictive de B01 reste fixée à 15 h.

- **Séoul RX101** laisse 55 minutes de marge nette. Dès 30 minutes de marge, NourIA indique que le passager est très en avance et lui propose d’attendre si le passage n’est pas encombré. « Je préfère attendre ici » affiche le départ conseillé au plus tard à 15 h 55. Aucun rappel différé n’est programmé.
- **Un petit café** ajoute le trajet par le café et dix minutes sur place, uniquement si le moteur de trajet le permet. L’arrivée passe à 15 h 48.
- **Visiter la boutique Atlas** ajoute dix minutes aux formalités, sur le chemin de la porte. NourIA affiche le plan et l’arrivée estimée à 15 h 40. L’offre de 10 % pour toute la famille est fictive et réservée à la simulation locale. Le [bon par QR](commerce.md) fonctionne uniquement avec la caisse de démonstration. Elle disparaît avec une source FIDS externe.
- **Dakar RX103** laisse neuf minutes de marge nette. Le trajet vers B04 s’affiche directement.
- **Paris RX102** donne une arrivée à 15 h 29 pour un embarquement à 15 h 36. NourIA signale le risque de retard. Si l’arrivée estimée atteint ou dépasse l’heure d’embarquement, elle signale le retard et recommande de prévenir un agent. Les deux alertes excluent les pauses. Un départ passé ou incertain reste soumis au refus de guidage.

La voix, le clavier et les boutons passent par le même calcul de trajet. Chaque actualisation revérifie le choix, les fermetures, le vol et l’accessibilité. « Suis-je en retard ? » conserve la pause déjà choisie pendant cette vérification. La reprise à B02 ou B03 recalcule le trajet depuis cette borne sans reconduire la pause.

## Rendu et voix

À l’accueil, [NourIA Live](../apps/terminal/portrait/01.webp) utilise 17 photos optimisées du [kit original de vingt poses](https://github.com/AsbaAI/rihla-aero/tree/cf616781c0ea487cd389c6af0919466ee81e974c/codex/rihla-live/kit/avatar). Le salut, la main sur le cœur et l’inclinaison de la tête suivent la conversation. Les formes de bouche sont tirées des poses 04, 05 et 06. Le lecteur pilote le rythme de l’accueil, et les frontières de mots de la synthèse vocale recalent l’articulation lorsqu’elles sont disponibles. Les pauses et interruptions arrêtent l’animation. La veille utilise également les prises en pied 17 à 20. La préférence de réduction des animations désactive les séquences et le clignement. Sans image principale, l’avatar de guidage prend le relais : le module 3D n’est téléchargé que dans ce cas.

Les photos mesurent 800 × 1000 pixels. Elles s’affichent dans une fenêtre andalouse, un arc outrepassé sur deux piédroits dessiné en CSS dans [portrait.css](../apps/terminal/portrait.css), sans image supplémentaire. Le liseré passe au vert quand NourIA parle.

Le serveur compresse le code et les styles. Le navigateur garde les photos, les polices et les voix pendant un jour et revérifie le code à chaque visite ([assets.py](../services/assets.py)). Les pages et les réponses de l’API ne sont jamais conservées.

En mode Realtime, le portrait et l’avatar 3D utilisent le niveau sonore de la réponse de NourIA. L’ouverture de la bouche s’adapte au volume récent et revient au repos pendant les silences. L’animation ne lit pas le micro du passager et n’ajoute aucun délai à la sortie audio.

Cette animation par poses ne simule ni le mouvement continu des cheveux ni l’articulation exacte des phonèmes. Pour la version de production, prévoir une capture de la comédienne ou un personnage 3D articulé avec squelette, expressions faciales, mouvements de lèvres pilotés par la voix et simulation des mèches. Vérifier le contact des pieds, les transitions main et visage, et l’arrêt immédiat de la parole lors d’une interruption. Les vidéos préenregistrées conviennent aux gestes d’attente et d’approche.

Dans les fenêtres de dialogue et le guidage, le personnage est assemblé dans `apps/terminal/avatar3d.js` à partir de volumes, de matériaux et d’articulations Three.js. L’écran utilise un fond ivoire, des accents rouge, vert et or et des motifs géométriques. Les fontes Manrope, Fraunces et Noto Kufi Arabic sont livrées avec leurs licences. Le [module Three.js](../apps/terminal/vendor/README.md) est local. Un écran sans WebGL 2 conserve les actions, l’illustration SVG et les consignes textuelles. La bouche bouge durant les annonces, sans synchronisation phonème par phonème.

Les annonces de bienvenue et de scan sont disponibles dans les cinq langues. L’hôtesse utilise les enregistrements d’accueil originaux en français, anglais et arabe, sauf si la synthèse système est imposée. Le guidage conserve par défaut la voix masculine. Le timbre des annonces françaises a été ajusté en postproduction. Les risques de retard et l’avance sont enregistrés en français et en anglais. Les consignes de direction, de confort et de réduction disposent aussi d’enregistrements français. La console permet de sélectionner les anciennes annonces ou la synthèse du système. Prévoir une validation de la diction et de l’accent par des locuteurs sur le matériel final. Pour l’accueil sans clic, vérifier les autorisations de lecture automatique avec l’administrateur du navigateur. Certains postes interdisent le son avant la première interaction. Les sous-titres et les boutons restent disponibles.

Les réponses dynamiques utilisent la synthèse du navigateur. En profil interactif, la conversation continue réutilise le micro et limite chaque extrait à 10 secondes. Le [démarrage personnel](demo-interactive.md) est propre au déploiement privé. Après accord, la confirmation d’un vol peut aussi se faire via **Répondre à voix haute**, puis « oui » ou « non ». La reconnaissance vocale Web Speech peut envoyer le son au fournisseur du navigateur. Désactiver la voix depuis la console si cette configuration ne convient pas. La borne n’enregistre pas les conversations dans une base.

### Piste de développement pour un avatar articulé

Sur un poste de test équipé d’un processeur graphique, comparer l’affichage actuel à un prototype articulé. Conserver le costume et valider les droits du modèle et de l’interprète. Préparer les gestes d’attente, de salut, de marche et de direction. Rejouer les mouvements sur un squelette et tester les collisions des cheveux avec les épaules. Une piste d’étude utilise [MetaHuman Animator](https://dev.epicgames.com/documentation/en-us/metahuman/metahuman-animator-in-unreal-engine) et la [simulation physique des cheveux](https://dev.epicgames.com/documentation/en-us/unreal-engine/hair-physics-in-unreal-engine).

Synchroniser bouche et gestes sur l’horloge du son effectivement joué. L’accès aux échantillons de la synthèse du navigateur varie selon le système. Vérifier la fermeture des lèvres pendant les silences, les sons « m », « p » et « ou », les reprises de parole autorisées et le maintien du guidage protégé. Mesurer le retard image-son et la charge face au rendu actuel en français et en darija. Une [diffusion vidéo interactive](https://dev.epicgames.com/documentation/en-us/unreal-engine/pixel-streaming-in-unreal-engine) ajouterait un flux à qualifier séparément. Ces options ne sont pas incluses dans les gabarits de déploiement.

## Présence sans clic

- Choisir une source de borne dans la console, ou définir `RIHLA_USB_KIOSK=B01` et `RIHLA_USB_INDEX=1` dans l’environnement du processus avant de démarrer pour ouvrir automatiquement une caméra USB dédiée à l’indice 1. Vérifier l’indice et les autorisations sur le poste. Une seule source de présence par processus, associée à B01, B02 ou B03. Utiliser un périphérique distinct pour les billets.
- Par défaut, le détecteur compare l’image à un fond fixe. Avec `--yolo`, vérifier dans la console que le moteur actif reste YOLO. Les mesures indiquent une présence dans le champ de la caméra. Elles ne mesurent pas la distance ni l’intention. Restreindre et tester ce champ hors du flux des passants. Aucun capteur ToF n’a été validé.
- Le serveur publie les transitions stabilisées par événements SSE sur `GET /v2/presence?kiosk=B01`. Il exige des observations positives durant 0,4 s par défaut (0,2 à 2 s dans la console) après le premier filtrage et négatives durant au moins 0,8 s pour l’absence. Le navigateur laisse 2,6 s supplémentaires pour une brève perte de suivi. Une panne seule ne vaut pas départ. Le délai normal d’inactivité reste de 90 s.
- Le test séparé **… → Accueil caméra** utilise YuNet, préparé via `--accueil`. Il exige quatre secondes de frontalité et s’arrête après 30 s d’attente. Il n’est pas nécessaire au réveil automatique.

## Lecture et données

Le mode [lecteur USB](http://127.0.0.1:8765/?reader=usb) attend un lecteur 2D configuré en clavier avec terminaison Entrée. Dans la fenêtre de scan, le champ masqué reçoit une ligne. Pour simuler un lecteur, taper `RX101` et Entrée. `POST /v2/vision/code` renvoie le numéro de vol candidat ou un identifiant de match de démonstration. Le clavier doit correspondre au codage du lecteur. La webcam suit une autre voie, via `POST /v2/vision/frame?role=kiosk&scan=true` qui renvoie `model=ticket` et ne calcule pas l’occupation. Les images du billet ne chargent pas YOLO. Aucun de ces modes n’authentifie le passager ni le titre de transport. Seuls les codes simples et certains BCBP à un tronçon sont compris. La concordance de date et de trajet doit encore être vérifiée pour des billets réels.

La source FIDS de test refuse les retours de version et les contenus contradictoires à version identique. Le dernier repère accepté reste en mémoire jusqu’au redémarrage ou au changement d’URL. Le graphe est fictif. Le [QR de reprise](pilote.md) et le code court associé sont valables une heure en simulation.

## Recette automatisée

La recette `tests/browser_smoke.py` lance aussi `tests/browser_immersive.py` lorsque `RIHLA_TEST_ADMIN=1` et `RIHLA_TEST_CLIPS=1` sur une instance locale jetable avec la même clé de console. Le test utilise un clip comme source, un micro simulé et un champ de lecteur USB alimenté au clavier. Il charge les MP3 dans Chromium, vérifie les poses et le renouvellement de session. Les options Chromium du test sont réservées au processus automatisé.

Avant un vrai pilote, vérifier le son sur haut-parleur, le bruit de fond, la portée des gestes, les déclenchements intempestifs, la lisibilité en fauteuil et la fluidité sur le GPU choisi. Faire valider la collecte des données, les chemins et les durées par l’exploitant.
