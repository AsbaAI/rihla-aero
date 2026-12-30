# NOURIA · Une demande, trois bornes

> Cette démonstration de reprise utilise un serveur partagé. Les installations [sur site](deploiement/sur-site.md) décrites pour une borne fixe n’activent pas la reprise interbornes.

Le passager choisit un trajet à l’accueil. Il peut le reprendre aux formalités, directement en galerie B ou aux deux endroits. Le serveur recalcule les étapes depuis la borne utilisée. Le trajet reste fictif dans tous les profils. Les coordonnées, les temps de marche, les vols, la présence des services et le relais des secours doivent être validés avant une exploitation réelle.

## Choisir l’écran

Après l’[installation](../README.md), démarrer un seul serveur pour les trois écrans. Par exemple, dans l’environnement Python préparé, utiliser `NOURIA_MODE=presentation python start.py` sous Linux ou macOS. Dans PowerShell, exécuter `$env:NOURIA_MODE = "presentation"`, puis `python start.py`. Redémarrer pour tout changement de profil.

| Variable NOURIA_MODE | Accueil | Accès à /demo/ |
| --- | --- | --- |
| `lab` | Interface de test locale, outils, accès à la vue passager et à la démonstration | Oui |
| `presentation` | Écran passager avec « Démarrer la démo » et accès aux trois bornes en bas de page | Oui |
| `passenger` | Écran passager, sans sélecteur de borne ni outils de présentation | Non, le serveur renvoie 404 |

Le mode local par défaut est `lab`. Les fichiers Render utilisent `presentation`. La vue `/?view=passenger` permet de vérifier la disposition simplifiée depuis le laboratoire. Elle ne modifie aucun droit. Le mode de présentation et l’authentification sont deux réglages indépendants. Le profil web public conserve les restrictions sur les médias et les transferts. Le profil Render interactif authentifié accepte les QR de reprise et les codes. Le test de tenue reste local.

