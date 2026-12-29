# Three.js pour la borne hors ligne

Le fichier `three.js` contient les exports utilisés par le robot, compilés à partir
de `three@0.182.0` avec `esbuild@0.27.2`. La licence MIT est dans `three.LICENSE`.
Aucun outil Node ni CDN n'est nécessaire au démarrage de la borne.

Pour reconstruire le module, dans un dossier temporaire vide, exécuter les
commandes suivantes puis copier les deux fichiers produits dans ce dossier
de dépendances. Garder le numéro de version et le fichier de licence à jour.

```sh
npm install --ignore-scripts --no-audit --no-fund three@0.182.0 esbuild@0.27.2
cat > three-entry.js <<'SRC'
export { Scene, OrthographicCamera, WebGLRenderer, Group, Mesh, Color, Vector3, BufferGeometry, Float32BufferAttribute, CatmullRomCurve3, TubeGeometry, CylinderGeometry, SphereGeometry, TorusGeometry, ShaderMaterial, LatheGeometry, Vector2 } from "three";
SRC
node_modules/.bin/esbuild three-entry.js --bundle --minify --format=esm --legal-comments=inline --banner:js='/* three@0.182.0 MIT | see three.LICENSE | ES module subset bundled with esbuild 0.27.2 */' --outfile=three.js
cp node_modules/three/LICENSE three.LICENSE
```

## Réduction du bruit du micro

Le module `audio/rnnoise.wasm` est la version sans SIMD du paquet
[@shiguredo/rnnoise-wasm 2022.2.0](https://registry.npmjs.org/@shiguredo/rnnoise-wasm/-/rnnoise-wasm-2022.2.0.tgz).
Il s’exécute dans le navigateur. Il ne contacte aucun service externe.
Le code de liaison dans `../noise-processor.js` est propre à NOURIA.

- Le SHA-256 de l’archive est `4dbab58d0c5d1df256f1a72e58d57e5e51c869317314b86505d9d581b3360980`.
- Extraire `package/dist/rnnoise.wasm` sans modification sous `audio/rnnoise.wasm`. Vérifier le SHA-256 `8b60a2ab88fdae2d1a9f940249d0eb072f28ba8e796f7304347b4e07839c8853`.
- [Licence Apache 2.0 du paquet](audio/LICENSE), copyright 2021 Takeru Ohta (auteur original) et Shiguredo Inc.
- [RNNoise](https://github.com/xiph/rnnoise) est fourni avec sa [licence BSD à trois clauses](audio/COPYING). Conserver les deux notices à la redistribution.

## YuNet sur téléphone

Le navigateur charge `vision/yunet-2023mar.bin` (212 416 octets), sans CDN ni service externe. Les 53 convolutions et leurs biais en float32 viennent du [modèle YuNet 2023mar d’OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet), sous [licence MIT](vision/LICENSE). Le graphe fixe pour image carrée est implémenté dans `../yunet.js`.

Pour le reproduire, depuis la racine du dépôt, exécuter `python preparer_visage.py`, puis dans un environnement de développement avec `onnx==1.24.0`, lancer `python -B -m tools.export_mobile_yunet`. Le script vérifie le modèle d’origine avant l’export. Le SHA-256 du résultat est `8d7aad4a3a8d576f27cbd98c662832a3adb2ece5f78ba91f18ef575c6b7ed6d6`.
