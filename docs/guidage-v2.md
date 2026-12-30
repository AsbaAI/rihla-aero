# Départ guidé sur une borne NourIA

Sur B01, choisir **Services → Salle de prière**. Le trajet se trace, puis le plan reste entièrement visible. Au bout de 4 secondes, l’avatar pointe à gauche et la flèche apparaît de ce côté. Elle disparaît automatiquement 3 secondes après son apparition, même si la consigne vocale est encore en cours. Le fondu occupe les 240 dernières millisecondes, sauf en mode de réduction des animations. Une nouvelle consigne réinitialise le délai et le fondu. Le film montre ensuite le virage et l’arrivée pendant 12 secondes. Le passager peut ainsi voir la séquence entière en une vingtaine de secondes. Pour vérifier la droite, choisir **Toilettes**.

## Pendant le guidage

Sur grand écran, le guidage occupe environ les trois quarts de la largeur. Sur téléphone, le plan passe en pleine largeur. Le même avatar suit le trajet et reste présent dans les fenêtres de choix. Une fois la flèche de départ passée, l’étape courante est mise en évidence avec son numéro, une direction et un repère. Pendant le tracé, la flèche, le film et la visite 3D en lecture, les paroles ne sont pas traitées. La borne attend la fin de la consigne ou une pause volontaire avant de reprendre l’écoute. Les commandes tactiles restent prioritaires, notamment pour demander de l’aide.

Dans **Vidéo** et **Visite 3D**, NourIA marche dans le couloir, se dirige vers le côté indiqué, reprend la ligne droite puis se retourne et salue pendant les deux dernières secondes. L’arrivée à une porte s’accompagne d’un souhait de bon voyage. La salle de prière reçoit « Taqabbal Allah ». Ces messages restent visibles si le son est coupé ou si le micro est en train d’écouter.

La vidéo de démonstration et la visite 3D utilisent la même chronologie. Les pas, les flèches et les consignes suivent les pauses, la reprise et les sauts dans le film. Sur les 48 parcours de simulation, l’interface redessine la galerie 3D et le guide dans la partie centrale de la vidéo. La vue 3D prend toute la hauteur disponible, avec les commandes posées sur l’image. **Agrandir** masque l’en-tête et le résumé, **Échap** ou **Réduire** les rétablit. La chronologie vient du MP4 d’origine. Avec la réduction des animations, le guide change de pose selon la direction sans cycle de marche. Si le chargement de l’avatar échoue, le film et ses panneaux restent utilisables.

Les **chevrons rouges au sol** suivent le trajet dans les deux vues. Un contour blanc et une ombre les détachent du sol. Ils sont indépendants de la grande flèche verte de départ. Les [vues inspirées de Casablanca](references-3d/cmn/README.md) habillent les boutiques, les baies et les arrivées. Les panneaux sont composés dans la langue du passager à partir de la destination et du sens du trajet. L’image de la zone bagages reste une référence sans destination associée dans le graphe.

La borne charge les images nécessaires à l’étape depuis son propre serveur. En cas d’échec, le décor est simplifié et les flèches restent visibles. Pour contrôler ce comportement, bloquer `/tour/cmn/*.webp` dans le navigateur puis recharger la page et ouvrir une visite.

Le café et les panneaux décrivent la maquette. Pour un film fourni par l’exploitant, seuls ses propres repères sont fiables. Il faudra valider des horodatages et des points de repère sur site avant de synchroniser des annonces avec ce film.

## Temps d’affichage

La durée de présentation dépend du nombre de tronçons. Les temps en minutes dans le plan indiquent la marche et les pauses de la maquette. La durée en secondes dans l’onglet **Vidéo** indique seulement le film.

| Itinéraire fictif | Tronçons | Plan avant le geste, hors urgence | Film |
| --- | ---: | ---: | ---: |
| B01 vers la salle de prière | 1 | 4 s | 12 s |
| B01 vers la zone 1 | 2 | 4,6 s | 17 s |
| B01 vers la gare par le passage Est | 3 | 5,2 s | 22 s |
| B01 vers A03 par le centre | 4 | 5,8 s | 27 s |
| B01 vers A03 par l’Est et le café | 6 | 7 s | 37 s |

