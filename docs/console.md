# Piloter les bornes NourIA

> La console agit sur le laboratoire local. Elle reste inaccessible dans les profils web interactifs et le kit plan. Voir la [matrice des installations](deploiement/README.md).

Lancer `python3.12 demarrer.py --demo` (Windows `py -3.12 demarrer.py --demo`). Ouvrir la [console](http://127.0.0.1:8765/admin/) sur le poste d’administration et la [borne B01](http://127.0.0.1:8765/) dans un second onglet. Saisir dans la console la clé affichée dans le terminal privé. La démo emploie les vols fictifs et ignore le fournisseur de modèle externe.

## Régler le parcours passager

Dans **Parcours passager**, les réglages concernent les trois bornes, sauf l’orientation qui se mesure séparément. Les aperçus du motif et des directions montrent le brouillon. **Appliquer les réglages** publie les modifications de tous les onglets. **Annuler les modifications** recharge le profil en vigueur. Ces réglages n’imposent aucun redémarrage des capteurs.

### Accueil et confort

- **Présence continue avant le salut** règle le délai de 200 à 2 000 ms (400 ms par défaut). La borne attend plusieurs images distinctes de la caméra de présence configurée dans **Caméras**. Une absence doit durer 800 ms. Une cadence faible ou une reconnexion peuvent allonger ces délais. Ce réglage est indépendant de l’essai volontaire avec cadrage de visage.
- **Choisir par geste** requiert l’analyse vidéo dans **Paramètres** puis l’accord du passager à chaque utilisation. Le navigateur détecte un mouvement maintenu dans une zone de l’aperçu. Une commande tactile reste possible. Voir les [conditions d’essai](gestes-et-maillots.md).
- **Activer la proposition de confort** permet de simuler une arrivée avec une proposition de texte agrandi, de voix ralentie et de trajet sans marches. Cocher **La proposer à tous après le salut** pour la présenter sans ciblage individuel. Le passager doit accepter. Aucune estimation de son âge ou de son handicap n’est nécessaire. Les options manuelles d’accessibilité restent disponibles. Faire confirmer les cheminements réels par le personnel.

### Voix et décor

Les nouvelles configurations utilisent **Marin** avec OpenAI Realtime. **Coral** et **Shimmer** sont aussi disponibles, ainsi que les anciens profils. Une configuration déjà enregistrée garde son choix. Dans Accessibilité, un voyageur peut choisir une autre voix pour sa session. En mains libres, cocher d’abord **Utiliser Realtime à proximité**. Le timbre est fixé à la création du canal. Le réglage administrateur s’applique donc à la connexion suivante.

En dehors de Realtime, les trois profils IA privilégient une voix féminine locale stable par langue, selon les voix disponibles sur le téléphone ou la borne. La voix originale reste disponible uniquement pour les annonces d’origine. Le mode **Voix du système** utilise les voix disponibles sur le poste. Tester chaque langue sur la borne, en particulier les phrases contenant un nom d’équipe ou une direction. La vitesse se règle de 75 à 120 % (100 % par défaut). L’opacité du zellige va de 0 à 6 % (5 % par défaut). Choisir 0 pour retirer le motif.

### Départ, pauses et bons

1. Dans **Flèche de départ**, sélectionner l’angle du passager face à chaque écran. Vérifier sur place les indications de l’aperçu pour un départ droit. Un angle différent de 0° exclut les films dont les panneaux ne correspondent plus. Choisir **Automatique · 3 s** ou **Sur demande**. La flèche se ferme automatiquement après 3 secondes, y compris en réécoute ou pendant une annonce longue. La taille varie entre 60 et 125 %. Consulter la [fiche de guidage](guidage-v2.md).
2. Dans **Pauses et bons famille**, fixer les seuils de marge nette en minutes. Le calcul déduit déjà le trajet et la réserve. Par défaut, sous 15 minutes, la porte est prioritaire. À partir de 30 minutes, une pause café est envisageable et à partir de 45 minutes, une visite en boutique. Le calcul vérifie aussi la marge après le détour et la pause.
3. Activer les offres commerciales dans **IA & agents** pour les bons de démonstration de 10 %. Leur validité maximale se règle entre 1 et 60 minutes (15 par défaut), dans la limite de la marge restante. Le lien **Ouvrir la caisse de démonstration** mène au poste marchand. Utiliser une clé de caisse distincte et la [procédure de vérification](commerce.md).

## Accueillir les supporters

1. Dans **Événements**, choisir **Exemple de match** ou **Nouveau match**. Saisir les deux équipes, les couleurs de référence, le stade, la ville et l’horaire local. Utiliser un code de 2 à 16 lettres majuscules ou chiffres différent pour chaque rencontre. Ne jamais réutiliser le code d’un ancien ticket diffusé.
2. Cocher **Publier sur les bornes** puis **Appliquer les réglages**. Le catalogue accepte douze rencontres au total. Une seule est diffusée à la fois. Les autres restent dans la console. L’opérateur change la phase et le score manuellement, indépendamment du texte de l’horaire.
3. Choisir **Télécharger le QR**. Présenter le code au scanner de la borne, ou saisir `RIHLA:MATCH:MATCH01` avec le lecteur clavier si le code publié est `MATCH01`. Le lecteur accepte uniquement le QR NourIA du match actif pour ouvrir cette rencontre. Il n’authentifie aucun droit d’entrée. Une billetterie partenaire devra fournir ses formats ou une API de validation avant un usage réel.
4. Pour personnaliser l’accueil, cocher **Saluer les couleurs des équipes à l’accueil**. Choisir deux couleurs vives distinctes, activer l’analyse vidéo et associer une source USB ou RTSP à la borne. La caméra d’accueil compare localement les couleurs du buste. Le passager peut corriger la suggestion dans **Match du jour** ou sélectionner **Sans préférence**. La fenêtre Match reste accessible sans caméra et ne lance aucune capture. Voir les [conditions d’essai](gestes-et-maillots.md).
5. Essayer les phases avant match, en cours et terminé. Le résultat final exige les deux scores. Un score de 2 à 1 donne des félicitations pour la première équipe et un encouragement pour la seconde. Le nul possède son propre message. Le texte est disponible en français, anglais, arabe, espagnol et darija. L’annonce du match dépend de la synthèse vocale du poste.

Le profil de la console sert aussi à publier une annonce de veille et à masquer le match en décochant la publication. Pour changer d’opérateur, utiliser **Verrouiller**.

## Régler les agents et le modèle

Dans **IA & agents**, les offres commerciales, les bagages, les transports, l’enregistrement et les correspondances ont chacun un interrupteur. Les décisions de vol, le calcul d’itinéraire et l’assistance restent locaux. Le classifieur facultatif départage les services détectés à partir de leurs seules étiquettes. Il n’a pas accès aux images, tickets, questions libres ni outils d’administration.

Pour le raccorder, démarrer **sans** `--demo`, sur un poste autorisé, avec les variables suivantes fournies au processus serveur. Garder la clé dans un gestionnaire de secrets.

| Variable | Valeur attendue |
| --- | --- |
| `RIHLA_LLM_URL` | URL complète. Exemple OpenAI `https://api.openai.com/v1/responses` ou serveur local compatible `http://127.0.0.1:8080/v1/chat/completions`. |
| `RIHLA_LLM_TOKEN` | Clé du fournisseur si nécessaire. Obligatoire pour api.openai.com. |
| `RIHLA_LLM_MODEL` | Identifiant du modèle par défaut auquel le serveur a accès. |
| `RIHLA_LLM_MODELS` | Identifiants supplémentaires autorisés, séparés par des virgules. |
| `RIHLA_LLM_CALLS_PER_MIN` | Maximum partagé par processus sur 60 secondes. Par défaut 8, maximum 60, 0 interdit les appels. |
| `RIHLA_REALTIME_DAILY` | Sessions vocales Realtime autorisées par jour et par processus. Par défaut 400, 0 désactive la voix distante. |

Choisir un modèle autorisé et activer l’arbitrage. Régler le débit dans la limite du serveur et la sortie de 16 à 1 024 jetons (256 par défaut). L’effort faible, moyen ou élevé requiert une API Responses et un modèle compatible. Les capacités réelles et le tarif dépendent du fournisseur. **Tester la configuration** utilise les réglages enregistrés et compare café et enregistrement. Ce test consomme le même quota et peut être facturé. Un échec, un dépassement ou une réponse hors liste laisse la main aux règles locales. **Activité & aide** indique les appels et les jetons déclarés.

## Lire les flux

1. Dans **Paramètres**, nommer les zones B01, B02 et le passage central. Appliquer les changements. Les réglages de cadence, vision et seuil peuvent arrêter les sources en cours.
2. Dans **Caméras**, affecter une première source à B01 ou B02, puis une deuxième au passage central. Pour un essai local, démarrer la vidéo 01 à la borne et la vidéo 03 au passage central. Le serveur prend en charge simultanément une caméra de borne et une de couloir.
3. Dans **Flux par zone**, choisir **Vidéos d’essai** ou **Capteurs directs** (USB ou RTSP). Choisir 5, 15, 30 ou 60 minutes. Sélectionner une ligne pour isoler une zone, puis utiliser le curseur pour examiner une minute. Le tableau comparatif reste visible. **Exporter CSV** respecte la zone, la source et la période. Le graphique utilise l’heure de Casablanca, le fichier indique les minutes UTC.
4. Les entrées et sorties comptent des franchissements estimés. Une personne peut être comptée plusieurs fois. Le pic de passage additionne entrées et sorties de la minute la plus chargée. Le pic de présence est le plus grand nombre d’objets détectés ensemble dans une zone. Les sessions sont des interactions de borne toutes sources confondues. Les scans du navigateur sont exclus des flux.

Un tiret ou une zone hachurée indique une mesure absente. Un zéro indique une observation sans passage. Le tableau précise la source courante même si l’historique est filtré sur une autre source. Une mesure instantanée de plus de quatre secondes est écartée. L’onglet visible se met à jour toutes les 2,5 secondes hors temps de requête. En cas de coupure, la console signale les données figées.

## Stockage et recettes

Les lanceurs `demarrer.py` et `start.py` enregistrent les réglages dans `local/demo.json` en démonstration ou `local/site.json` sinon. Le service utilise un seul processus, un fichier local remplacé atomiquement et une révision pour détecter les modifications concurrentes dans la console. Protéger le dossier avec les permissions du compte de service. Un profil illisible empêche le lancement. `RIHLA_SETTINGS_PATH` permet un chemin explicite ou `:memory:` pour un test jetable. Les caméras ne redémarrent pas automatiquement. Les mesures des 60 dernières minutes, sessions, demandes et clés ne figurent pas dans le profil.

Après installation des dépendances de développement et de Chromium, utiliser `python -B tests/browser_console.py` puis `python -B tests/browser_match.py`. Les tests démarrent chacun un serveur temporaire. Ils utilisent des données fictives, deux clips locaux et une caméra simulée. Pour un pilote, prévoir un contrôle d’accès par opérateur, des mesures de précision sur site et une conservation autorisée des seuls agrégats utiles.
