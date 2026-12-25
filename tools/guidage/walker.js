// Rendu hors ligne d’un cycle articulé. La borne n’a pas besoin d’un second contexte WebGL.
import * as T from "./vendor/three.js";
import { bead, group, mesh, paint, shell } from "./avatar3d.js";

const W = 192, H = 248, frames = 20, columns = 10;
const pi = Math.PI;
const clip = (x, min = 0, max = 1) => Math.max(min, Math.min(max, x));
const smooth = x => clip(x) ** 2 * (3 - 2 * clip(x));

function oval(parent, m, x, y, z, rx, ry, rz) {
  const obj = bead(parent, m, x, y, z, 1);
  obj.scale.set(rx, ry, rz);
  return obj;
}

function trim(parent, m, points, radius) {
  const curve = new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)));
  return mesh(parent, new T.TubeGeometry(curve, 24, radius, 8), m);
}

function cone(parent, m, y, h, upper, lower, depth = 1) {
  const obj = mesh(parent, new T.CylinderGeometry(upper, lower, h, 32), m, 0, y);
  obj.scale.z = depth;
  return obj;
}

function leg(parent, m, side) {
  const hip = group(parent, side * .345, -1.09);
  cone(hip, m.dark, -.775, 1.55, .36, .252, 1.13);
  const knee = group(hip, 0, -1.55);
  bead(knee, m.dark, 0, 0, 0, .254);
  cone(knee, m.dark, -.775, 1.55, .256, .198, 1.1);
  const ankle = group(knee, 0, -1.55);
  mesh(ankle, shell(ankle, .242, .245, .48), m.shoe, 0, -.045, .155);
  mesh(ankle, shell(ankle, .249, .085, .5, .5), m.shoe, 0, -.22, .17);
  oval(ankle, m.gold, 0, .085, .479, .12, .036, .048);
  // Genou résolu à partir de la semelle, appui horizontal au sol.
  return (u, rise, amount) => {
    const swing = Math.max(0, -Math.sin(u));
    const z = .91 * Math.cos(u) * amount;
    const y = 2.96 + rise - amount * .385 * swing;
    const bend = Math.acos(clip(Math.hypot(z, y) / 3.1));
    hip.rotation.x = -Math.atan2(z, y) - bend;
    knee.rotation.x = 2 * bend;
    ankle.rotation.x = -hip.rotation.x - knee.rotation.x + swing * amount * .38;
  };
}

function arm(parent, m, side) {
  const shoulder = group(parent, side * .797, .76);
  bead(shoulder, m.green, 0, 0, 0, .262);
  cone(shoulder, m.green, -.535, 1.07, .262, .199);
  const elbow = group(shoulder, 0, -1.07);
  bead(elbow, m.green, 0, 0, 0, .201);
  cone(elbow, m.green, -.46, .92, .2, .161);
  for (const y of [-.81, -.91]) cone(elbow, m.gold, y, .05, .17, .17);
  const hand = group(elbow, 0, -.93);
  oval(hand, m.skin, 0, -.161, 0, .133, .267, .152);
  oval(hand, m.skin, -side * .1, -.115, .116, .067, .137, .064);
  return (u, amount, wave, hello) => {
    shoulder.rotation.x = amount * .38 * Math.cos(u) - hello * .16;
    shoulder.rotation.z = side * (.095 + hello * 1.07);
    elbow.rotation.x = -.22 - .22 * amount * Math.cos(u) ** 2;
    elbow.rotation.z = side * hello * 1.73;
    hand.rotation.z = .56 * wave;
  };
}

