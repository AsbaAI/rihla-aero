# Départ guidé sur une borne Rihla

Sur la borne de démonstration B01, choisir **Services**, puis **Salle de prière**. Le parcours se trace de la borne à destination. Après trois secondes, la flèche apparaît à gauche et Rihla pointe du même côté. Le premier tronçon reste lisible sous la flèche. Elle pulse doucement pendant trois secondes, puis le film du trajet commence s’il existe. Pour vérifier la droite, choisir **Toilettes**.

## Interagir sans attendre

- Toucher la flèche ou appuyer sur Échap pour passer directement à la suite.
- Utiliser le bouton circulaire **Revoir** à côté de la première instruction pour répéter le geste et la consigne. La voix doit être active sur la borne.
- Pendant le tracé, sélectionner le plan, la vidéo ou la visite 3D pour arrêter la séquence automatique. L’alerte opérateur et la fin de session doivent faire disparaître immédiatement le guidage.
- Si le départ est urgent, le tracé dure 900 ms. La séquence laisse finir une annonce vocale en cours. La réécoute demandée par le voyageur reste prioritaire.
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

La durée de la flèche peut être réglée de 0 à 6 secondes. La valeur 0 désactive l’apparition automatique. La taille de référence est 100 %, ajustable de 60 % à 125 % dans la limite de l’espace disponible.

## Recette locale

Installer les dépendances de test du dépôt et un Chromium compatible H.264, puis lancer depuis la racine du projet avec le chemin du navigateur choisi.

```sh
RIHLA_BROWSER=/usr/bin/chromium python tests/browser_directions.py
```

La [recette Chromium](../tests/browser_directions.py) démarre sa propre simulation sur un port local temporaire. Elle vérifie les orientations, le déroulement plan, flèche et film, la réécoute, la disposition arabe en portrait, la réduction du mouvement et l’annulation en cours de trajet.
