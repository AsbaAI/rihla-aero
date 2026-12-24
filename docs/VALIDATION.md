# RIHLA Live sur la borne 0.4

Essais locaux sur données fictives, base `fc1378a`. Les deux bornes partagent le serveur de démonstration. Le studio Sprint 0 reste autonome.

## Comportement livré

Le bouton **Accueil caméra** active le seul capteur frontal existant. La pose 01 regarde le voyageur. Quatre secondes de présence continue déclenchent le salut 02, puis l’écoute 11. Le sourire 04 accompagne la réponse. Les poses 12 et 13 montrent uniquement la première manœuvre gauche ou droite du parcours GUIDE contrôlé pour la borne. Aucune déduction à partir de la position d’une porte sur le plan. En synthèse vocale, le navigateur doit signaler la frontière de mot de cette première étape pour déclencher le geste. À défaut, le sourire reste affiché. En mode silencieux le geste accompagne le texte.

**Échap** interrompt le son et le geste. Le bouton **Lecture vocale** désactive aussi les réponses sonores suivantes. Le changement de trajet, la fin de session et le retrait de la page interrompent le lecteur. La voix et les sous-titres de guidage utilisent la même phrase. Le micro de la borne 0.4 reste volontaire. Web Speech dépend du navigateur et peut contacter son fournisseur. Pour un usage hors ligne, vérifier les voix locales et la configuration du navigateur ou laisser les fonctions vocales désactivées.

Les six WebP de `apps/terminal/portrait` proviennent des PNG du kit, redimensionnés en 480 × 600 sans miroir. Le serveur ne monte aucun dossier du kit. Les autres poses restent dans le studio, notamment l’articulation, le billet et le plan en pied. Aucun geste de marche ni déformation du portrait dans l’interface.

## Reproduire

Installer les dépendances du [README](../README.md) et FFmpeg, puis exécuter à la racine avec Python 3.12 dans l’environnement du projet.

```sh
python preparer_visage.py
python -B start.py
```

Depuis un second terminal avec le même environnement, une fois la recette d’administration terminée, lancer la recette Live. L’exercice d’alerte de la console interrompt toutes les sessions de son serveur.

```sh
export RIHLA_BROWSER="$(command -v chromium)"
RIHLA_TEST_FACE=1 RIHLA_CAPTURE="$PWD/local/accueil.png" python -B tests/browser_live.py
```

Omettre `RIHLA_TEST_FACE` pour les essais sans modèle. La webcam virtuelle utilise la pose 01 du kit en boucle. Les événements Web Speech sont simulés. Le test du lecteur utilise le film fictif 01 comme source technique. Aucun enregistrement vocal ni image de visiteur ne quitte le poste pendant cette recette.

| Vérification locale | Résultat |
| --- | --- |
| Contrats, tests Python et relecture des clips | 9 tests du noyau, 105 tests applicatifs avec YuNet, 3 relectures réussies |
| JavaScript et budget | Syntaxe, tests de calcul et export HTML réussis |
| Chromium avec console, films, caméra et changements de vols | Alerte, plan, visite 3D, billet RX102, transfert par code court et long, révocation et changement de porte vérifiés |
| Accueil avec YuNet | Interruption à 3 s sans parole, un salut après 4 s, écoute puis question RX101 vers A03 |
| Décisions de démonstration | B01 vers A03 en 30 min, 48 avec pause, 36 sans marches. Reprise B02 en 22 min. Gestes B02 vers A03 à gauche et B04 à droite |
| Réponses et médias | Ancienne réponse RX101 écartée après RX102, refus BLOCK sans annonce, Échap, MP4 local, absence du fichier, refus de lecture et mouvement réduit |
| Affichage | 1440 × 1000 en français, 390 × 844 en arabe et 1080 × 1920 en anglais, sans débordement horizontal ni chevauchement du plan. Accueil vertical aussi vérifié en français |

## Ajouter ultérieurement un accueil filmé

Le mode livré est un aperçu en poses. Aucun GPU, modèle Ditto installé, WAV autorisé ou clip d’accueil validé n’était disponible pour cette recette. Le naturel des mouvements, la prononciation, la synchronisation labiale et la latence audio/vidéo restent à mesurer sur matériel réel. Les deux profils Chromium ne mesurent pas le réseau entre deux PC.

Dans un environnement Ditto local autorisé avec ses poids, FFmpeg et ffprobe, placer la voix PCM hors des chemins servis, par exemple dans `local/accueil-fr.wav`. Le texte doit correspondre exactement à `greet` dans `apps/terminal/labels.js`. Pour essayer le rendu facial facultatif depuis la racine, avec Ditto installé à côté du dépôt, utiliser les commandes suivantes.

```sh
python codex/rihla-live/kit/tools/render_portrait.py --ditto ../ditto-talkinghead --wav local/accueil-fr.wav --clip accueil-fr --dry-run
python codex/rihla-live/kit/tools/render_portrait.py --ditto ../ditto-talkinghead --wav local/accueil-fr.wav --clip accueil-fr
```

Le résultat expérimental dans `codex/rihla-live/kit/avatar/media/accueil-fr.mp4` anime le visage seul. Produire séparément le geste 01 → 02 → 01. Contrôler la continuité du visage, des mains, des bijoux et de la broderie, le cadrage 4:5 et la synchronisation sur toute la phrase. Après validation seulement, installer le montage final avec sa propre piste audio dans `apps/terminal/portrait/greet-fr.mp4`. Les deux autres noms sont `greet-en.mp4` et `greet-ar.mp4`. Les MP4 restent ignorés par Git.

Au prochain état de la borne, le clip de la langue active devient disponible pour le salut standard avec son. Le lecteur évite toute synthèse simultanée. Il revient aux poses si le démarrage dépasse 1,8 s, si la lecture est refusée ou si le mouvement réduit est demandé. Il coupe le clip après 15 s au maximum. Une interruption après démarrage ne répète pas la phrase. La proposition de reprise conserve son propre texte.