Le tracé terminé reste visible pendant 1,5 s. En cas de départ prioritaire, la séquence du plan dure 1,8 s, dont 0,7 s avec le tracé complet. La [visite 3D](../apps/tour/tour.js) et les 48 films utilisent la même répartition du temps. Chaque virage reçoit une seconde de plus qu’une ligne droite à l’intérieur d’un parcours. La caméra ralentit dans les courbes et consacre les deux dernières secondes au panneau d’arrivée.

## Interagir sans attendre

- Toucher la flèche ou appuyer sur Échap pour passer directement à la suite.
- Utiliser le bouton circulaire **Revoir** à côté de la première instruction pour répéter le geste et la consigne. La voix doit être active sur la borne.
- Pendant le tracé, sélectionner le plan, la vidéo ou la visite 3D pour arrêter la séquence automatique. L’alerte opérateur et la fin de session doivent faire disparaître immédiatement le guidage.
- Sélectionner **Pause** pour garder un repère à l’écran, **Lire** pour continuer ou **Revoir** à la fin du film. Dans **Visite 3D**, choisir **Précédent** ou **Suivant** pour examiner un tronçon.
- Une actualisation interrompt la vidéo pendant la vérification du parcours. Si le chemin, le sens de départ, le niveau d’urgence, le conseil et le film restent identiques, le lecteur reprend à la même position et respecte la pause. Un changement de porte ou de chemin retire l’ancien guidage. La fin de session et la validité des données de vol restent prioritaires.
- Après **Revoir**, la flèche se ferme également au bout de 3 secondes. L’annonce en cours peut se terminer pendant le film. Si la synthèse vocale ne répond plus, le trajet se poursuit à l’écran.
- Avec la réduction des animations du système, le plan complet est affiché sans lecture automatique. La flèche reste disponible sur demande et apparaît sans pulsation. L’écriture arabe conserve le côté physique du geste.

## Régler l’orientation

Mesurer l’orientation du **passager face à l’écran** sur le plan de référence de chaque borne. La valeur indique l’angle horaire par rapport à l’axe tout droit du plan. Seul le départ dépend de cette orientation. Les virages suivants sont relatifs à la marche du passager.

| Orientation face à la borne | Départ indiqué pour un tronçon initialement tout droit |
| --- | --- |
| 0° | Tout droit |
| 90° | À gauche |
| 180° | Demi-tour |
| 270° | À droite |

À 0°, la vidéo de simulation peut être utilisée si le trajet exact correspond au catalogue. Les panneaux filmés indiquent déjà le sens du départ. Les films sont donc écartés quand l’orientation change. Le plan schématique reste disponible. Pour un autre site, mesurer la position réelle de chaque borne, vérifier le premier virage dans les deux sens avec un agent et valider tous les itinéraires accessibles sur place. **Les données et plans fournis ici sont fictifs.**

Dans **Parcours passager → Flèche de départ**, choisir **Automatique · 3 s** ou **Sur demande**. En mode manuel, utiliser **Revoir**. Les anciens profils à 0 restent en mode manuel. Les valeurs de 1 à 12 secondes deviennent 3 secondes au chargement. La taille de référence est 100 %, ajustable de 60 % à 125 % dans la limite de l’espace disponible.

## Recette locale

Installer les dépendances de test du dépôt et un Chromium compatible H.264, puis lancer depuis la racine du projet avec le chemin du navigateur choisi.

```sh
RIHLA_BROWSER=/usr/bin/chromium python tests/browser_directions.py
```

La [recette Chromium](../tests/browser_directions.py) démarre sa propre simulation sur un port local temporaire. Elle vérifie les chevrons rouges des deux vues, les orientations, le déroulement plan, flèche et film, la réécoute, la disposition arabe en portrait, la réduction du mouvement, la fermeture en 3 secondes avec une synthèse bloquée ou une annonce lente, la reprise après actualisation, un détour et l’annulation en cours de trajet.

Le [test des poses](../tests/test_walker.py) contrôle les 160 poses transparentes et le côté indiqué sur chaque image des 48 films. Pour recalculer les poses après une évolution du modèle 3D, exécuter les commandes suivantes avec Chromium et Node.js 24 disponibles.

```sh
RIHLA_BROWSER=/usr/bin/chromium python tools/guidage/build_walker.py
python -B -m unittest discover -s tests -p 'test_walker.py'
```

Les seuils de rotation et la position du guide sont ajustés aux couloirs fictifs. Une modification des angles de caméra, du balisage ou du cadrage impose un nouveau contrôle visuel des virages.
