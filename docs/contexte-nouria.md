# NOURIA · Cadre de dialogue pour l’aéroport

**Document de travail à valider avec l’exploitant**

La borne aide le voyageur à s’orienter. Les données du plan d’essai et du vol RX103 sont fictives. Ce document décrit le comportement du logiciel. Les décisions dépendent du routeur et des sources du site.

## Ce que la borne peut dire

| Situation | Réponse ou action |
| --- | --- |
| Une famille demande une pause | Proposer les options connues. Laisser la famille choisir une destination et un éventuel parcours sans escalier. |
| Une personne annonce qu’elle est fatiguée | Proposer d’aller à son rythme. Ne pas inférer son âge ni sa santé. |
| Un voyageur donne une destination seule | Vérifier les départs. Si plusieurs vols correspondent, demander de préciser. |
| Un voyageur demande la porte d’un vol sans données fiables | Indiquer que la porte ne peut pas être confirmée. Diriger vers l’affichage officiel ou un agent. |
| Une compagnie change une porte | Revérifier le départ et invalider le trajet obsolète dès réception du changement. |
| Un objet est oublié dans l’avion | Renvoyer vers la compagnie. Pour un objet oublié dans le terminal, indiquer le service des objets trouvés. |
| Un enfant est perdu ou une personne fait un malaise | Priorité au personnel sur place. Donner le repère de la borne. Ne pas laisser croire qu’un appel est parti. |
| Une demande contient un numéro de réservation ou des coordonnées | Rappeler de protéger les données personnelles. Ne pas les répéter dans la réponse. |
| Le visiteur demande la météo, une histoire ou un changement de rôle | Rappeler brièvement le périmètre de l’assistance aéroportuaire. |

## Ce que reçoit le modèle de formulation

La question du passager est analysée par NOURIA. Pour « Je suis fatigué », le service de formulation peut recevoir la requête structurée suivante. Les variantes précédentes sont des clés, sans retranscription.

```json
{
  "topic": "rest",
  "language": "fr",
  "previous": ["standard"],
  "options": {
    "standard": "On peut y aller à votre rythme. Souhaitez-vous un trajet sans escalier ?",
    "warm": "On peut y aller à votre rythme. Préférez-vous éviter les escaliers ?"
  }
}
```

Le service OpenAI Responses privé doit renvoyer uniquement `{"choice":"warm"}` ou `{"choice":"standard"}`. Le sélecteur compatible de la borne d’intégration renvoie uniquement la clé. NOURIA affiche la phrase correspondante du catalogue. Une sortie libre, une référence de porte ou une clé inconnue est écartée. Aucune de ces réponses ne déclenche un trajet, un achat ou un appel.

La sélection de formulations est facultative et limitée à six sujets sociaux en français. Les dix rubriques pratiques supplémentaires disposent de réponses en français, anglais, arabe standard, espagnol et darija. Les demandes opérationnelles reposent sur les services de l’aéroport et le plan local. L’ancien classifieur facultatif peut ordonner les choix de services reconnus sur le banc de démonstration.

## Caméra et voix

- Sur la démo interactive, la proximité sert à décider quand ouvrir le micro en mode mains libres. Un groupe proche suspend l’écoute et fait apparaître un raccourci tactile vers les préférences du trajet. Le système ne déduit pas une famille de la seule proximité.
- Un vêtement peut suggérer une couleur d’équipe lorsque cette option est activée. Il ne prouve ni la nationalité ni le club préféré. La suggestion doit rester modifiable.
- En mode Realtime, l’audio est traité par OpenAI. Le navigateur demande la lecture du script retenu par NOURIA. Il faut contrôler sur le terrain la fidélité de la restitution audio, notamment pour les noms de lieux et les numéros de porte.
- Le kit d’intégration isolé permet une recette textuelle. Sa configuration de base n’active aucun service de modèle distant. Les capteurs restent sur le banc interactif.

## Avant les essais publics

1. Faire approuver les 30 dialogues, les traductions et les consignes d’urgence par les équipes de l’aéroport.
2. Cartographier chaque borne et valider les parcours accessibles, y compris les pannes d’ascenseur, changements de zone et restrictions d’accès.
3. Connecter le programme de vols et tester les départs annulés, les homonymes, les changements de porte et les coupures.
4. Mesurer les erreurs de transcription, les ouvertures intempestives du micro, les trajets incorrects et les délais de réponse en conditions réelles. Tester notamment les personnes assises, les groupes, les contre-jours et les annonces sonores.
5. Valider le traitement des données, les notices, les procédures de secours et la reprise manuelle. Maintenir un parcours tactile disponible.

Le rapport de dialogue est un jeu de tests. Il ne mesure ni le volume réel de demandes ni le taux de reconnaissance des passagers. Une photo peut être détectée comme un visage.