// Silhouette de l’hôtesse, veste vert profond, galons et rosace en fil d’or.
function hostess(scene) {
  const m = {};
  for (const [name, color] of Object.entries({
    green: 0x065746, dark: 0x10312f, gold: 0xffcd69, hair: 0x2c1919,
    locks: 0x432827, skin: 0xdd936a, shoe: 0x211c21, eye: 0x281b1a,
    lip: 0xa23b43, ivory: 0xfff6dc,
  })) m[name] = name === "gold" ? paint(color, .44, .48) : paint(color, .074);
  const root = group(scene), suit = group(root);
  cone(suit, m.green, -.91, 1.34, .62, .913, .684);
  cone(suit, m.gold, -1.57, .062, .919, .924, .684);
  cone(suit, m.green, .287, 1.06, .903, .627, .63);
  oval(suit, m.green, 0, .79, 0, .904, .328, .569);
  cone(suit, m.gold, -.224, .092, .652, .652, .638);
  trim(suit, m.gold, [[0,1,.48],[0,.85,.57],[0,-.22,.41],[0,-1.57,.63]], .048);
  cone(suit, m.skin, 1.25, .53, .289, .306);
  cone(suit, m.gold, 1.077, .145, .354, .398);
  for (const side of [-1,1]) {
    trim(suit, m.gold, [[side*.72,.84,.33],[side*.56,.7,.46],[side*.42,.56,.473]], .029);
    trim(suit, m.gold, [[side*.56,-.22,-.2],[side*.62,-.8,-.3],[side*.77,-1.56,-.34]], .024);
  }
  for (const [x,y,z] of [[.48,.643,.497],[0,-.81,-.572]]) {
    for (const angle of [0,pi/4]) {
      const badge = mesh(suit,shell(suit, .145, .145, .032, .28),m.gold,x,y,z);
      badge.rotation.z = angle;
      badge.rotation.x = z < 0 ? .15 : -.16;
    }
    oval(suit,m.green,x,y,z+Math.sign(z)*.035,.094,.094,.046);
  }
  const head = group(suit, 0, 2.16);
  oval(head,m.skin,0,-.034,.073,.782,.913,.734);
  oval(head,m.hair,0,.265,-.205,.886,.857,.833);
  const hair = group(head,0,.37,-.55);
  for (let i=-3;i<=3;i++) {
    const x = i*.221;
    const lock = oval(hair,i%2 ? m.hair : m.locks,x,-.77,.29*x*x-.09,.291,1.38-.42*x*x,.403);
    lock.rotation.x = .093;
  }
  for (const side of [-1,1]) {
    const x = side * .314;
    oval(head,m.hair,side*.63,.61,.36,.498,.289,.452).rotation.z = -side*.91;
    oval(head,m.skin,side*.76,-.16,0,.118,.221,.102);
    oval(head,m.gold,side*.802,-.427,.055,.068,.118,.07);
    const eye = oval(head,m.ivory,x,.009,.735,.149,.105,.064);
    eye.rotation.y = side*.36;
    oval(head,m.eye,x,.009,.78,.089,.103,.05);
    bead(head,m.ivory,x-.013,.047,.832,.029);
    trim(head,m.eye,[[x-.123,.195,.79+side*.033],[x,.238,.747],[x+.123,.187,.77-side*.062]],.026);
  }
  oval(head,m.skin,0,-.184,.79,.082,.087,.088);
  trim(head,m.lip,[[-.213,-.34,.739],[0,-.411,.746],[.213,-.34,.739]],.035);
  const a = arm(suit, m, 1), b = arm(suit, m, -1);
  const l = leg(root, m, 1), r = leg(root, m, -1);
  return (index, view) => {
    const arrival = view === 7;
    const t = index / (frames - 1);
    const u = index * 2 * pi / frames;
    const angle = [0, 28, 58, 88, -28, -58, -88][view] || 0;
    const hello = arrival ? smooth((t - .36) / .28) : 0;
    const amount = arrival ? 1 - smooth(t / .30) : 1;
    const rise = .108 * amount * Math.sin(u) ** 2;
    root.rotation.y = arrival ? pi * (1 - smooth(t / .55)) : pi - angle * pi / 180;
    root.position.y = rise;
    root.position.x = .079 * Math.sin(u) * amount;
    const wave = hello * Math.sin((t - .64) * 33);
    suit.rotation.set(.047 * amount, .091 * Math.cos(u) * amount, -.049 * Math.sin(u) * amount);
    head.rotation.set(.028 * Math.sin(2*u) * amount,
      -angle / 88 * .625 - .087 * Math.cos(u) * amount, -.055 + .081 * wave);
    hair.rotation.z = .068 * Math.sin(u - .45) * amount - .043 * wave;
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
  const scene = new T.Scene(), pose = hostess(scene);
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
