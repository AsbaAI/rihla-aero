# Banc d'écoute NourIA

Rejoue le vrai détecteur de parole de la borne (`utterance()` de `apps/terminal/microphone.js`, avec RNNoise) sur des phrases mélangées à des bruits d'aéroport. Le banc mesure, pour chaque niveau de bruit, si le tour démarre au bon moment, s'il se ferme sans couper la phrase et combien de temps il faut pour conclure.

## Lancer

```sh
sudo apt-get install espeak-ng          # voix de synthèse pour le corpus
pip install numpy scipy soundfile
python gen.py                            # crée out/ : 102 enregistrements, 48 kHz
node vad.mjs neural free > out/res.json  # « energy » pour le repli sans RNNoise
python score.py out/res.json
```

Le score indique, par bruit et rapport signal/bruit : `ok`, `faux départ` (le tour s'ouvre sur le bruit), `coupé` (fermé avant la fin de la phrase), `jamais clos` ou `raté`.

## Télévision à côté

`python tv.py` crée 30 scènes où un passager parle devant une voix continue. `node tv.mjs 0.5` rejoue le détecteur sans puis avec les lèvres ; le nombre indique la part des images où un mouvement est vu. Résultat du 30 décembre 2026, cinq phrases par niveau :

| Télévision sous la voix de | Sans les lèvres | Avec |
| --- | --- | --- |
| Pas de télévision | 5/5 | 5/5 |
| 20 dB | 0/5 | 5/5 |
| 15 dB | 0/5 | 5/5 |
| 10 dB | 0/5 | 3/5 |
| 5 dB | 0/5 | 4/5 |
| 0 dB (aussi forte) | 0/5 | 4/5 |

Si les lèvres ne se voient pas du tout, l'écart de volume suffit jusqu'à 15 dB, pas au-delà.

## Du micro au serveur

`chain/` mesure ce qui arrive vraiment au service de transcription. La borne tourne dans Chrome, le son passe par une vraie liaison WebRTC et un faux serveur garde ce qu'il reçoit entre `clear` et `commit`. Whisper Small le relit ensuite. Télécharger dans `chain/out` les voix Piper et `sherpa-onnx-whisper-small` depuis les [publications sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases), puis :

```sh
pip install "sherpa-onnx<1.13" scipy soundfile
python chain/corpus.py                      # 49 phrases, 4 langues
python chain/chain.py proche hall           # aussi : faible, hall_fort
python chain/score.py proche hall
```

Résultats du 31 décembre 2026, erreurs en caractères et fins de phrase amputées de plus de 10 ms :

| Situation | Avant | Après |
| --- | --- | --- |
| Voix proche | 19,0 % · 13 fins coupées | 12,3 % · 0 |
| Voix faible | 16,7 % · 8 | 13,2 % · 0 |
| Hall bruyant | 20,9 % · 12 | 19,4 % · 1 |
| Hall très bruyant | 36,6 % · 8 | 25,9 % · 1 |

Deux corrections expliquent l'écart : la ligne à retard se vide avant la clôture du tour, et le service reçoit 60 % de la voix d'origine au lieu de 22 %. Whisper Small sert de règle commune. Le taux d'erreur de `gpt-live-transcribe` se mesure avec un vrai micro, sur la borne ouverte avec `?voiceTest=1`.

## Limites

- La voix espeak est robotique. Pour un pilote, remplacer `tts()` par de vrais enregistrements de passagers, et les bruits par des prises de son du hall.
- Le banc ne simule ni le traitement du navigateur (réduction de bruit, gain automatique) ni le filtre caméra (synchronisation des lèvres), qui écarte aussi les voix de fond quand la caméra est active.
- La pause après « Bonjour » est gérée par l'indice « salut » de la transcription. Le banc n'envoie aucun indice : la phrase avec hésitation y apparaît donc coupée.
