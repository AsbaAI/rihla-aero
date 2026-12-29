# Déployer NourIA en recette

**Décision actuelle · recette isolée avec données fictives. Ouverture au public bloquée.** Deux logiciels sont disponibles. Le choix dépend du risque à évaluer en premier. Un plan saisi à partir d’un relevé terrain et un flux de test ne constituent pas une autorisation de guider le public.

| Besoin | Logiciel à lancer | Ce que l’on peut vérifier | Limite déterminante |
|---|---|---|---|
| Valider le plan, les sens de circulation et les trajets accessibles | [Kit plan](plan.md), port 8770 | Site JSON, saisie tactile, départs optionnels en lecture seule | Branche séparée, un niveau, sans capteurs |
| Tester le micro, la caméra, les signes et les indications animées sur site | [Borne multimédia](sur-site.md), port 8765 | Whisper, traitement visuel, parcours simulé | Plan imposé par le jeu de démonstration, aucun départ externe |
| Garder le calcul local avec des dépendances distantes | [Kit plan hybride](hybride.md) | Départs et choix d’une formule de politesse, chacun facultatif | Ni audio distant ni conversation libre |
| Tester le dialogue vocal GPT Live | [Render privé](../hebergement-render.md) | WebRTC, caméra et connexion protégée | Internet, autorisations, clé et quota. Données fictives |
| Tester console, alertes et scénarios | [Laboratoire](../exploitation.md) sur poste isolé | `python start.py`, console locale, trois origines | Aucune commande réelle du site |
| Partager une présentation sans capteurs | [Render public](../../render.yaml) | Consultation de la démo | Aucune donnée personnelle |

## Parcours de livraison

1. **Responsable du site** · remplir la [fiche site](modeles/site.md), désigner un responsable de sécurité et choisir un seul profil par poste. Pour une gare, un stade, un hôpital ou un centre commercial, commencer par [adapter le produit](adapter.md).
2. **Architecture et protection des données** · relire les [schémas et flux](architecture.md), qualifier chaque sortie réseau et consigner le choix dans la [fiche de décision](modeles/decision.md).
3. **Intégration** · prendre les [gabarits techniques](../../deploy/), suivre [l’installation Linux commune](sur-site.md) et la préparation spécifique au profil. Conserver un lot de retour complet. Les deux unités utilisent le même chemin `current` sur **des machines distinctes**.
4. **Recette** · reproduire les [vérifications logicielles](verification.md), puis [tester sur site](qualification.md) en copiant la [matrice CSV](modeles/recette.csv). Documenter les résultats dans un espace privé.
5. **Exploitation** · faire un exercice de panne et de [retour arrière](exploitation.md), remplir le [procès-verbal de livraison](modeles/livraison.md) et préparer la [fiche incident](modeles/incident.md).

## Versions à ne pas mélanger

Le multimédia utilise `services.main:app` de ce dépôt, base examinée [49fcee2](https://github.com/AsbaAI/rihla-aero/tree/49fcee2682bc60e6ed638ef2cd5563a0dfa414b5). Pour inclure les nouveaux gabarits, déployer **le commit contenant ce dossier** et noter son SHA. Le kit plan utilise `services.integration` de la [révision 8b8183f](https://github.com/AsbaAI/rihla-aero/tree/8b8183faa8fe2aeb1c458a156c63a7222bdf2ddc) avec son propre paquet. La branche multimédia ne contient pas ce module. Modifier uniquement `NOURIA_MODE` ne change pas de logiciel.

[Documentation complète](../README.md) · [Démarrage du projet](../../README.md) · [Adaptation sectorielle](adapter.md#exemple-de-transposition-au-stade)
