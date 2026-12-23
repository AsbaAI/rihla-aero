# Du premier contact à la deuxième borne

> La [démo vidéo](demo.md) couvre les 48 films. Le [guide de la version 0.4](accueil.md) précise les règles d’accueil et de reprise entre deux PC.

[Résumé du projet](../README.md) · [Orchestration des agents](orchestration.md) · [User stories](user-stories.md) · [Revue et recette](revue.md)

**Le voyageur garde la main sur le choix du vol.** Une caméra de couloir peut faire recalculer son trajet. Elle ne choisit jamais sa destination. Le terminal, les vols et les temps cités ici sont fictifs.

## 1. Comment la borne décide quoi afficher

```mermaid
flowchart TD
    A["Veille à B01 ou B02"] --> B{"Exercice actif ?"}
    B -->|Oui| X["Suspendre les sessions et le guidage"]
    X -->|Levée| A
    B -->|Non| C["Accueil dans la langue choisie"]
    C --> D{"Mode de demande"}
    D -->|Tactile| F["Vol ou service sélectionné"]
    D -->|Question| G["Routeur de dialogue"]
    D -->|Scan volontaire| H{"Un seul vol lisible ?"}
    H -->|Oui| I{"Le visiteur confirme ?"}
    H -->|Non| C
    I -->|Non| C
    I -->|Oui| F
    G -->|Vol ou lieu identifié| F
    G -->|Aide| J["Personnel sur place et file locale de test"]
    G -->|Clarification| C
    F --> K{"Données et chemin valides ?"}
    K -->|Non| L["Retirer le plan et proposer une autre action"]
    K -->|Oui| M["Plan, durée et étapes"]
    M --> N{"Suite"}
    N -->|Changement de situation| K
    N -->|Vol à B01| O["Code à usage unique pour B02"]
    N -->|Fin ou inactivité| A
    O -->|Reprise à B02| K
```

Après activation de la webcam, un visage unique de face et stable pendant quatre secondes déclenche le salut. L’écran tactile reste utilisable sans caméra. Le micro et la lecture du billet demandent chacun une action volontaire. La dictée dépend du navigateur, qui peut recourir à un service distant.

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

## 3. Ce qui passe entre deux bornes

```mermaid
sequenceDiagram
    participant A as Borne B01
    participant S as Serveur local
    participant B as Borne B02
    participant F as Programme de vols
    A->>S: Demande de transfert du vol guidé
    S-->>A: Code à six chiffres et fin de session
    B->>S: Code saisi volontairement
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

Le code court expire après **180 secondes** et ne peut être utilisé qu’une fois. La pause choisie à B01 et ses images ne sont pas transférées. Les deux onglets doivent utiliser le même serveur. Le [mode optionnel de 12 heures](accueil.md) utilise un code de douze chiffres et peut suggérer une reprise par comparaison de couleurs, sans identification faciale.

## 4. États et délais

| Signal | Action utilisateur ou machine | Durée ou condition |
| --- | --- | --- |
| Veille | Annonce si configurée et absence d’interaction, de présence et d’alerte | Évaluation à chaque lecture du statut |
| Contrôle de la borne | Lecture de `/v2/status` après la réponse précédente | Environ 3 s entre les lectures, plus la latence |
| Mesure d’affluence | Ignorer l’observation du couloir si elle devient trop ancienne | Plus de 4 s sans actualisation |
| Plan actif | Actualiser en cas de changement ou à échéance | 55 s au maximum entre deux demandes après affichage, limité par la validité FIDS |
| Inactivité | Effacer le dialogue, le plan, la caméra et les préférences | 90 s côté écran ou passage en arrière-plan |
| Session serveur | Invalider un contexte sans activité applicative | 120 s, les images seules ne prolongent pas la session |
| Assistance | Demande locale visible dans la console | Acquittement ou expiration après 30 min |

Un changement de porte du même départ autorise un recalcul. Un départ réutilisant le numéro initial exige une nouvelle sélection. Un vol absent, ambigu ou annulé ne donne aucune indication de porte exploitable. La demande « Où est A03 ? » reste une recherche de lieu et ne prouve pas que le visiteur doit embarquer à cette porte.

## 5. Trois scènes pour une démonstration

1. Dans **Essais vidéo → 01**, laisser le visiteur fictif entrer dans l’image. Observer la salutation.
2. Dans **02**, attendre RX102. Annuler une première fois puis recommencer et confirmer. Le plan vers Paris apparaît uniquement après confirmation.
3. Dans **03**, choisir le détour proposé. Pour montrer un recalcul automatique à tous les écrans, lancer séparément le clip 03 dans **Supervision → Caméras → Passage central** pendant un guidage Séoul.

Le test du navigateur est local à la session. Le capteur de la console agit sur le serveur. [La fiche vision](vision.md) décrit les deux circuits et leurs limites.