La démo de 60 secondes s’ouvre sur [la page de présentation](http://127.0.0.1:8765/demo/), ou démarre directement sur [le parcours de Driss](http://127.0.0.1:8765/demo/#start). Elle rejoue dix scènes en français. Pause, précédent, suivant, accès direct aux trois étapes, services et redémarrage sont disponibles. La voix de démonstration est proposée si une voix française locale existe. Les gestes, la présence, le billet et la reprise y sont simulés. Elle n’appelle ni le serveur de guidage ni les capteurs. Le QR illustré ne permet pas de reprendre un trajet.

Pour présenter le scénario sans serveur, exécuter `python tools/export_demo.py NOURIA-Demo.html` à la racine du projet. Ouvrir le fichier obtenu dans un navigateur sur ordinateur et choisir **Démarrer la démo**. Les portraits, polices et plans sont intégrés au fichier. À l’étape du QR, le bouton **Aller directement à B03** permet de sauter les formalités dans la démonstration. Le bouton **Début** ramène à l’introduction.

## Tester une vraie reprise sur le réseau de test

1. Ouvrir trois profils de navigateur indépendants pointant vers le même serveur. Utiliser [B01 · Accueil](http://127.0.0.1:8765/?kiosk=B01), [B02 · Formalités](http://127.0.0.1:8765/?kiosk=B02) et [B03 · Galerie B](http://127.0.0.1:8765/?kiosk=B03). Ces adresses locales supposent le même ordinateur ou un [tunnel autorisé](deux-pc.md). L’accès à une caméra distante nécessite HTTPS ou localhost.
2. À B01, activer le trajet sans marches dans Accessibilité, ouvrir **Autres options → Départs**, choisir Dakar RX103. Vérifier la porte B04 et les 37 minutes dans **Horaires et durée**. Sans cette option, le trajet direct fait 31 minutes.
3. Choisir **Continuer sur une autre borne** et cocher la réutilisation pour suivre les trois étapes avec le même code. Photographier le QR privé ou noter les chiffres. **Quitter cet écran** conserve cette possibilité. Le QR disparaît de l’écran après 45 secondes au plus.
4. À B02, choisir **Reprendre un trajet**. Scanner volontairement le QR ou entrer les chiffres. L’autorisation de caméra reste facultative. Vérifier les 23 minutes restantes depuis les formalités. Le code réutilisable permet de passer directement à B03. Avec un code à usage unique déjà utilisé à B02, créer un nouveau code à B02.
5. À B03, vérifier « Vous êtes sur le bon chemin », la direction à droite et 5 minutes vers B04 dans la configuration initiale. Réessayer le passage direct de B01 à B03. Pour une demande de retour vers la gare ou les formalités depuis B03, le point information est proposé faute de chemin de retour validé. Aucune vidéo de B01 ou B02 ne sert de remplacement à B03.
6. Choisir **Effacer mon trajet mémorisé**. Vérifier que le titre est refusé sur une autre borne. **Terminer** seul quitte la session locale. Une nouvelle reprise remplace l’ancienne session. La borne précédente contrôle sa validité environ toutes les 3 secondes en premier plan, sans prolonger la session. Hors connexion, l’effacement distant instantané ne peut pas être garanti.

Dans le scénario sans marches, l’horloge de la session avance de 15 h 00 à 15 h 14 aux formalités, puis à 15 h 32 en galerie B. L’arrivée prévue reste à 15 h 37 et la marge après réserve reste de 3 minutes. La simulation additionne les étapes prévues jusqu’à la borne atteinte. Elle ne mesure ni la vitesse du passager, ni les files. L’horloge du flux de vols externe et la durée de validité du code restent indépendantes de cette simulation.

Une borne fixe peut être configurée avec `NOURIA_KIOSK_ID=B03`. Cette restriction vaut pour le serveur entier. Sans réglage explicite du mode, elle sélectionne `passenger`. Pour tester les trois postes sur le même serveur, laisser cette variable absente et utiliser les URL de chaque borne. L’identifiant dans une URL ne prouve pas la position physique. Une installation réelle devra lier chaque terminal authentifié à son emplacement. Une borne inconnue ou un paramètre dupliqué bloque l’ouverture de l’écran.

## QR, durée et données

- **Itinéraire sur téléphone · QR** contient le mémo lisible hors connexion. Vérifier les écrans de l’aéroport avant de se déplacer. Ce QR ne transfère aucune session.
- **Continuer sur une autre borne** crée un QR opaque et des chiffres équivalents. Utiliser un seul des deux suffit. Toute personne possédant le code peut reprendre le trajet. Garder ce code privé. Si le code est perdu, recommencer avec le billet ou la destination.
- Le choix par défaut est un code à six chiffres à usage unique. Il transfère le vol ou le service, la langue et la demande de trajet sans marches. Le choix explicite à douze chiffres ajoute le son, le débit lent, le contraste, le mode assis et les grands caractères. Les deux expirent au bout d’une heure, sans prolongation à la lecture. Cette durée de pilote reste à mesurer sur site. Les anciens clients du laboratoire sans `journey: true` conservent leurs durées historiques de 180 s et 12 h.
- Le code ne contient ni nom, ni image, ni billet brut, ni conversation. La caméra de reprise privilégie le lecteur QR du navigateur, sinon elle transmet une vignette JPEG à la fois au serveur pour décodage en mémoire. Au bout de 20 secondes sans lecture, la saisie reste possible. L’option de tenue nécessite deux accords à B01, puis une nouvelle activation volontaire à B02 ou B03. Le laboratoire compare deux couleurs stables sur trois observations. Un seul dossier compatible autorise une suggestion générique. Aucun vol, trajet ou réglage privé n’est communiqué sur cet indice.
- Le tableau de bord indique la proportion des essais de tenue consentis à B02 et B03 ayant produit une suggestion. Il ne mesure pas l’identité ou la précision d’une reconnaissance. Cette option n’effectue aucun rapprochement par taille, visage ou empreinte photographique. La [reconnaissance volontaire](reconnaissance.md) du service privé est distincte.

## Exploitation du pilote

Par défaut les titres sont en mémoire du processus. Un redémarrage ou la mise en veille du service Render gratuit peut les perdre. Pour conserver les titres réutilisables consentis sur un serveur privé, configurer `NOURIA_HANDOFF_DB` avec un chemin SQLite absolu dans un répertoire privé existant, hors répertoires servis, et `NOURIA_HANDOFF_KEY` avec un secret aléatoire stable d’au moins 32 octets. Protéger le fichier en 0600. Utiliser un disque chiffré. Les codes et QR sont indexés par HMAC, les options de trajet sont lisibles dans la base. Les couleurs et images ne sont jamais écrites dans cette base. Un changement de clé rend les titres existants inutilisables.

Le pilote suppose un processus par site. Il accepte 32 sessions par borne (96 sur les trois bornes) et 128 codes dont 96 réutilisables. Huit erreurs de reprise en une minute entraînent une attente commune. Pour une infrastructure à fort trafic, dimensionner les durées, les quotas et les contrôles par borne. Prévoir un stockage partagé avec expiration et validation atomique, une authentification des postes, une cartographie certifiée, des flux de vol surveillés, un relais humain testé et un examen de conformité avec le responsable des données et la CNDP.

## Recette reproductible

Les tests automatisés utilisent des informations fictives et des capteurs simulés. Depuis la racine, avec les dépendances de développement et un navigateur Chromium disponible, exécuter les commandes suivantes.

```sh
python -B -m unittest discover -s services/core
python -B -m unittest discover -s tests
python -B tests/browser_journey.py
python -B tests/browser_showcase.py
python -B tests/browser_interactive.py
```

Pour le terrain, tester la lisibilité à 1,50 m debout et assis, le refus caméra, les changements de tenue, les groupes, les files et les annonces sonores. Contrôler les corrections de parole, le changement de porte, la révocation, les coupures réseau, la survie à un redémarrage et les sorties interdites. Un ancien trajet affiché au mauvais voyageur ou une direction dangereuse bloque l’ouverture au public.
