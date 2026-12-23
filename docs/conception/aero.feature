# language: fr
# Spécifications proposées. Les liaisons d'automatisation restent à développer.
Fonctionnalité: Guidage de la borne aéroportuaire en simulation
  Contexte:
    Étant donné le jeu "aero-demo-v1" à 15 h à la borne B01
    Et une réserve de 20 minutes et aucun vol choisi par défaut

  Scénario: R01 - Pause explicite
    Quand le voyageur choisit RX101 après l’accueil du clip 01
    Alors la porte A03 est à 30 minutes et la marge vaut 55 minutes
    Quand il ajoute la pause de dix minutes
    Alors l’arrivée passe à 15 h 48 et la marge à 37 minutes

  Scénario: R02 - Branche optionnelle fermée
    Étant donné que la liaison cafe_in est fermée
    Quand le visiteur choisit RX101
    Alors le trajet central de 30 minutes reste disponible sans proposition de café

  Scénario: R03 - Seul le chemin retenu est annoncé
    Étant donné une pénalité fictive de 3 minutes sur central_in
    Quand le visiteur demande le trajet direct vers A03
    Alors le trajet central de 33 minutes apparaît sur le plan
    Et aucune consigne ne dirige vers le couloir est

  Scénario: R04 - Billet confirmé et choix manuel équivalents
    Quand le clip 02 produit deux lectures distinctes de RX102
    Alors une confirmation sans porte est demandée
    Quand le visiteur confirme le candidat actif
    Alors le trajet direct A01 prend 29 minutes avec 7 minutes avant embarquement
    Et la marge nette vaut moins 13 minutes et aucune pause n’est offerte
    Et une nouvelle session avec sélection manuelle de RX102 produit le même trajet

  Scénario: R05 - Réaffectation pendant la confirmation
    Étant donné un candidat RX102 en attente
    Quand la révision suivante déplace ce vol vers B04
    Et que la personne confirme RX102
    Alors seule B04 figure dans la réponse, le plan et les instructions

  Scénario: R06 - Vol non exploitable
    Étant donné un trajet précédemment valide
    Quand le vol est annulé ou que son état est périmé
    Alors la décision BLOCK retire la porte, le plan actif, la pause et la 3D
    Et l’interface oriente vers un relais humain

  Scénario: R07 - Lecture inconnue ou ignorée
    Quand le code RX888 est présenté puis ignoré
    Alors le système demande une sélection manuelle sans afficher de vol ni de porte

  Scénario: R08 - Deux voyageurs sur un flux
    Étant donné le clip 02 confirmé puis un départ confirmé
    Quand le clip 01 commence sur le même flux
    Alors la nouvelle session ne contient ni RX102 ni l’ancien candidat ni son trajet

  Scénario: R09 - Résultat tardif
    Étant donné la fin de la session A et une session B active
    Quand une lecture du billet de A arrive pendant la session B
    Alors elle est ignorée et aucune proposition ne change dans B

  Scénario: R10 - Cadrage non pris en charge
    Quand la source de couloir reçoit le clip 03 recadré au carré ou en portrait sans calibration
    Alors aucune présence individuelle ni demande de trajet n’est produite
    Et le système signale un cadrage incompatible

  Scénario: R11 - Référence et trames insuffisantes
    Quand le premier plan est occupé au démarrage ou que le même identifiant de trame est répété
    Alors aucun accueil injustifié ni vote de billet sur la même trame ne peut être validé
    Et la saisie tactile reste disponible

  Scénario: R12 - Affluence puis levée
    Étant donné un trajet RX101 choisi et le clip 03 associé au passage central
    Quand l’occupation validée entraîne une pénalité simulée de 12 minutes
    Alors le couloir est en 36 minutes est préféré aux 42 minutes du centre
    Quand la source de couloir signale la libération confirmée ou expire
    Alors la pénalité simulée disparaît et le trajet de référence repasse à 30 minutes

  Scénario: R13 - Réception multiple
    Quand le même événement d’occupation est reçu deux fois
    Alors il ne modifie le parcours qu’une fois et son expiration n’est pas repoussée

  Scénario: R14 - Indication de direction
    Étant donné que le trajet vers A03 ne contient aucune manœuvre validée
    Quand le trajet est affiché
    Alors le plan reste disponible et la 3D directionnelle est masquée

  Scénario: R15 - Passage de minuit
    Étant donné une variante datée avec départ du trajet à 23 h 50 et début d’embarquement à 00 h 50 le lendemain
    Quand le parcours dure 30 minutes
    Alors l’arrivée est le lendemain à 00 h 20 et la marge nette vaut 10 minutes

  Scénario: R16 - Accessibilité non attestée
    Quand une personne demande un trajet sans marches et que tous les chemins contiennent un arc non vérifié
    Alors le système propose un relais et aucun trajet garanti sans marches

  Scénario: R17 - Perte de service
    Étant donné un trajet affiché et la perte du service local
    Quand la borne constate l’indisponibilité du service
    Alors elle masque les résultats dynamiques et offre une aide statique validée
    Et elle ne rétablit le guidage qu’après une nouvelle décision valable pour la session

  Scénario: R18 - Retrait d’une pause
    Étant donné la pause café choisie pour RX101
    Quand l’heure simulée passe à 15 h 40 avant le départ de la borne
    Alors la pause ferait tomber la marge à moins 3 minutes
    Et le trajet direct est proposé avec une marge de 15 minutes sans pause
