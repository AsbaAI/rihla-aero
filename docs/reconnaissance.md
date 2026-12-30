# Reconnaître un voyageur à la borne suivante

Le voyageur valide son trajet à la première borne, accepte d'être reconnu, puis n'a plus rien à redire à la suivante. NourIA lui rappelle sa destination et reprend le trajet s'il répond oui.

Cette fonction existe uniquement sur le service privé protégé. Elle est réservée à des essais avec des volontaires.

## Déroulement

1. À B01 ou B02, le voyageur confirme sa destination.
2. NourIA pose une seconde question : « Voulez-vous que la prochaine borne vous reconnaisse à votre visage et à votre tenue ? ». Un silence, une réponse hors sujet ou un non laissent partir le trajet sans profil. En mode tactile, un bouton de la carte de trajet remplace la question.
3. Après un oui, une image prise pendant l'échange sert à calculer le profil, puis disparaît. La carte affiche l'heure d'effacement et un bouton **Effacer**.
4. À une borne suivante, la recherche se fait pendant que NourIA se lève. Si elle réussit : « Je vous reconnais. À la borne 1, votre destination était : Café. C'est toujours le cas ? ».
5. Oui recalcule le trajet depuis cette borne et garde le profil pour B03. Non efface le profil. Sans correspondance, l'accueil habituel commence.

Le profil n'est utilisé qu'aux bornes situées après celle de l'accord (B01 → B02 → B03) et une seule fois par borne.

## Algorithme

Le [moteur](../services/vision/visitor.py) applique trois contrôles, du plus léger au plus sûr.

| Étape | Mesures | Rôle |
| --- | --- | --- |
| 1 · Tenue | Couleurs de la tête (cheveux, chapeau ou foulard), du col, du haut et du bas s'il est visible | Présélection |
| 2 · Carrure et proportions | Largeur d'épaules rapportée au visage, longueur et largeur du visage, position des yeux, du nez et de la bouche | Écarter une tenue semblable |
| 3 · Visage | 128 valeurs calculées par SFace INT8 | Décision, seuil souple de 0,44 si 1 et 2 concordent |
| Repli | Visage seul | Seuil strict de 0,52 si la tenue ou la carrure ne concordent pas |

La tenue seule n'identifie jamais personne. Deux profils trop proches (écart inférieur à 0,06) ne donnent aucun résultat. Trois visages au plus sont comparés sur une image. La taille en centimètres n'est pas mesurée : une seule caméra, à une hauteur inconnue, ne le permet pas. Les lunettes ne sont pas un critère séparé.

## Mesures

Banc de simulation du 30 décembre 2026 : neuf personnes, photos publiques différentes à l'inscription et à la recherche, vêtements dessinés, bruit, compression, éclairage et teinte modifiés. Aucun essai avec de vraies bornes.

| Situation à la seconde borne | Même tenue | Haut différent | Inconnus acceptés |
| --- | --- | --- | --- |
| Même lumière | 100 % | 99 % | 0 sur 50 |
| Éclairage réduit de 40 % | 100 % | 97 % | 0 sur 50 |
| Autre caméra | 100 % | 96 % | 0 sur 50 |
| À 60 cm | 99 % | 100 % | 0 sur 50 |
| À 1,1 m et sombre | 98 % | 96 % | 0 sur 50 |

Une recherche demande environ 40 ms de processeur sur la machine de test et 50 Mo de mémoire au premier usage. Les proportions du visage séparent peu les personnes : au seuil retenu, elles gardent la bonne personne neuf fois sur dix et n'écartent qu'une minorité des autres. C'est pourquoi le visage décide. Le masque, le profil, le contre-jour et les jumeaux restent des cas d'échec ou d'erreur possibles.

## Données

- Aucune image n'est conservée. Le profil contient des histogrammes de couleurs, des rapports de longueurs et 128 nombres, associés à la destination et à la langue. Aucun nom.
- Il reste en mémoire vive une heure au plus, sans fichier ni base. Il disparaît aussi avec **Effacer**, un non à la borne suivante, l'arrêt de la vision, une alerte ou un redémarrage.
- Une borne n'envoie une image que si un profil y est attendu. Pendant cette attente, les visages proches de personnes qui n'ont rien demandé sont comparés puis oubliés immédiatement.
- `RIHLA_RECOGNITION=0` désactive la fonction.

## Avant un usage public

Le profil du visage est une donnée biométrique. À faire valider par le responsable des données de l'exploitant :

- **Maroc** : la CNDP soumet les traitements biométriques qu'elle recense à une autorisation préalable, loi 09-08 ([procédure de notification](https://www.cndp.ma/wp-content/uploads/2025/07/CNDP_Procedure-de-Notification-des-traitements_20250724.pdf)).
- **Union européenne** : l'avis 11/2024 du CEPD sur les aéroports juge incompatible un stockage central dont le voyageur ne détient pas la clé ([communiqué](https://www.edpb.europa.eu/news/news/2024/facial-recognition-airports-individuals-should-have-maximum-control-over-biometric_en)). La version actuelle est dans ce cas. Une évolution possible est de chiffrer le profil avec une clé placée dans le QR du voyageur.
- Prévoir une affiche à l'entrée de la zone filmée et garder le code et le QR de reprise pour ceux qui refusent.

## Installation et tests

`python preparer_visage.py --reconnaissance` installe [SFace INT8](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface) (10 Mo, Apache 2.0) après contrôle de son empreinte. Render l'installe à la compilation. [Tests du serveur](../tests/test_visitor.py) · [Parcours sur deux bornes](../tests/browser_visitor.py).

Pour essayer avec un seul appareil : valider un trajet sur `/?kiosk=B01`, répondre oui à la seconde question, puis ouvrir `/?kiosk=B02`.
