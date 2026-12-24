# Démo interactive de Rihla sur téléphone et ordinateur

Ouvrir la borne dans un onglet de navigateur via un accès HTTPS privé ou sur `http://127.0.0.1:8765` depuis le serveur lui-même. Sur téléphone, utiliser Safari ou Chrome directement. Le navigateur et le système doivent autoriser chaque périphérique séparément. Un refus laisse le clavier, les services et les trois vols fictifs accessibles.

## Parcours de test

1. Choisir **Caméra**, puis **Flux** et **Accepter et activer**. Poser l’appareil et cadrer uniquement des volontaires. Avec YOLO actif, deux images successives avec présence déclenchent le salut si la borne est disponible. Traverser la ligne dans les deux sens. Vérifier les valeurs **Personnes** et **Passages**, puis arrêter la caméra.
2. Appuyer sur **Parler à Rihla**. Cocher **Conversation** pour enchaîner jusqu’à cinq questions ou laisser la case vide pour une écoute. Appuyer sur **Écouter ma question**, accepter l’accès au microphone et attendre « Je vous écoute ». Parler dans la langue choisie. Dans la démo équipée de Whisper, une pause d’environ une seconde termine la question. Le bouton du micro annule l’écoute et la relance. Un silence prolongé, une fenêtre de choix ou une autre interaction interrompent aussi les relances.
3. Dire « Mon vol », puis « R X cent un ». Pour le vol fictif vers Séoul, la porte A03 est indiquée. Demander « À quelle heure j’embarque ? » puis « J’ai le temps pour un café ? ». La réponse utilise l’heure d’embarquement et la marge du vol. Un trajet vers un autre lieu change le contexte. **Terminer** efface la session de la borne.
4. Observer le plan, la flèche de départ, puis le film. En **Visite 3D**, passer à l’étape suivante. Le panneau indique le repère et le virage à effectuer. Une question coupe l’annonce en cours. Le bouton de lecture relance la visite après une pause.
5. Choisir **Scanner un billet ou ticket** et afficher le QR de test RX102 sur un deuxième écran. Sur la borne, accepter la caméra et cadrer le QR. La lecture requiert une confirmation. Le trajet de Paris signale un risque de retard. Aucune remise commerciale ne doit être proposée pour ce trajet.
6. Demander « Où sont les toilettes et la salle de prière ? » pour choisir entre deux destinations. La pharmacie et la douane sont absentes du plan. La borne oriente vers le comptoir d’information.
7. Demander « J’ai perdu mon enfant », « J’ai besoin de la police » ou « Je fais un malaise ». La borne interrompt le trajet et donne son identifiant. **Aucun agent ou service de secours n’est contacté.** Une question sur la météo ou une recette est refusée par le routeur.

## Configuration du profil privé

Pour un essai personnel en ligne, suivre le [déploiement privé sur Render](hebergement-render.md) avec `render-private.yaml`. Render génère le mot de passe et fournit HTTPS. Le profil public reste sans capteurs.

Les commandes ci-dessous démarrent le profil local. Celui-ci accepte uniquement les noms d’hôte de boucle locale et refuse les secrets d’administration, de caisse, de vols ou de LLM. Pour l’utiliser depuis un téléphone, placer devant le service un proxy HTTPS authentifié qui valide le nom public et transmet l’hôte local. Les contrôles de session de la borne ne remplacent pas cette authentification.

Sur Python 3.12, depuis la racine du dépôt sous Linux, avec un environnement virtuel actif et les dépendances système du laboratoire installées, exécuter les commandes suivantes. Les poids restent dans le répertoire ignoré par Git. Examiner la licence des modèles avant toute diffusion commerciale.

```bash
python -m pip install -r requirements.txt -r requirements-voice.txt
python preparer_yolo.py
mkdir -p local/modeles
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin -o local/modeles/ggml-base-q5_1.part
echo '422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898  local/modeles/ggml-base-q5_1.part' | sha256sum --check - && mv local/modeles/ggml-base-q5_1.part local/modeles/ggml-base-q5_1.bin
export RIHLA_INTERACTIVE=1
export RIHLA_YOLO_ONNX="$PWD/local/modeles/yolo11n.onnx"
export RIHLA_WHISPER_MODEL="$PWD/local/modeles/ggml-base-q5_1.bin"
python -m uvicorn services.main:app --host 127.0.0.1 --port 8765 --no-access-log --workers 1
```

Sur `/v2/status`, vérifier `interactive`, `web_demo`, `transcription`, `vision` et `scan`. Le modèle de vision réellement utilisé est indiqué dans l’aperçu. Sans modèle YOLO utilisable, la borne affiche les mouvements OpenCV. Ces mesures sont des estimations de passages locaux. Elles ne comptent pas des personnes uniques et ne sont pas intégrées au tableau des zones de l’exploitant.

## Données et limites

- Pour Whisper, l’application envoie une question à la fois au même serveur, en PCM mono 16 kHz sur 16 bits, pendant 14 secondes au maximum. Le micro est libéré avant l’envoi. Le serveur traite en mémoire un seul extrait à la fois. La dictée en darija utilise le modèle arabe. La précision doit être vérifiée en environnement bruyant. En l’absence de Whisper, la borne propose la reconnaissance du navigateur avec un avertissement distinct. Celle-ci et la lecture vocale des réponses variables peuvent utiliser les services du système ou du navigateur.
- La caméra envoie au maximum deux JPEG par seconde, côté long de 640 pixels au plus. L’application ne sauvegarde ni les images ni les extraits audio. L’analyse de visage, d’âge et de tenue est désactivée dans ce profil. Ne présenter aucun vrai billet ni document personnel. Éviter les proxys qui journalisent les corps de requête.
- L’onglet masqué ou **Terminer** coupe les capteurs. La session locale prend fin après 90 secondes sans interaction. Les sessions serveur expirent après 120 secondes sans activité. Les requêtes de transcription et de vision requièrent une session, sans accès à la console.
- Le traitement du dialogue repose sur les règles aéroportuaires et le contexte de session. Les horaires, boutiques et plans restent des données de simulation. Le guidage suit le temps de lecture des médias de démonstration. Il ne mesure pas la position du passager dans un aéroport.
- Les tests [voix](../tests/browser_interactive.py), [caméra](../tests/browser_camera.py) et [guidage](../tests/browser_directions.py) démarrent leur propre serveur avec les dépendances de développement et Chromium. La recette voix emploie un fichier audio existant et des transcriptions contrôlées. Refaire le parcours ci-dessus avec le micro, le haut-parleur et la caméra de l’appareil cible.
