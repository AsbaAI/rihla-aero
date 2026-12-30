# Utiliser NOURIA en LSM, LSF et ASL

Le bouton **oreille barrée** en haut de la borne ouvre un mode silencieux. Il est disponible quand la caméra est autorisée par la configuration du site. La démo publique sans capteurs garde ses restrictions.

## Parcours du voyageur

1. Appuyer sur l’oreille barrée. L’indication **Micro coupé** apparaît. Si le navigateur demande une autorisation, seule la caméra est nécessaire pour cette fonction.
2. Choisir la langue des signes en haut du panneau. Ce choix est indépendant de la langue des menus. Il reste actif lors de la réouverture du panneau pour la même personne. Quitter le mode signes ou terminer la session rétablit la LSM.
3. Attendre **Placez vos mains dans le cadre**. Garder les mains visibles, à hauteur du buste et bien éclairées. Signer un mot de la liste, puis baisser les mains. Chaque mot peut aussi être touché.
4. Vérifier la proposition écrite. Confirmer avec le pouce levé ou la touche **Confirmer**. Pour corriger, baisser le pouce ou toucher **Annuler**. Entre deux gestes, retirer les mains du cadre. Un geste ambigu ne déclenche aucun parcours.
5. Suivre la carte, les consignes visuelles et le QR. Revenir aux signes avec l’oreille barrée. **Quitter le mode signes** réaffiche les commandes audio. Le micro ne reprend que sur action volontaire.

## Trois niveaux de réponse

| Ressemblance avec les exemples | Réponse de la borne |
| --- | --- |
| 80 % ou plus, avec une nette avance sur les autres mots | Une proposition écrite, à confirmer |
| 60 à 80 %, ou deux mots trop proches | Jusqu’à trois mots illustrés, à toucher |
| Moins de 60 % | Signe non reconnu. **Écrire** et **Services** restent affichés |

La ressemblance compare des trajectoires. Ce n’est pas un taux de réussite : seuls des essais avec des signeurs permettent de le mesurer.

## Enseigner un signe

Ouvrir la borne avec `?signes=apprendre`, puis l’oreille barrée. Choisir la langue, toucher un mot, faire le signe et baisser les mains. Viser trois à cinq exemples par mot, par plusieurs personnes. **Mon vol** et les mots absents d’un dictionnaire peuvent être ajoutés ainsi. Rouvrir la borne sans ce paramètre pour l’utiliser.

Seules les positions des mains sont enregistrées, dans ce navigateur. **Exporter** produit un fichier à **importer** sur une autre borne. L’import remplace les exemples présents. Effacer les données du site efface aussi les exemples.

Copier un signe depuis une vidéo suffit pour une démonstration. Avant un usage public, faire valider chaque signe par des personnes sourdes.

## Vocabulaire expérimental

| Langue sélectionnée | Signes isolés proposés |
| --- | --- |
| LSM · Langue des signes marocaine | Toilettes, café, train, prière, ascenseur, aide |
| LSF · Langue des signes française | Toilettes, café, gare, ascenseur, demander conseil |
| ASL · American Sign Language | Toilettes (Bathroom), café (Coffee), train à grande vitesse (Bullet train), aide (Assist) |

Le choix est manuel. Changer de langue annule le geste et la proposition en cours. Un dictionnaire indisponible ne déclenche aucune recherche dans les autres langues. Les gestes rapides sont communs aux trois langues. En LSF, la paume ouverte dans **Gestes rapides** permet aussi d’obtenir de l’aide.

| Signe isolé | Après confirmation |
| --- | --- |
| Toilettes, café, prière ou train | Guidage vers le service correspondant, si la borne dessert ce point. |
| Demander conseil | Guidage vers le point d’information. |
| Gare ou train à grande vitesse | Guidage vers la gare. Aucun horaire ni desserte à grande vitesse ne sont garantis. |
| Ascenseur | Préférence de trajet sans escalier et choix de destination. La borne ne connaît pas la disponibilité réelle des ascenseurs. |
| Aide | Écran d’assistance. Aucun appel n’est envoyé automatiquement. |

**Gestes rapides** propose des raccourcis illustrés pour les toilettes (V), le café (poing), l’aide (paume) et l’information (index levé). Ce sont des conventions de la borne. Pour un autre besoin, **Écrire** ouvre la saisie et **Services** affiche le catalogue. Une personne peut couper la caméra et rester en mode silencieux.

## Traitement et limites

- La bascule annule la reconnaissance vocale, la synthèse, le suivi des lèvres et les envois de proximité. Elle arrête les pistes micro de l’application, y compris les demandes qui aboutissent après la bascule. Elle réutilise la piste vidéo frontale quand elle est disponible. Les autres applications du téléphone gèrent leurs propres autorisations.
- Le navigateur récupère environ 10 Mo de composants sur le serveur de la borne à la première utilisation. Le traitement vidéo se fait sur l’appareil, dans un Worker si possible. Aucun service d’IA distant ne reçoit les images du mode signes. Les points des mains restent en mémoire le temps d’un geste, quatre secondes au plus en fonctionnement normal. Une interruption de la vidéo, une fermeture, une mise en arrière-plan ou la fin de session libèrent les ressources. Les fonctions de guidage et les questions écrites utilisent toujours le serveur habituel.
- L’interface existe en français, anglais, arabe, espagnol et darija. La reconnaissance porte uniquement sur les signes isolés de la liste choisie. NOURIA ne traduit pas de phrases signées et répond par écrit. Le détail des sources, les limites et la méthode de validation figurent dans [l’étude vidéo](recherche-signes.md).
- Un navigateur récent avec caméra, WebGL 2, WebAssembly et décompression gzip est requis pour la reconnaissance. En cas de refus ou d’échec, les choix tactiles et le clavier restent disponibles.

## Vérification

Depuis la racine, avec les dépendances de développement et les navigateurs Playwright installés, exécuter les commandes suivantes.

```sh
node --test tests/sign-*.test.mjs
python -B tests/browser_signs.py
python -B tests/browser_sign_lessons.py
python -B tests/browser_sign_engine.py both
python -B tests/browser_sign_engine.py both --examples
```

Le parcours navigateur utilise des pistes instrumentées et des repères injectés. Il vérifie la sortie d’une conversation, la reprise de la caméra en mode mains libres, les refus d’autorisation, les réponses tardives, la confirmation, le retour au clavier, le changement de dictionnaire, un échec de chargement et les cinq interfaces. Le second script charge le véritable moteur. L’option `--examples` télécharge cinq images de test MediaPipe vérifiées par empreinte. Les tests de mouvement rejouent des dérivés des références. Ils ne mesurent pas la précision sur de nouveaux voyageurs.

Avant un pilote, vérifier avec des personnes sourdes pratiquant chacune des trois langues sur les appareils cibles, dans différentes conditions de cadrage et d’éclairage. Suivre séparément les refus, les mauvaises propositions et les actions incorrectes après confirmation. Prévoir un relais humain pour les demandes complexes ou urgentes.
