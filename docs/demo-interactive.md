# Démo interactive de NourIA sur téléphone et ordinateur

> Pour une installation interne avec certificats et traitement local, suivre [la procédure sur site](deploiement/sur-site.md). Les fonctions du profil privé Render sont détaillées dans [les flux de voix](deploiement/architecture.md).

Ouvrir la borne dans un onglet de navigateur via un accès HTTPS privé ou sur `http://127.0.0.1:8765` depuis le serveur lui-même. Sur téléphone, utiliser Safari ou Chrome directement. Les permissions du navigateur et du système restent nécessaires. Un refus laisse le clavier, les services et les trois vols fictifs accessibles.

## Démarrage sur Render privé

Le mode personnel (`auto_media=true`) sollicite le micro et la caméra ensemble au premier affichage visible. Accepter la demande. Si Safari attend un geste, toucher le bouton de démarrage de la voix. L’aperçu en miroir reste sur l’appareil. La croix de l’aperçu libère la caméra, **Arrêter la conversation** libère le micro et **Terminer** libère les deux. Un refus ne provoque aucune nouvelle demande automatique sur la page. Pour démarrer manuellement, définir `RIHLA_AUTO_MEDIA=0` dans Render. Le profil public ne peut ouvrir aucun capteur.

Le mode personnel conserve les pistes pendant les silences, les corrections et le retour automatique à l’accueil. Chaque prise de parole est limitée à 10 secondes. Si la demande est claire plus tôt, NourIA démarre la vérification pendant la dictée et reformule dès que le texte est stable. Après 10 secondes sans voix, le micro reste prêt et la détection locale attend la reprise de parole. Le navigateur peut redemander une autorisation après la fermeture de l’onglet ou la révocation d’un droit. Voir la [recette voix](recette-voix.md).

Dire « Tu m’entends ? », puis attendre au moins douze secondes. Poser une autre question. Ouvrir **Caméra → Flux → Accepter et activer** pendant l’écoute. Le compteur emprunte la caméra avant. La piste audio reste ouverte et le filtre suspend la transcription jusqu’au retour de la caméra. Le mode **Mains libres** reste prévu pour tester une borne à détection de proximité.

Le cadre **Vous avez dit** affiche la phrase reçue avant la proposition de NourIA. Les fragments sont signalés comme provisoires. **Corriger** annule la confirmation, sélectionne la phrase dans le champ de saisie et permet d’envoyer une nouvelle demande. L’aperçu de la caméra reste local jusqu’à l’activation explicite de l’analyse.

## Privilégier la personne au centre

