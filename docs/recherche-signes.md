# LSM, LSF et ASL sur la borne NOURIA

## Choix pour la borne

Pour une demande courte, proposer **un signe isolé, une suggestion écrite, puis une confirmation**. La personne peut corriger au toucher ou écrire sa demande. Le mode signes coupe l’entrée micro. Une réponse écrite doit rester disponible sans son et sans caméra. L’affichage en français, espagnol, arabe ou dans une autre langue ne change pas la langue des signes reconnue.

Le [sélecteur de langue des signes](signes.md) isole les trois lexiques. Seule la langue choisie est chargée à la demande. Le lexique marocain vise l’aide, les toilettes, le train, le café, la prière et l’ascenseur. Un signe comme « ascenseur » exprime un besoin. Le trajet proposé dépend du plan réellement chargé. La borne ne doit jamais déduire une urgence ou valider un itinéraire sans confirmation.

### Comment la vidéo est interprétée

1. Sur l’appareil, [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) suit jusqu’à deux mains. Ses sept poses prédéfinies permettent des raccourcis d’interface. Ces poses ne suffisent pas à reconnaître une langue des signes.
2. Dans chaque langue, le module [sign-motion.js](../apps/terminal/sign-motion.js) compare l’évolution de la forme et du mouvement des mains aux seules références du dictionnaire choisi. L’alignement temporel dynamique (DTW) tolère un rythme différent. Un seuil de distance et un écart minimal avec la deuxième interprétation permettent de rejeter des gestes ambigus. Ces distances ne mesurent pas une probabilité.
3. Le module ne lit ni le regard, ni les expressions, ni la position des mains par rapport au visage. Ces limites liées aux [composantes non manuelles](https://arxiv.org/abs/2008.09918) comptent particulièrement lorsque le vocabulaire augmente. Des signes proches, une variante régionale ou des mains occultées peuvent conduire à une confusion ou à une absence de proposition. Il ne traduit pas de phrases en continu.

## Sources et reproduction

### LSF et ASL

- Le [manifeste LSF](../tools/sign_sources_lsf.json) identifie les six vidéos de Wikimedia Commons. Hugo en résidence et Taliba31 ont publié leurs vidéos sous CC0. Les extraits de Laura Jauvert montés par Edouard-lopez sont sous [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Deux personnes illustrent « ascenseur ».
- Le [manifeste ASL](../tools/sign_sources_asl.json) identifie quatre animations de [Studio Galt](https://github.com/StudioGalt/Sign-Language-Mocap-Archive), sous CC0. Elles utilisent une capture de mouvement rejouée sur un avatar. Il faudra vérifier la généralisation à des mains humaines et aux variantes d’usage.
- Les manifestes fixent les empreintes des fichiers. Les intervalles d’images commencent à zéro et excluent la borne de fin. Ils isolent le signe utile. Le recadrage de « gare » en LSF centre le geste sur le haut du corps. Le signe « train » a été écarté après plusieurs rejets en caméra virtuelle. Le suivi opère sur des images de 480 pixels au plus sur le grand côté, à 15 images par seconde et à 12 en miroir. Les 12 trajectoires LSF et les 8 trajectoires ASL incluent ces variantes.
- Le navigateur ne compare pas simultanément les lexiques. Les gestes rapides utilisent un circuit séparé. Les réponses et le menu restent dans la langue écrite choisie. La personne peut par exemple demander un café en ASL et lire la proposition en darija.

### LSM

Le fichier [mosl.json](../apps/terminal/vendor/signs/mosl.json) est une adaptation sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) du corpus **A Dataset for Moroccan Sign Language (MoSL)**, version 1, Fatima Ben Zaid, Mohamed Benaddy et Abdelbasset Boukdir (2025), [DOI 10.17632/23phgyt3mt.1](https://doi.org/10.17632/23phgyt3mt.1). Les auteurs décrivent 2 199 vidéos de signes isolés fournies par l’association Shorouk des sourds et malentendants de Ouarzazate. [La publication associée](https://doi.org/10.1016/j.dib.2025.112395) décrit la constitution du jeu de données. Cette licence ne vaut ni validation linguistique de NOURIA, ni autorisation de réutiliser l’image des personnes pour une campagne.

Les extraits proviennent du [dépôt Multimodal-Moroccan-SLG à la révision retenue](https://github.com/soufianeboulahcen/Multimodal-Moroccan-SLG/tree/0f24da323f9708e9ce024ad7eae1c634989218f5/.devcontainer/Dataset/mosl_videos_dataset_Diverse), qui [attribue son corpus à MoSL](https://github.com/soufianeboulahcen/Multimodal-Moroccan-SLG/blob/0f24da323f9708e9ce024ad7eae1c634989218f5/LICENSE). Le contenu de ce dépôt et celui de l’archive Mendeley ne sont pas certifiés identiques. Le [manifeste](../tools/sign_sources.json) fixe les fichiers utilisés, leurs empreintes SHA-256 et leurs libellés arabes simplifiés.

[Le script d’export](../tools/export_signs.py) utilise le même moteur de détection que la borne. Pour la LSM, il prélève une image sur deux, écarte les mains hors cadre ou au repos en bas de l’image, coupe les extrémités vides et arrondit les coordonnées. Chaque instant contient jusqu’à deux mains, triées de gauche à droite selon l’abscisse du poignet. Une main comporte 21 couples `[x,y]` normalisés par la largeur et la hauteur. Une main absente vaut `null`. Aucun extrait vidéo, visage, enregistrement audio ou identifiant de personne n’est distribué avec les trajectoires.

Les dix vidéos sources donnent **treize trajectoires pour six demandes**. Les trois entrées marquées `alternate` dans le manifeste (aide 1668, café 1603, prière 1073) font chacune l’objet d’un second passage dans MediaPipe. L’exporteur inverse l’image horizontalement, ajoute des marges symétriques pour passer de 460 × 460 à 640 × 480 et prélève 15 images par seconde à partir de la deuxième image. Cette opération modifie le suivi des mains et la cadence. Elle ne représente ni trois nouveaux signes ni trois nouvelles personnes.

Dans un environnement de développement avec Python, OpenCV, Playwright et Chromium, depuis la racine du dépôt, choisir l’une des commandes suivantes.

```sh
# Hors ligne, en pointant vers le dépôt source déjà téléchargé
python tools/export_signs.py --sources /chemin/vers/Multimodal-Moroccan-SLG

# Avec téléchargement temporaire des seuls fichiers de chaque manifeste
python tools/export_signs.py --download
python tools/export_signs.py --language lsf --download
python tools/export_signs.py --language asl --download
```

La borne ne télécharge jamais ces vidéos. Une version différente du décodeur, du navigateur ou du modèle peut changer quelques coordonnées. Vérifier les tests à chaque nouvel export.

## Quelle vidéo intégrer ensuite ?

| Usage | Recommandation |
| --- | --- |
| Expliquer un signe ou répondre à une demande courante | Tourner des clips courts avec des personnes sourdes pratiquant la langue des signes choisie. Cadrer le visage, le buste et les deux mains en entier, avec un fond uni, un bon contraste, des commandes de pause et de relecture et un texte équivalent. Voir les [recommandations du W3C](https://www.w3.org/WAI/media/av/sign-languages/). |
| Comprendre davantage de signes | Comparer les trajectoires à un modèle temporel entraîné sur plusieurs personnes et variantes. Tester l’apport des repères du visage et du buste avec [MediaPipe Holistic](https://ai.google.dev/edge/mediapipe/solutions/vision/holistic_landmarker). Le [corpus MSL de Maarouf et coll.](https://doi.org/10.17632/85hhbtykrp.1) fournit 2 310 clips et des coordonnées 3D de 75 points. Vérifier les droits et consentements avant utilisation, notamment pour les mineurs présents dans ce corpus. |
| Demande complexe ou urgente | Prévoir un accès visible au personnel et, avec accord explicite, à un interprète humain en vidéo maîtrisant la langue locale. Une telle liaison nécessite un opérateur, des horaires et une politique de confidentialité. |

[Sign-Speak](https://www.sign-speak.com/) décrit un service qui reçoit des vidéos en langue des signes américaine (ASL) et produit des sous-titres. Les solutions d’avatar [Signapse](https://www.signapse.ai/) et [Hand Talk](https://www.handtalk.me/en/) illustrent la génération de contenus signés dans d’autres langues. Les offres consultées ne démontrent pas la reconnaissance de la langue des signes marocaine depuis la caméra d’une borne. Leur achat ne répondrait donc pas au besoin d’entrée vidéo sans validation complémentaire.

## Critères avant usage public

Faire vérifier chaque lexique par des personnes sourdes signantes de la communauté concernée. Séparer les personnes de référence de celles qui évaluent le système. Tester les variantes régionales, les mains dominantes, les personnes assises, les manches longues, les contre-jours, les passants, les signes hors liste et les gestes ordinaires. Mesurer par signe les bonnes propositions, les confusions, les rejets et la latence jusqu’au texte affiché sur borne et sur iPhone. Un test rejouant les références sert à détecter une régression. Il ne permet pas de publier un taux de reconnaissance.

Contrôler aussi les permissions refusées, le clavier seul, la sortie du mode, l’absence de piste micro et d’envoi d’images, ainsi que l’absence d’action automatique en cas de silence ou de doute. Les fonctions prospectives ci-dessus restent à valider avant déploiement.
