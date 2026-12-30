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

## Limites

- La voix espeak est robotique. Pour un pilote, remplacer `tts()` par de vrais enregistrements de passagers, et les bruits par des prises de son du hall.
- Le banc ne simule ni le traitement du navigateur (réduction de bruit, gain automatique) ni le filtre caméra (synchronisation des lèvres), qui écarte aussi les voix de fond quand la caméra est active.
- La pause après « Bonjour » est gérée par l'indice « salut » de la transcription. Le banc n'envoie aucun indice : la phrase avec hésitation y apparaît donc coupée.
