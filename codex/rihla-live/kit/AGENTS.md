# RIHLA — instructions de travail

Lire MISSION_CODEX.md et README.md. Le livrable visé est une intégration testable à la borne. Travailler sur le dépôt existant et conserver les changements locaux. Si un dépôt plus récent est présent, vérifier son architecture avant de porter les modules. Ne pas remplacer ses fonctionnalités par le Sprint 0.

- La décision de trajet et la validité viennent de l’API de l’application. Utiliser la même décision pour la carte, le texte, la voix et le geste. Écarter les résultats périmés même si la génération audio ou vidéo se termine plus tard.
- Préserver le parcours tactile et les textes accessibles en cas d’échec du modèle, du GPU ou des capteurs. Ne pas inventer de direction. Présenter les tests comme des simulations.
- Traiter avatar/PNG comme des originaux immuables. Placer les dérivés ailleurs. Le fond est déjà intégré aux photos. Ne jamais inverser horizontalement les gestes ou la broderie.
- Garder les secrets, les voix brutes et les données de test privées hors des répertoires servis et de Git. Par défaut travailler sur les scénarios fictifs. Pour les tests de présence préférer un signal temporaire à toute identification. Ne pas envoyer de données à un service tiers ni engager de coût sans autorisation.
- Utiliser Python 3.12, Node et FFmpeg pour le banc actuel. Lancer python -B tools/check.py puis la recette navigateur si disponible. Ajouter les tests des changements et tenir docs/VALIDATION.md à jour. Distinguer les résultats simulés des rendus et mesures réels.
