// Rendu hors ligne d’un cycle articulé. La borne n’a pas besoin d’un second contexte WebGL.
import * as T from "./vendor/three.js";
import { armModel, bead, band, finishes, group, headModel, mesh, shell, torsoModel } from "./avatar3d.js";

const W = 192, H = 248, frames = 20, columns = 10;
const pi = Math.PI;
const clip = (x, min = 0, max = 1) => Math.max(min, Math.min(max, x));
const smooth = x => clip(x) ** 2 * (3 - 2 * clip(x));

function leg(parent, m, side) {
  const hip = group(parent, side * .48, -2.13);
  mesh(hip, shell(hip, .345, .66, .38, .78), m.white, 0, -.55);
  band(hip, m.green, .33, -.69, .035);
  const knee = group(hip, 0, -1.12);
  bead(knee, m.slate, 0, 0, 0, .315);
  mesh(knee, shell(knee, .35, .525, .356, .7), m.white, 0, -.53);
  band(knee, m.green, .35, -.6, .045);
  band(knee, m.gold, .334, -.73, .026);
  const ankle = group(knee, 0, -1.12);
  bead(ankle, m.dark, 0, .08, 0, .32);
  mesh(ankle, shell(ankle, .449, .29, .69, .61), m.white, 0, -.046, .19);
  mesh(ankle, shell(ankle, .459, .135, .694, .55), m.green, 0, -.185, .19);
  mesh(ankle, shell(ankle, .463, .088, .7, .54), m.dark, 0, -.286, .19);
  mesh(ankle, shell(ankle, .204, .04, .03, .57), m.gold, 0, -.156, -.50);
  // Résoudre le genou à partir du point d’appui. En phase d’appui la semelle
  // reste horizontale et à hauteur constante, le pied opposé passe devant.
  return (u, rise, amount) => {
    const swing = Math.max(0, Math.sin(u - pi));
    const z = .75 * Math.cos(u) * amount;
    const y = 2.06 + rise - amount * .41 * swing;
    const bend = Math.acos(clip(Math.hypot(z, y) / 2.24));
    hip.rotation.x = -Math.atan2(z, y) - bend;
    knee.rotation.x = 2 * bend;
    ankle.rotation.x = -hip.rotation.x - knee.rotation.x + swing * amount * .35;
  };
}

function arm(parent, m, side) {
  const shoulder = group(parent, side * 1.02, -.594, -.04);
  const base = group(shoulder, -side * 1.02, .594, .04);
  shoulder.scale.setScalar(.9);
  const pose = armModel(base, m, side);
  return (u, amount, wave, hello) => {
    shoulder.rotation.x = amount * (.59 * Math.cos(u) - .065);
    pose({ wave, point: 0, relax: 0, below: 0, rest: 1 - hello,
      heart: 0, clap: 0, beat: 0, present: 0 });
  };
}

function robot(scene) {
  const m = finishes(), root = group(scene), suit = group(root);
  torsoModel(suit, m);
  // Le dos du gilet porte le même médaillon étoilé que le plastron.
  const badge = group(suit, 0, -1.14, -.793);
  const round = (r, depth, mat, z) => {
    mesh(badge, new T.CylinderGeometry(r, r, depth, 48), mat, 0, 0, z).rotation.x = pi / 2;
  };
  round(.67, .16, m.green, .04);
  round(.57, .18, m.gold, .017);
  round(.508, .20, m.red, .005);
  for (let i = 0; i < 5; i++) {
    const a = i * 2 * pi / 5, b = a + 4 * pi / 5;
    const p = t => new T.Vector3(.408 * Math.sin(t), .408 * Math.cos(t), -.104);
    mesh(badge, new T.TubeGeometry(new T.CatmullRomCurve3([p(a),p(b)]), 4, .042, 8), m.gold);
  }
  const { head, tassel } = headModel(suit, m);
  const a = arm(suit, m, 1), b = arm(suit, m, -1);
  const l = leg(root, m, 1), r = leg(root, m, -1);
  const led = m.face.uniforms;
  led.delight.value = .9;
  return (index, view) => {
    const arrival = view === 7;
    const t = index / (frames - 1);
    const u = index * 2 * pi / frames;
    const angle = [0, 28, 58, 88, -28, -58, -88][view] || 0;
    const hello = arrival ? smooth((t - .36) / .28) : 0;
    const amount = arrival ? 1 - smooth(t / .30) : 1;
    const rise = .135 * amount * Math.sin(u) ** 2;
    root.rotation.y = arrival ? pi * (1 - smooth(t / .55)) : pi - angle * pi / 180;
    root.position.y = rise;
    root.position.x = .079 * Math.sin(u) * amount;
    const wave = hello * Math.sin((t - .64) * 33);
    suit.rotation.set(.047 * amount, .091 * Math.cos(u) * amount, -.049 * Math.sin(u) * amount);
    head.rotation.set(.028 * Math.sin(2*u) * amount,
      -angle / 88 * .625 - .087 * Math.cos(u) * amount, -.055 + .081 * wave);
    tassel.rotation.z = .14 * Math.sin(2 * u) + .03 * wave;
    l(u, rise, amount);
    r(u + pi, rise, amount);
    a(u, amount, wave, hello);
    b(u + pi, amount, 0, 0);
  };
}

export function render() {
  const atlas = document.createElement("canvas");
  atlas.width = W * columns;
  atlas.height = H * 16;
  const ctx = atlas.getContext("2d");
  const renderer = new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});
  renderer.setSize(W, H);
  const scene = new T.Scene(), pose = robot(scene);
  const half = 4.26, width = half * W / H;
  const camera = new T.OrthographicCamera(-width, width, half, -half, .1, 50);
  camera.position.set(0, .58, 14);
  camera.lookAt(0, -.61, 0);
  return {
    row(view) {
      for (let frame = 0; frame < frames; frame++) {
        pose(frame, view);
        renderer.render(scene, camera);
        const index = view * frames + frame;
        ctx.drawImage(renderer.domElement, W * (index % columns), H * Math.floor(index / columns));
      }
    },
    finish() {
      renderer.dispose();
      return atlas.toDataURL("image/webp", .94);
    },
  };
}