[Voice Focus Standard](proximite.md#voice-focus-standard) fonctionne en **Mains libres** et en mode personnel avec caméra. Placer le visage au centre à environ 1 m et parler normalement. Une personne seule est écoutée dans un rayon d’environ 1 m, même si ses lèvres se voient mal. Au-delà, NourIA est assise et le micro est éteint. À plusieurs, le mouvement des lèvres désigne la personne qui parle. En groupe ou avec un masque, confirmer explicitement le trajet par la voix ou au toucher. En mode personnel, fermer l’aperçu pour utiliser le micro seul.

## Repères pendant le trajet

Dans les cinq langues, suivre le panneau, écouter les changements de direction et vérifier le texte affiché en même temps. Le décor simulé montre notamment la vitrine d’artisanat marocain de Bab Fès à droite, le Café Atlas au virage et, sur le trajet B01 vers Information, le symbole de pharmacie à gauche. Ce symbole sert de repère. Il ne garantit pas la disponibilité d’une pharmacie. Les annonces propres à la maquette restent désactivées pour les vidéos d’un exploitant.

## Fin du guidage

La fin du film, de la visite 3D ou de la dernière indication lance la séquence. Une pause volontaire ne la déclenche pas. NourIA remercie après 3 secondes et propose le QR 2 secondes plus tard. Le bouton **Itinéraire sur téléphone · QR** permet aussi de passer directement au QR. Le décompte de 8 secondes commence après le décodage de l’image. **Rester 10 s** accorde 10 secondes à partir de l’appui. Fermer le panneau permet de rester sur le plan. Si le QR ne peut pas être produit, la borne signale son indisponibilité.

À l’accueil, NourIA souhaite bon voyage dans la langue choisie, puis efface le contexte du trajet. L’écoute reprend après la voix si le mode continu est actif et les conditions de présence sont réunies. Le QR et le lien **Ouvrir l’itinéraire** donnent accès à la même fiche sur le téléphone. Elle reste consultable après ce retour, dans les [limites du pilote](pilote.md#qr-durée-et-données).

## Parcours de test

1. Choisir **Mains libres**, lire les conditions, cocher **Utiliser Realtime à proximité** uniquement pour un essai privé avec des volontaires si la fonction est proposée, puis appuyer sur **Activer le mode mains libres** et autoriser la caméra. Poser le téléphone face au voyageur, à hauteur de visage. S’approcher par étapes. Vers 3 m, l’avatar fait signe. Vers 2 m, il se redresse et sourit. Vers 1,5 m, il salue et ouvre le micro après autorisation. [Étalonner la distance](proximite.md) pour chaque type de borne. En s’éloignant, vérifier que le micro se coupe et que la caméra reste active. Après 3,5 secondes hors de la zone proche, les informations du trajet s’effacent.
2. Dire « Où sont les toilettes ? ». À « Les toilettes ? », répondre « oui », dire « non » pour reformuler ou donner directement une autre destination. Les deux boutons fonctionnent aussi. Pour une demande simple en solitaire, trois secondes de silence pendant l’écoute déclenchent le guidage. La barre de temps disparaît dès la détection de la parole. Une urgence reconnue ouvre immédiatement l’aide. La lecture du QR nécessite toujours une confirmation explicite. Pour essayer la voix seule, choisir **Parler à NourIA** puis **Écouter ma question**. Décocher **Continuer à écouter après chaque réponse** pour une seule demande.
3. Dire « Mon vol », puis « R X cent un ». Pour le vol fictif vers Séoul, la porte A03 est indiquée. Demander « À quelle heure j’embarque ? » puis « J’ai le temps pour un café ? ». La réponse utilise l’heure d’embarquement et la marge du vol. Un trajet vers un autre lieu change le contexte. **Terminer** efface la session de la borne.
4. Observer le plan, la flèche de départ, puis le film. En **Visite 3D**, passer à l’étape suivante. Vérifier que NourIA marche dans le sens de la flèche puis salue à l’arrivée. Dire « stop » ou « la pharmacie » pendant le film. La lecture doit se poursuivre sans modifier la demande, ni en garder une en attente. Mettre en pause ou fermer le QR pour poser une nouvelle question sur le même trajet après la dernière consigne. Le bouton de lecture relance la visite après une pause.
5. Choisir **Scanner un billet ou ticket** et afficher le QR de test RX102 sur un deuxième écran. Sur la borne, accepter la caméra et cadrer le QR. La lecture requiert une confirmation. Le trajet de Paris signale un risque de retard. Aucune remise commerciale ne doit être proposée pour ce trajet.
6. Demander « Où sont les toilettes et la salle de prière ? » pour choisir entre deux destinations. La pharmacie et la douane sont absentes du plan. La borne oriente vers le comptoir d’information.
7. Quand l’écoute est active, demander « J’ai perdu mon enfant », « J’ai besoin de la police » ou « Je fais un malaise ». La borne interrompt le trajet et donne son identifiant. **Aucun agent ou service de secours n’est contacté.** Demander ensuite la météo à Dakar. La borne rappelle sa mission sans lancer de trajet.

Pour essayer le comptage séparément, choisir **Caméra**, puis **Flux** et **Accepter et activer**. Traverser la ligne dans les deux sens, vérifier **Personnes** et **Passages**, puis arrêter la caméra. La veille cède la caméra au compteur ou au scanner pendant leur utilisation.

### Essayer le premier échange

En mode mains libres, vérifier le geste de la main, le sourire, puis l’accueil et la posture d’écoute. Essayer « Vous passez une bonne journée ? », « Je prendrais un expresso » ou « Des prises pour mon chargeur ? ». Après la reformulation, dire « Non, plutôt les toilettes ». Vérifier que le premier trajet ne démarre pas. Pour le comportement du modèle et ses limites, consulter [le dialogue interactif](agents.md#dialogue-interactif).

## Configuration du profil privé

Pour un essai personnel en ligne, suivre le [déploiement privé sur Render](hebergement-render.md) avec `render-private.yaml`. Render génère le mot de passe et fournit HTTPS. Le profil public reste sans capteurs.

Les commandes ci-dessous démarrent le profil local. Celui-ci accepte uniquement les noms d’hôte de boucle locale et refuse les secrets d’administration, de caisse, de vols ou de LLM. Pour l’utiliser depuis un téléphone, placer devant le service un proxy HTTPS authentifié qui valide le nom public et transmet l’hôte local. Les contrôles de session de la borne ne remplacent pas cette authentification.

Sur Python 3.12, depuis la racine du dépôt sous Linux, avec un environnement virtuel actif et les dépendances système du laboratoire installées, exécuter les commandes suivantes. Les poids restent dans le répertoire ignoré par Git. Examiner la licence des modèles avant toute diffusion commerciale.

```bash
python -m pip install -r requirements.txt -r requirements-voice.txt
python preparer_yolo.py
python preparer_visage.py
mkdir -p local/modeles
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin -o local/modeles/ggml-base-q5_1.part
echo '422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898  local/modeles/ggml-base-q5_1.part' | sha256sum --check - && mv local/modeles/ggml-base-q5_1.part local/modeles/ggml-base-q5_1.bin
export RIHLA_INTERACTIVE=1
export RIHLA_YOLO_ONNX="$PWD/local/modeles/yolo11n.onnx"
export RIHLA_WHISPER_MODEL="$PWD/local/modeles/ggml-base-q5_1.bin"
python -m uvicorn services.main:app --host 127.0.0.1 --port 8765 --no-access-log --workers 1
```

Sur `/v2/status`, vérifier `interactive`, `web_demo`, `transcription`, `vision`, `proximity` et `scan`. Le modèle de vision réellement utilisé est indiqué dans l’aperçu. Sans modèle YOLO utilisable, la borne affiche les mouvements OpenCV. Ces mesures sont des estimations de passages locaux. Elles ne comptent pas des personnes uniques et ne sont pas intégrées au tableau des zones de l’exploitant.

## Données et limites

- **Conversation continue**. Une fois la demande validée, la transcription reste suspendue pendant le traitement, la réponse, le guidage, le QR et le souhait final. Les paroles ignorées ne sont pas rejouées. Utiliser les boutons de pause, d’aide ou de fin, y compris en cas d’urgence. L’accueil et la confirmation autorisent encore une réponse vocale. L’écoute est limitée à la zone proche en mode mains libres. L’annulation d’écho, la réduction de bruit et le gain automatique sont demandés au navigateur. La piste analysée localement est filtrée de 125 à 7 200 Hz. L’isolation vocale est demandée si le navigateur la prend en charge. Tester le couple micro et haut-parleur sur place.
- En repli sur **Whisper**, le serveur privé reçoit du PCM mono 16 kHz sur 16 bits pendant 10 secondes au maximum par tour. La borne peut demander jusqu’à quatre aperçus à partir de 0,54 s, 1,32 s, 3,12 s et 6,12 s de voix estimée. En mode Auto, elle attend aussi une seconde de PCM, prélecture comprise, pour le premier aperçu. Une demande très courte passe directement au traitement final. Un seul aperçu peut être en cours à la fois. Les aperçus en retard sont ignorés. L’envoi final a priorité et peut joindre une interprétation sans engagement avec `preview=1`. Les confirmations ne génèrent aucun aperçu PCM. Seule la réponse finale déclenche la décision vocale.
- La **fin de parole** dépend du texte et du bruit mesuré. Pour une intention complète suivie d’un silence net, le détecteur peut clôturer la demande après 280 ms. Sans indice de compréhension, une phrase continue sur fond stable peut être clôturée après 400 ms. Un fragment inachevé laisse 900 ms. En débit lent, la pause est de 720 à 1 160 ms. En mode continu, la transcription Realtime reste prioritaire. Aucune action ne part sur un fragment seul. Les trois secondes de validation commencent à la reprise de l’écoute normale. Voir les [mesures et limites de la détection](recette-voix.md#mesures-reproductibles).
- Une fois l’analyse activée, la caméra envoie au maximum deux JPEG par seconde, côté long de 640 pixels au plus. L’application ne sauvegarde ni les images ni les extraits audio. En [veille mains libres](proximite.md), YuNet détecte la proximité d’un visage sans l’identifier. L’analyse d’âge et de tenue reste désactivée. Ne présenter aucun vrai billet ni document personnel. Éviter les proxys qui journalisent les corps de requête.
- L’onglet masqué ou **Terminer** coupe les capteurs. Après 90 secondes sans interaction, NourIA efface le contexte passager et conserve les pistes autorisées en mode personnel au premier plan. Les sessions serveur expirent après 120 secondes sans activité. La transcription, le comptage et le scanner exigent une session. La veille de proximité fonctionne hors session passager sur le serveur privé. La console reste inaccessible.
- Le [dialogue interactif](agents.md#dialogue-interactif) peut envoyer au sélecteur OpenAI un sujet de courtoisie, deux formulations du catalogue et jusqu’à trois clés de variantes. En mode Realtime, l’audio du micro est également traité chez OpenAI. Utiliser des données fictives. Les horaires, boutiques et plans restent des données de simulation. Le guidage suit le temps de lecture des médias de démonstration. Il ne mesure pas la position du passager dans un aéroport.
- Les tests [voix](../tests/browser_interactive.py), [caméra](../tests/browser_camera.py) et [guidage](../tests/browser_directions.py) démarrent leur propre serveur avec les dépendances de développement et Chromium. La recette voix emploie un fichier audio existant et des transcriptions contrôlées. Refaire le parcours ci-dessus avec le micro, le haut-parleur et la caméra de l’appareil cible.
