# Mission Codex • RIHLA Live

## Résultat attendu

Un voyageur arrive devant la borne de Casablanca. Rihla le salue avec la main sur le cœur. Elle écoute, lui répond et affiche le même itinéraire que la carte. Si la parole s’interrompt ou si le voyageur choisit un autre vol, la réponse précédente cesse. Le plan doit rester lisible en permanence.

Ouvrir d’abord l’écran actuel et le studio. Comparer avec references/RIHLA_Demo_0.3.mp4. L’application modifiable dans ce dossier est le Sprint 0 augmenté d’un panneau d’avatar. Si le véritable dépôt de la démo 0.3 ou une version plus récente est fourni, en faire la cible et porter les ajouts de façon isolée. Ne pas confondre un film avec le code de l’application. Vérifier les tests existants avant toute modification.

## Lot 1 • Accueil animé et retour fiable au guidage

1. Démarrer la borne, reproduire le scénario RX101 et relever le comportement initial. Le contrôleur apps/kiosk/app.js valide la réponse de POST /v1/route avant de publier l’événement DOM rihla:avatar. Les états actuels sont idle, pending, guide et error. Le détail de guide contient gate, minutes et advice. Le lecteur apps/kiosk/avatar.js sait déjà interrompre l’accueil et revenir à une pose.
2. Isoler la présentation dans un pilote d’avatar remplaçable. Définir les opérations accueillir, écouter, répondre, interrompre et réinitialiser. Chaque demande porte un identifiant local éphémère et une limite de validité. Ajouter un test où deux réponses arrivent dans le désordre. Une réinitialisation, un changement de vol ou une expiration annule les tâches et le son en cours.
3. Ajouter un scénario d’accueil réellement animé. Utiliser la pose 01 comme référence de visage et la pose 02 comme cible du geste. Garder la caméra fixe, les cheveux et la broderie stables. Préparer un mouvement du corps distinct du rendu facial. Un rendu de portrait seul ne déplace pas les bras. Garder les gestes discrets, une légère respiration et des clignements irréguliers. Éviter les déformations par simple étirement des photos. Ne pas présenter leur défilement comme une animation naturelle.
4. Utiliser un clip autorisé ou l’adaptateur de rendu du README si la voix et les modèles sont disponibles. Pour la parole, synchroniser les lèvres à l’audio complet. Les photos 05 et 06 servent de repères seulement. En l’absence de voix ou de GPU, terminer le lecteur, les tests d’interruption et les essais de secours. Indiquer les prérequis manquants et les commandes exactes de reprise. Conserver l’accueil en photo tant que le clip n’a pas été validé.
5. Prendre en charge les sous-titres, la mise en sourdine, le mode mouvement réduit et les restrictions de lecture automatique. Rendre l’arrêt accessible au clavier. Tester sur une borne verticale et un écran de bureau. Fournir une capture du parcours et un bilan reproductible.

## Lot 2 • Dialogue et gestes contextualisés

- Gérer les états attente, présence, accueil, écoute, recherche, parole, fin et erreur. Pour l’essai de présence, utiliser une minuterie continue de quatre secondes, annulée dès le départ de la personne. Ne saluer qu’une fois par présence. Distinguer les scénarios vidéo historiques de ce nouveau délai. Ajouter un bouton pour interrompre la simulation. Un capteur réel reste facultatif et doit être activé explicitement.
- Débuter par la sélection tactile et une question de démonstration sur la porte d’un vol. La réponse est construite uniquement à partir des données validées. Si le statut ou la porte est incertain, proposer une vérification humaine. Prévoir le français, la darija, l’arabe et l’anglais, puis l’amazigh et l’espagnol. Faire relire les textes et contrôler les numéros de porte à l’écoute.
- Concevoir des entrées distinctes pour une voix autorisée, le texte transcrit et la diffusion vidéo. Traiter une interruption de la parole par l’utilisateur. Ne pas relancer une inférence vidéo complète à chaque image. Mesurer le premier son, la première image et le décalage entre les deux.
- Préparer les séquences à partir de avatar/Sequences.txt. La gauche de l’écran est la gauche du voyageur. Pour un itinéraire, ne déclencher les poses 12 et 13 que sur une manœuvre explicite et validée pour cette borne et son orientation. Le tableau maneuver_ids est actuellement vide. La position d’une porte sur le plan ne suffit pas pour choisir un geste.
- Les poses 14 à 16 illustrent un billet. Une acquisition, une lecture et une confirmation par le voyageur sont des opérations séparées. Utiliser les exemples synthétiques du projet. Le choix du vol doit rester possible sans billet.
- Garder le lever et la marche 17 à 20 dans un plan en pied distinct. Recaler le décor entre 19 et 20. Pour les tests de dialogue, rester cadré à la taille.

## Lot 3 • Deux PC et mesures

Conserver le mode entièrement local. Pour une expérience à deux PC, héberger l’interface et la session sur le premier. Exécuter le rendu vidéo sur le second, sur un réseau privé avec authentification et transport protégé. Séparer le service de rendu du serveur de guidage. Ne transmettre au moteur que les données indispensables. Prévoir un retour à la photo si le réseau se coupe. Documenter les modèles, leurs versions, le GPU, la mémoire utilisée, les délais médians et au 95e centile sur 20 essais, et la cadence vidéo obtenue. Ne promettre aucune performance avant mesure.

## Recette de livraison

| Scénario fictif | Résultat attendu |
| --- | --- |
| Présence interrompue à 3 secondes | Aucun salut |
| Présence stable 4 secondes | Un seul accueil, arrêt possible |
| Séoul RX101 | A03 en 30 min, 48 min si pause choisie |
| RX101 et affluence | A03 en 36 min, sans annonce de direction non validée |
| Paris RX102 | A01 en 29 min et recommandation de rejoindre la porte sans pause |
| Dakar RX103 | B04, même durée sur le plan et dans la réponse |
| Fin de session ou réponse tardive | Aucune ancienne porte visible ou audible |
| Clip absent, GPU déconnecté ou permission refusée | Interface tactile et messages disponibles |
| Décision invalide | Aucune porte inventée, invitation à consulter un agent |

Remettre le code, les commandes d’installation, les tests, les captures, et un tableau des fonctionnalités réellement validées. Préciser les restes à faire pour le mode temps réel. Ne pas limiter la livraison à un plan.
