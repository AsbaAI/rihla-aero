# Adapter NourIA à une autre infrastructure

[Guide d’installation](README.md) · [Plan de référence](plan.md) · [Décision d’architecture](modeles/decision.md)

Commencer par un parcours qui fonctionne sans identité, sans billet et sans modèle distant. Exemple minimal réutilisable dans le kit plan, « Comment rejoindre l’accueil sans escalier ? ». Le service `poi.help` existe déjà. Relever le chemin, adapter les noms dans les cinq langues et refuser tout segment interdit. Les extensions métier ci-dessous demandent une nouvelle version du logiciel.

| Contexte | Première question à tester | Source à contractualiser | Refus ou relais indispensable |
|---|---|---|---|
| Aéroport | Où est la porte de mon départ ? | Départs, contrôles et plan validés | Départ ambigu, porte modifiée, passage après sûreté |
| Gare | Mon train a changé de voie, où aller ? | Exploitant ferroviaire, voie, horaire et accès | Voie non confirmée, quai fermé, traversée interdite |
| Stade | Comment rejoindre mon bloc en fauteuil ? | Billetterie de test, périmètres et fermetures | Tribunes séparées, contre-flux, évacuation sous contrôle humain |
| Hôpital | Où se trouve l’accueil des consultations ? | Annuaire public approuvé | Zone de soins, urgence, question médicale ou demande sur un patient |
| Centre commercial | Où est la pharmacie ouverte la plus proche ? | Annuaire, horaires et circulation accessible | Horaires incertains, offre non validée, absence de trajet accessible |

## Ce qui peut changer par configuration

- **Dans le kit plan** · positions et orientations des bornes, géométrie d’un niveau, liaisons ouvertes, temps, noms et langues des six services admis. Utiliser le [registre des tronçons](modeles/liaisons.csv) et le [gabarit complet](../../deploy/site-exemple.json). Conserver le nom de champ `airport` et les contraintes du validateur pour une expérience interne. Les libellés aéroportuaires restants devront être adaptés dans le code.
- **Dans le multimédia** · régler le poste et qualifier les capteurs. Les films, les flèches et les repères correspondent au terminal fictif. Un changement de nom ou la copie de `site.json` ne remplace ni la géométrie ni les médias.

## Ce qui exige du développement

| Chantier | Point de départ | Critère d’acceptation |
|---|---|---|
| Vocabulaire et garde-fous | [Routeur](../../services/agents/router.py), [périmètre](../../services/agents/scope.py), [FAQ](../../services/agents/airport_faq.py), [catalogue](../../services/agents/catalog.py) | Associer chaque demande à une décision autorisée. En cas d’ambiguïté poser une question, en cas de risque proposer un agent |
| Données et fraîcheur | [Connecteur des départs](../../services/agents/feed.py) comme exemple, contrat métier distinct | Source, identifiant stable, statut, horodatage, expiration et perte de liaison testés. Ne pas assimiler un train ou un billet de match à un vol |
| Géométrie et restrictions | [Calcul de chemin](../../services/core/app.py), [navigation multimédia](../../services/terminal/navigation.py), [kit de site](plan.md) | Introduire les nouveaux types de lieux dans le schéma, l’API et l’interface. Filtrer niveaux, zones et droits avant calcul. En absence de chemin autorisé, proposer le relais |
| Expérience | [Terminal multimédia](../../apps/terminal/), [guidage](../guidage-v2.md) et [signes](../signes.md) | Refaire pictogrammes, annonces, films, cartes, consentement et QR. Vérifier la cohérence entre repères physiques et voix. Faire valider chaque vocabulaire signé |
| Recette | [Questions existantes](../contexte-nouria.md), [générateur de rapport](../../tools/airport_report.py), [tests](../../tests/) | Créer un jeu de questions propre au secteur, y compris formulations imprécises, refus et interruptions. Tester les cinq langues et chaque voie d’accès |

## Exemple de transposition au stade

**Parcours à développer** · une personne arrive à l’entrée nord, demande le bloc 112 et choisit un itinéraire sans marche. La borne confirme la tribune, consulte la sectorisation de l’événement et affiche le chemin vers l’entrée autorisée. En cas de fermeture, elle retire le plan et indique le point d’information validé. Elle ne confirme jamais l’admission ou l’envoi de secours sans retour du système compétent.

1. Copier le [canevas des intentions](modeles/intentions.csv). Remplacer chaque expression et réponse avec le métier. Distinguer « rejoindre la sortie » et « évacuer ». L’ordre de sécurité du stade prime sur tout guidage de confort.
2. Séparer les données publiques (nom du bloc, accès ouvert, repère) et les données de contrôle (validité du ticket et sectorisation). N’exposer au moteur que l’autorisation minimale nécessaire. La couleur d’un maillot ne détermine aucun droit.
3. Créer un contrat versionné pour l’événement, la tribune, le bloc, l’accès autorisé et l’échéance. Définir qui peut fermer un chemin. Au changement d’événement, invalider tous les trajets antérieurs et désactiver les offres commerciales en situation dégradée.
4. En attendant ce contrat, tester sur le kit uniquement la circulation vers les points pris en charge avec `flights=false`. Ne pas présenter « bloc 112 » comme une capacité disponible.
5. Tester une entrée opposée, une panne d’ascenseur, un ticket ambigu, une foule à contre-sens et un changement d’accès pendant le guidage. Faire marcher le trajet par la sûreté et un référent accessibilité avant de signer la [qualification](qualification.md).

Les fichiers CSV sont des documents de travail. Le seul gabarit d’implantation directement lu par le kit est le JSON validé. Toute nouvelle intégration doit conserver son propre jeu de tests et son guide de retour arrière.
