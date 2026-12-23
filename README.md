# RIHLA Aéro

Banc local d’orientation dans un aéroport fictif. Développement initial sur données synthétiques uniquement. La spécification de départ et le carnet de développement se trouvent dans [docs/conception](docs/conception/). Les décisions réelles et les données d’aéroport restent hors de ce dépôt.

## Principes de développement

- Conserver les images sur la borne et distinguer zone, session, vol et itinéraire.
- Une seule décision de trajet pour le plan et le texte. En l’absence de manœuvres validées, ne pas générer d’instruction 3D.
- Préserver la saisie tactile sans connexion à un modèle. Refuser les anciens résultats lors de la fin du parcours.
- Mesurer coût, délai et qualité ensemble avec des échantillons reproductibles. Exclure toute donnée personnelle du dépôt et des journaux.

