# Du premier contact à la deuxième borne

> [Audit et décision pour la version finale](audit-parcours.md) · [53 cas de dialogue](../tests/fixtures/parcours.json) · [Interface et agents](orchestration.md) · [Reprise](accueil.md)

**Règle du parcours**. Un choix explicite ou une destination unique ouvre le calculateur. Une ambiguïté, une urgence ou un vol non confirmé suspendent le guidage concerné. Les vols et distances du laboratoire sont fictifs.

La [démo privée sur téléphone et ordinateur](demo-interactive.md) accepte une dictée ou une conversation après accord. Dans cette démo, les demandes de police, d’enfant perdu et de secours interrompent la navigation et invitent à contacter le personnel sur place. Le bouton d’aide montre les mêmes choix. Le plan, la flèche animée et le média guidé gardent un avatar visible.

## 1. Comment la borne décide quoi afficher

```mermaid
flowchart TD
    A["Veille B01 ou B02"] --> B{"Exercice actif ?"}
    B -->|Oui| X["Suspendre les sessions et le guidage"]
    X -->|Levée| A
    B -->|Non| C["Accueil en cinq langues"]
    C -->|Présence stable| D["Salut 3D puis propositions facultatives"]
    C -->|Écran ou clavier| E["Demande"]
    D --> E
    E -->|Aide prioritaire| H["N° de borne et personnel sur place"]
    H -->|Bouton local| L["File de simulation, aucun secours appelé"]
    E -->|Question ou dictée| G["Routeur local"]
    G -->|Prochain vol| V["Embarquements futurs confirmés"]
    G -->|Toilettes et prière| S["Deux choix dans l’ordre de la demande"]
    V -->|Sélection| K{"Départ ou lieu et chemin valides ?"}
    S -->|Sélection| K
    V -->|Aucun choix valide| U["Conseil ou précision, sans carte de vol"]
    G -->|Service ou vol identifié| K
    G -->|Enfant perdu ou urgence| H
    G -->|Inconnu| U
    E -->|Scanner volontaire| T{"Lecture exploitable ?"}
    T -->|Vol proposé| F{"Confirmation ?"}
    T -->|Match publié| J["Résultat et encouragement, sans guidage avion"]
    T -->|Échec| U
    F -->|Oui| K
    F -->|Non| E
    E -->|Vol ou service tactile| K
    E -->|Reprise par code à B02| K
    K -->|Non| U
    K -->|Oui| M["Plan puis direction, étapes et film compatible"]
    M -->|Changement de porte ou affluence| K
    M -->|Pause acceptée| K
    M -->|Autre demande| E
    M -->|Fin ou inactivité| A
```

### De la caméra à la voix

1. Le capteur **borne** compte et confirme une présence après plusieurs images et 400 ms par défaut. Le salut n’attend pas l’analyse de la tenue. La caméra du couloir ne déclenche aucun accueil. La saisie tactile interrompt le salut en grand.
2. Si un match est publié et la comparaison activée, un visage frontal unique et stable pendant 4 s et des couleurs compatibles peuvent déclencher un encouragement. Le signal est facultatif et corrigible. Le dialogue Match n’ouvre aucune webcam. Les détails de l’[analyse locale](vision.md) et de la [correction](gestes-et-maillots.md) sont distincts du traitement d’un billet.
3. Une proposition de confort peut être universelle, simulée ou déclenchée par un indice d’équipement avec un modèle dédié. Le visiteur doit accepter avant toute modification. L’[essai privé de tranche apparente](age.md) requiert une activation du laboratoire et un adulte volontaire. La capture permanente ne détermine aucun âge.
4. Le micro, le scanner et les gestes restent volontaires. La dictée peut recourir à un fournisseur externe. La borne reste utilisable au clavier et au toucher sans caméra. Une alerte de la console interrompt la session en cours.

### Contrat entre dialogue et interface

Les champs ci-dessous complètent `lang`, `message`, `agent` et `intent` de `POST /v2/ask`. Une indication du routeur ne vaut jamais autorisation de trajet, d’achat ou d’intervention humaine.

