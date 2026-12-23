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
