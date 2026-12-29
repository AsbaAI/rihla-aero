# Qualification et préparation à la mise en service

[Retour](README.md) · [Recette à compléter](modeles/recette.csv) · [Procès-verbal de livraison](modeles/livraison.md)

![Un lot figé passe en recette isolée. La validation terrain autorise un seul poste supervisé. Un échec bloque le lot ou impose la restauration. Le bilan ne déclenche aucune ouverture automatique.](schemas/livraison.svg)

[Source du schéma de livraison](schemas/livraison.dot). La validation actuelle se limite aux simulations. Conserver cette mention sur tous les écrans et en démonstration.

## Avant la recette

| Responsable | Preuve à fournir |
|---|---|
| Exploitant et sûreté | Plan signé, sens de circulation, changements temporaires, limites d’accès, personnel de relais, arrêt d’urgence physique et message de fermeture |
| Équipe informatique | Inventaire, durcissement OS et navigateur, certificats, réseau, horloge et blocage des sorties non autorisées. Lot vérifié, droits et retour arrière testé |
| Protection des données | Finalités, base légale, information accessible, minimisation, durées, demandes des personnes, contrats et transferts. Faire examiner les obligations locales, au Maroc notamment la loi 09-08 et les formalités CNDP applicables |
| Métier et accessibilité | Vocabulaire et traductions relus, trajet à mobilité réduite testé, bouton d’aide atteignable, parcours autonome sans micro, caméra, son ni smartphone |
| Produit et qualité | Cas nominaux et refus, jeux de test fictifs, objectifs mesurables, mesures de référence, licences logicielles, modèles, voix et droits de diffusion des images |

Ne pas identifier les personnes par reconnaissance faciale. Ne pas prendre de décision d’accès d’après l’apparence, les vêtements ou une estimation d’âge. Toute préférence d’accessibilité doit pouvoir être choisie et corrigée. Vérifier la nécessité d’une analyse d’impact avant toute collecte. Aucun essai public avec des passants non informés.

## Exécuter la recette

1. Copier les [modèles](modeles/) dans l’espace privé de recette et renseigner l’identifiant de lot. Dupliquer les cas pour chaque poste, orientation, technologie de navigateur et langue, y compris les écrans de droite à gauche. Documenter les exclusions par profil.
2. Exécuter les [tests techniques](verification.md). Vérifier que l’interface et le contrat HTTP correspondent à la même révision. Refuser toute confusion entre les jeux fictifs, le kit plan et un flux externe.
3. Parcourir chaque chemin physiquement. Relever les erreurs de flèche, le temps réel, les changements de niveau, la faisabilité en fauteuil et la lisibilité. Simuler une fermeture, un changement de porte, un réseau perdu et un retour de courant.
4. Si des capteurs sont autorisés, tester au calme, avec annonces, foule et interlocuteurs latéraux. Contrôler que la parole de l’assistante ne se réinjecte pas dans l’entrée, que les signes coupent le micro et que la fin de session efface la demande. Vérifier les permissions sur les appareils réels. Utiliser uniquement des testeurs volontaires et des billets factices.
5. Mesurer séparément début de parole → premier texte, fin de parole → décision, décision → première instruction et rendu de la carte. Pour chaque lot, conserver taille d’échantillon, p50, p95, part des intentions correctes, part des actions erronées, nombre de faux départs par heure de silence et usage du repli tactile. Ne pas garder les phrases ni les médias individuels.
6. Simuler une mise à jour défectueuse. Chronométrer la [restauration](exploitation.md), faire signer le relevé par l’exploitant et inscrire les anomalies dans le suivi privé.

## Règles de décision

**Blocage immédiat** en présence d’une direction dangereuse, d’une porte périmée qui reste proposée, d’un passage interdit, d’une fausse confirmation d’appel, d’une reprise du mauvais usager, d’un capteur actif sans autorisation ou d’une exposition de données. Le test manquant d’une exigence critique bloque aussi la décision. Les seuils de performance sont convenus par site avant les mesures.

**Recette supervisée** autorisée seulement dans le périmètre signé, sur un poste identifié, avec personnel disponible et repli éprouvé. Toute dérogation doit être limitée dans le temps, justifiée, attribuée et sans risque critique. L’extension à d’autres bornes nécessite une nouvelle décision.

**Avant un service public**, il reste à livrer et qualifier un produit unifié si le site exige simultanément un plan réel, les capteurs, le dialogue distant et les départs. Prévoir la gestion des fermetures et des niveaux, les intégrations métier authentifiées, une assistance humaine vérifiable, les accès administrateurs par rôle, l’audit des changements, la supervision et la reprise aux objectifs du site. Obtenir les accords sécurité, accessibilité, données et exploitation. Un simple changement d’étiquette `simulation` est exclu.