| Exemple saisi | Décision reçue | Effet écran et garde-fou |
| --- | --- | --- |
| « Mon enfant a disparu près des toilettes » | `assist=lost_child` | Afficher la borne et demander de prévenir immédiatement le personnel. Aucun nom ou portrait demandé. Le bouton envoie seulement à `/v2/assist`, avec `delivered=false`. |
| « Je cherche les toilettes pour mon enfant » | `poi=poi.wc` | Appeler `/v2/route` depuis la borne actuelle. À B01 orientée à 0°, première étape à droite. |
| « Où est la salle de prière ? » | `poi=poi.prayer` | Plan à B01, première étape à gauche, 5 min sur la maquette. La réduction des animations désactive le lancement automatique de la flèche. |
| « Prière puis toilettes, sans escaliers » | `intent=service_choice`, `choices`, `accessible=true` | Retirer l’ancien plan et proposer les deux lieux. Un seul calcul après sélection. Le second trajet exige une autre demande. |
| « Quel est le prochain vol pour Paris ? » | `intent=next_flight`, `departures`, `departure_options` | Afficher le prochain embarquement confirmé. La liste contient le numéro et l’identifiant du départ. Si le passager demande le décollage, la borne le prévient que seul l’embarquement est connu. Sélection puis revalidation par `/route`. |
| « Prochain vol pour Madrid » dans la démo | Liste vide et message de clarification | Ne reprendre ni RX101 ni une ville par défaut. Une source externe indisponible laisse les services du plan accessibles. |
| « Scanner mon ticket de match » | `intent=scan_ticket` | Lecture USB ou webcam. Un QR de match valide ouvre la rencontre publiée. Un billet d’avion requiert la confirmation du vol. |
| « Pas de café », puis « Non merci » | Choix local si une offre existe | Alternative boutique si elle reste possible, puis arrêt des sollicitations. Le guidage reste disponible. |

Les listes d’embarquement excluent les numéros dupliqués, les départs passés ou non confirmés et les portes non prises en charge. Si plusieurs embarquements partagent le prochain horaire, la borne invite à choisir. Le tableau et la liste suivent l’ordre chronologique. L’écran retire les choix à la prochaine actualisation si le tableau change. Le graphe et le départ sont revérifiés à la sélection.

### Lire et rejouer les flux

Le [fichier JSON](../tests/fixtures/parcours.json) est une liste. Chaque objet associe `question` et `lang` à `expected` pour les assertions du routeur et à `screen` pour la recette humaine. L’exemple suivant représente une demande combinée.

```json
{
  "question": "Toilettes et salle de prière",
  "lang": "fr",
  "expected": {
    "agent": "poi",
    "intent": "service_choice",
    "poi": null,
    "choices": ["poi.wc", "poi.prayer"]
  },
  "screen": "Proposer les deux destinations et attendre la sélection."
}
```

Depuis la racine avec les dépendances de développement et Chromium, lancer les deux niveaux de contrôle. La première commande teste les réponses structurées et les cas limites. La seconde vérifie une sélection d’écrans réels. Elle ne valide pas visuellement les 53 phrases. Définir `RIHLA_AUDIT_DIR` sur un dossier privé facultatif pour enregistrer les captures de la recette.

```sh
python -B -m unittest discover -s tests -p test_passenger_questions.py -v
python -B tests/browser_passenger.py
```

## 2. Exemple chiffré à 15 h dans la maquette

La marge nette est le temps jusqu’à l’embarquement, arrondi à la minute inférieure, moins le trajet et une réserve de 20 minutes. La réserve est une hypothèse du banc d’essai. Les durées ne sont pas des recommandations pour prendre un vol réel.

| Scénario | Calcul de la marge en minutes | Ce qui apparaît |
| --- | --- | --- |
| Séoul RX101, B01 | 105 − 30 − 20 = **+55** | A03, café, attente ou visite d’Atlas |
| Même vol, attente ici | 105 − 30 − 20 = **+55** | Départ conseillé au plus tard à 15 h 55 |
| Même vol, boutique Atlas | 105 − 40 − 20 = **+45** | 10 min aux formalités, remise familiale simulée de 10 % |
| Même vol, café accepté | 105 − 48 − 20 = **+37** | 38 min de marche et formalités, 10 min au café |
| Même vol, centre chargé | 105 − 36 − 20 = **+49** | Détour par le passage Est |
| Même vol, sans marches | 105 − 36 − 20 = **+49** | Escalier central exclu, même si le centre est vide |
| Même vol, reprise à B02 | 105 − 22 − 20 = **+63** | Départ des formalités, en aval du centre |
| Paris RX102, B01 | 36 − 29 − 20 = **−13** | A01, marge insuffisante, aucune pause |
| Paris RX102, B02 | 36 − 21 − 20 = **−5** | A01, même vol au départ des formalités |
| Dakar RX103, B01 | 60 − 31 − 20 = **+9** | B04, parcours direct |

