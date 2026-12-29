# QR de trajet et bons famille

## Démonstration à la borne

Sélectionner le vol fictif **RX101**. Le bouton **Itinéraire sur téléphone** affiche un QR de texte. Il contient la borne de départ, les étapes et les durées, sans identifiant de session, numéro de vol ni donnée du billet. Un lecteur QR acceptant le texte permet de le consulter sans connexion. Les indications restent figées au moment de la lecture. Vérifier les écrans de l’aéroport pour les changements de porte.

La borne, le mémo hors ligne et la fiche sur téléphone écrivent les minutes en toutes lettres en arabe et en darija. Vérifier le total, chaque étape et les pauses.

| Durée | Arabe | Darija |
| --- | ---: | ---: |
| 1 min | دقيقة | دقيقة |
| 2 min | دقيقتان | جوج دقايق |
| 5 min | 5 دقائق | 5 دقايق |
| 10 min | 10 دقائق | 10 دقايق |
| 11 min | 11 دقيقة | 11 دقيقة |

Pour une pause, sélectionner le café ou la boutique de sacs et d’artisanat. La borne recalcule d’abord l’itinéraire. Si la pause laisse assez de temps, elle affiche un bon famille de démonstration de **10 %**. Appuyer sur la carte pour agrandir le QR et afficher le code. Conserver une photo du QR ou copier le code lu sur le téléphone pour le présenter au comptoir. **Sans offre** masque les propositions suivantes pendant la session. Enlever la pause avec son bouton dédié permet de reprendre l’itinéraire direct.

Un passager peut obtenir au plus un bon par commerce et par session. La durée de validité est le minimum entre la marge nette et le réglage `coupon_minutes` (1 à 60 minutes, 15 par défaut). Les bons utilisent l’heure réelle. Les horaires de vols restent fictifs. Aucun bon n’est émis avec un flux FIDS externe, un parcours urgent, une alerte ou un agent commercial désactivé.

## Temps disponible

La marge nette soustrait le trajet et la réserve avant embarquement. Les réglages de la console s’appliquent dès le prochain calcul, y compris si le passager demande directement une pause.

| Réglage | Minutes par défaut | Limites | Effet |
| --- | ---: | ---: | --- |
| `priority_minutes` | 15 | 0 à 20 | En dessous, orienter immédiatement vers la porte. Une marge nulle ou négative reste prioritaire. |
| `coffee_minutes` | 30 | 25 à 90 | Marge minimale sur le trajet direct pour envisager un café |
| `shopping_minutes` | 45 | 30 à 120 | Marge minimale pour envisager la boutique située sur le trajet |

Le seuil prioritaire doit aussi être respecté **après** le détour et la pause. À B01 vers la porte A03, le café ajoute 18 minutes. Avec les réglages par défaut, il faut donc au moins 33 minutes nettes sur le trajet direct. La réponse de guidage signale le mode découverte par `discovery` dès 120 minutes restantes, hors affluence sur le trajet.

## Poste de caisse de démonstration

1. Définir au démarrage une clé aléatoire distincte `RIHLA_MERCHANT_TOKEN` d’au moins 16 caractères. Sans cette variable, seul un administrateur disposant d’une clé valide peut faire la démonstration. Ne jamais remettre la clé d’administration au personnel de caisse.
2. Ouvrir `/v2/merchant` sur le serveur de la borne. Saisir la clé dans **Clé du poste**. Elle reste en mémoire et s’efface dès que la page passe en arrière-plan.
3. Scanner le QR avec une caméra compatible `BarcodeDetector` (HTTPS ou localhost), un lecteur USB configuré comme clavier, ou coller le code. Vérifier le commerce, le montant et l’expiration.
4. Confirmer l’utilisation une seule fois. La vérification seule préserve le bon. Une deuxième tentative d’utilisation est rejetée.

Le téléphone du passager peut scanner le QR hors ligne. La caisse doit joindre le serveur ayant émis le bon. L’application de laboratoire écoute en local. Pour une caisse distante, utiliser le tunnel local du site de test ou un relais HTTPS privé authentifié, limité à `/v2/merchant`, `/v2/merchant/coupon/verify`, `/v2/merchant/coupon/redeem`, `/commerce.css`, `/commerce.js` et `/fonts/manrope.woff2`, avec l’hôte amont local. Conserver les protections du serveur et isoler la console d’administration.

Les bons sont signés, anonymes, conservés en mémoire dans un seul processus et invalidés au redémarrage. Ils survivent à la clôture de la session passager jusqu’à expiration. La capacité de démonstration est de 1 024 bons simultanés. La console reçoit les compteurs agrégés `route_qr`, `coupon_issued`, `coupon_checked` et `coupon_redeemed`. Avant exploitation commerciale, raccorder une caisse partenaire, prévoir des droits par commerce et des transactions persistantes partagées entre serveurs.

## Vérification locale

Depuis la racine du projet avec les dépendances de test et Chromium installés, lancer les deux commandes suivantes.

```sh
python -B -m unittest discover -s tests -p 'test_commerce.py'
RIHLA_BROWSER=/usr/bin/chromium python -B tests/browser_commerce.py
```

La recette Chromium démarre un serveur éphémère local, décode le rendu des QR à l’écran et vérifie la saisie en caisse sur un écran mobile simulé. Pour le trajet direct de B01 à la salle de prière, elle vérifie aussi le texte transmis à la synthèse vocale en arabe et en darija. Écouter la prononciation sur la borne avec les voix qui y sont installées.