La marge de B02 paraît meilleure car l’horloge de démonstration reste fixée à 15 h. Avec le flux de test dynamique, le calcul repart de l’heure courante. Une marge de −13 signifie que la réserve souhaitée manque de 13 minutes. Elle ne prouve ni un retard du vol ni un embarquement manqué.

## 3. Ce qui passe entre les bornes

```mermaid
sequenceDiagram
    participant A as Borne B01
    participant S as Serveur local
    participant B as Borne B02
    participant F as Programme de vols
    A->>S: Demande de transfert du vol guidé
    S-->>A: QR et code privé, fin de session
    B->>S: QR scanné ou code saisi volontairement
    alt Code expiré ou déjà utilisé
        S-->>B: Reprise refusée
    else Code valable
        S-->>B: Nouvelle session, vol, identifiant, langue, accessibilité
        B->>S: Nouveau trajet depuis B02
        S->>F: Vérifier le même départ et la porte courante
        alt Même départ et trajet possible
            S-->>B: Plan actualisé depuis les formalités
        else Numéro réattribué, annulation ou fermeture
            S-->>B: Aucune ancienne carte
        end
    end
```

Le code court expire après **une heure** et ne peut être utilisé qu’une fois. La pause choisie à B01 et ses images ne sont pas transférées. Les deux onglets doivent utiliser le même serveur. Le [mode multi-borne](pilote.md) utilise un code de douze chiffres et peut suggérer une reprise par comparaison de couleurs, sans identification faciale. B03 peut reprendre directement le trajet de B01 ou celui de B02. Le départ du plan est alors en galerie B.

## 4. États et délais

| Signal | Action utilisateur ou machine | Durée ou condition |
| --- | --- | --- |
| Veille | Annonce si configurée et absence d’interaction, de présence et d’alerte | Évaluation à chaque lecture du statut |
| Contrôle de la borne | Lecture de `/v2/status` après la réponse précédente | Environ 3 s entre les lectures, plus la latence |
| Mesure d’affluence | Ignorer l’observation du couloir si elle devient trop ancienne | Plus de 4 s sans actualisation |
| Plan actif | Actualiser en cas de changement ou à échéance | Échéance nominale de 55 s, réduite selon la validité FIDS. Une fenêtre ou une demande en cours peut différer le recalcul. Un départ invalidé est retiré. |
| [Guidage visuel](guidage-v2.md) | Tracer le parcours, montrer le premier geste puis le film compatible. La pause et la position du film sont restaurées après vérification si parcours, conseil et vidéo restent identiques. | Plan de 4 à 7 s ou 1,8 s si départ prioritaire. Flèche de 3 s par défaut. Film de 12 à 37 s dans la démo. |
| Inactivité | Effacer le dialogue, le plan, la caméra et les préférences | 90 s côté écran ou passage en arrière-plan |
| Session serveur | Invalider un contexte sans activité applicative | 120 s. L’attente du salut par webcam entretient la session, contrairement au scan |
| Assistance | Demande locale visible dans la console | Acquittement ou expiration après 30 min |

Un changement de porte du même départ autorise un recalcul. Un départ réutilisant le numéro initial exige une nouvelle sélection. Un vol absent, ambigu ou annulé ne donne aucune indication de porte exploitable. La demande « Où est A03 ? » reste une recherche de lieu et ne prouve pas que le visiteur doit embarquer à cette porte.

## 5. Trois scènes pour une démonstration

1. Dans **Essais vidéo → 01**, laisser le visiteur fictif entrer dans l’image. Observer la salutation.
2. Dans **02**, attendre RX102. Annuler une première fois puis recommencer et confirmer. Le plan vers Paris apparaît uniquement après confirmation.
3. Dans **03**, choisir le détour proposé. Pour montrer un recalcul automatique à tous les écrans, lancer séparément le clip 03 dans **Supervision → Caméras → Passage central** pendant un guidage Séoul.

Le test du navigateur est local à la session. Le capteur de la console agit sur le serveur. [La fiche vision](vision.md) décrit les deux circuits et leurs limites.
