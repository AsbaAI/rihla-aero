// NourIA, robot articulé. Les formes, reflets de studio et LED sont calculés
// localement. Le personnage n'accède à aucun capteur ni à la voix.
import * as T from "./vendor/three.js";

const PI = Math.PI;
// Sur une borne sans accélération matérielle, conserver les articulations
// et les reflets en réduisant le nombre de facettes des petites pièces.
function segments(parent, count) {
  return parent.userData.compact ? Math.max(8, 2 * Math.round(count / 5)) : count;
}
const vertexShader = `
  varying vec3 vNormal, local;
  void main() {
    local = position;
    vNormal = normalMatrix * normal;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
  }
`;

// Couleurs d'affichage directes. Les sources larges se reflètent sur la coque
// et la visière, indépendamment du fond de page et de la résolution.
const fragmentShader = `
  varying vec3 vNormal, local;
  uniform vec3 paint;
  uniform float metal, shine, shade;
  #ifdef FACE
    uniform float blink, mouth, delight;
    uniform vec2 gaze;
    vec3 leds(vec2 p) {
      vec2 q = p - gaze;
      q.x = abs(q.x);
      vec2 eye = q - vec2(.553, .081);
      float h = max(.005, (.238-.046*delight)*blink);
      eye.y -= delight * (.043 - 3.8 * pow(min(.11, abs(eye.x)),2.));
      vec2 span = vec2(.111,h);
      vec2 d = abs(eye) - max(span - min(.105,h), vec2(0.));
      float pupil = length(max(d,0.)) + min(max(d.x,d.y),0.) - min(.105,h);
      float cheek = length((q - vec2(.835,-.245))*vec2(.38,1.));
      float width = .20 + .115*delight;
      float lift = .098 + .073*delight;
      vec2 m = vec2(max(0.,q.x-width),q.y+.33-lift*pow(min(1.,q.x/width),2.));
      m.y /= 1. + mouth * 2.3 * (1. - smoothstep(.0,width,q.x));
      float smile = length(m) - .032;
      float e = min(smile,pupil);
      float coverage = 1.-smoothstep(-.009,.009,e);
      vec3 glow = vec3(.027,.89,.73) * exp(-max(e,0.)*13.) * .55;
      vec3 core = mix(vec3(.41,1.,.9),vec3(.85,1.,.99),smoothstep(-.12,.3,eye.y));
      vec3 blush = vec3(1.,.41,.23) * (.68 * (1.-smoothstep(.012,.055,cheek)) + .32*exp(-10.*cheek));
      return coverage * core + glow + blush * (1.+.4*delight);
    }
  #endif
  float softbox(vec3 r, vec3 a, float s) {
    return pow(max(.0001, dot(r, normalize(a))),s);
  }
  void main() {
    vec3 n = normalize(vNormal);
    vec3 r = reflect(vec3(0.,0.,-1.),n);
    float rim = pow(1.-clamp(n.z,0.,1.),3.);
    float key = dot(n,normalize(vec3(-.61,.79,.65)));
    vec3 hemi = mix(vec3(.43,.5,.55),vec3(.89,.89,.90),.53+.47*n.y);
    vec3 color = paint * (hemi+.224*key+.060);
    float h = softbox(r,vec3(-.85,.82,.6),8.);
    float sk = softbox(r,vec3(.96,.18,-.21),14.);
    float side = softbox(r,vec3(-1.,-.52,-.2),30.);
    vec3 spec = vec3(.96,1.,1.)*(.28*h+.48*sk+.33*side);
    spec += .6*vec3(1.,.95,.84)*softbox(r,vec3(-.35,1.,.1),28.);
    color += vec3(.39,.47,.51)*rim + vec3(.88,.92,1.)*pow(max(.0,dot(n,normalize(vec3(1.,.65,-.51)))),6.)*.6;
    color += shine * spec;
    // Lobe étroit de laque et liseré de fond pour détacher les arêtes.
    color += shine * .41 * softbox(r,vec3(-.68,.87,.25),79.);
    color = min(color, vec3(.945,.957,.963)+.08*spec) * (1. - .18*rim);
    color = mix(color, paint * (.76 + .24*sin(8.*n.y+1.)+.15*n.y)
      + (spec+rim*.45) * vec3(1.,.9,.68),metal);
    color *= 1.-max(shade,.0)*(.5-.5*n.y);
    if(shade<0.) {
      float shadow = shade< -1.5
        ? .29*smoothstep(.73,1.18,local.y) * (1.-smoothstep(.36,.99,abs(local.x)))
        : .32*smoothstep(.14,1.23,local.y);
      color *= (1. - shadow);
    }
    #ifdef FACE
      vec3 screen = mix(vec3(.016,.045,.076),vec3(.025,.16,.20),.51+.48*n.y);
      screen += vec3(.21,.37,.41) * pow(1.-max(n.z,0.),1.7);
      vec2 uv = local.xy;
      float panel = 1.-smoothstep(.0,.055,abs(uv.y-.655-.145*uv.x)+.042*uv.x*uv.x);
      screen += vec3(.15,.2,.21)*h + vec3(.1,.13,.16)*sk;
      screen += vec3(.35,.48,.50)*panel;
      screen += vec3(.052,.083,.11)*smoothstep(.48,.55,uv.y-.36*uv.x+.08*uv.x*uv.x);
      screen += vec3(.68,.82,.85)*softbox(r,vec3(-.73,.69,.16),50.);
      color = screen + leds(uv);
    #endif
    gl_FragColor = vec4(clamp(color,0.,1.),1.);
  }
`;

function group(parent, x = 0, y = 0, z = 0) {
  const g = new T.Group();
  g.userData.compact = parent.userData.compact;
  parent.add(g);
  g.position.set(x, y, z);
  return g;
}

function paint(tint, shine = 0.48, metal = 0, shade = 0, face = false) {
  return new T.ShaderMaterial({
    defines: face ? { FACE: 1 } : {},
    uniforms: {
      paint: { value: new T.Color(tint).convertLinearToSRGB() },
      metal: { value: metal },
      shine: { value: shine },
      shade: { value: shade },
      blink: { value: 1 },
      gaze: { value: new T.Vector2() },
      mouth: { value: 0 },
      delight: { value: 0 },
    },
    vertexShader,
    fragmentShader,
  });
}

// Superellipsoïdes à rayon continu, avec normales analytiques. Un exposant
// proche de 1 donne une ellipse, inférieur à 1 une forme plus rectangulaire.
function shell(parent, rx, ry, rz, e = 0.74, k = e, count = 36) {
  count = segments(parent, count);
  const positions = [],
    normals = [],
    indices = [];
  const pow = (n, a) => Math.sign(n) * Math.pow(Math.abs(n), a);
  const rows = count / 2;
  for (let j = 0; j <= rows; j++) {
    const a = PI * (j / rows - 0.5),
      c = Math.cos(a),
      s = Math.sin(a);
    for (let i = 0; i < count; i++) {
      const b = (2 * PI * i) / count,
        u = Math.sin(b),
        v = Math.cos(b);
      positions.push(rx * pow(c, e) * pow(u, k), ry * pow(s, e), rz * pow(c, e) * pow(v, k));
      normals.push(
        (pow(c, 2 - e) * pow(u, 2 - k)) / rx,
        pow(s, 2 - e) / ry,
        (pow(c, 2 - e) * pow(v, 2 - k)) / rz,
      );
      if (j === rows) continue;
      const x = j * count + i,
        y = j * count + ((i + 1) % count);
      indices.push(x, y, x + count, y, y + count, x + count);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(positions, 3));
  g.setAttribute("normal", new T.Float32BufferAttribute(normals, 3));
  g.setIndex(indices);
  return g;
}

function mesh(parent, geo, material, x = 0, y = 0, z = 0) {
  const obj = new T.Mesh(geo, material);
  obj.position.set(x, y, z);
  parent.add(obj);
  return obj;
}
function bead(parent, m, x, y, z, r) {
  const sides = segments(parent, r > 0.2 ? 24 : 16);
  const rows = parent.userData.compact ? 6 : r > 0.2 ? 16 : 10;
  return mesh(parent, new T.SphereGeometry(r, sides, rows), m, x, y, z);
}
function band(parent, m, r, y, t) {
  const sides = segments(parent, r > 0.45 ? 54 : 32);
  const ring = mesh(parent, new T.TorusGeometry(r, t, parent.userData.compact ? 5 : 8, sides), m, 0, y, 0);
  ring.rotation.x = PI / 2;
  return ring;
}
function filament(parent, m, r, points) {
  const path = new T.CatmullRomCurve3(points.map((p) => new T.Vector3(...p)));
  const sides = segments(parent, points.length * 5);
  return mesh(parent, new T.TubeGeometry(path, sides, r, parent.userData.compact ? 5 : 8, false), m);
}
function turned(parent, m, profile) {
  return mesh(
    parent,
    new T.LatheGeometry(
      profile.map(([x, y]) => new T.Vector2(x, y)),
      segments(parent, 64),
    ),
    m,
  );
}

function headModel(body, m) {
  const head = group(body, 0, 1.39, 0);
  mesh(head, shell(head, 1.665, 1.225, 1.12, 0.76, 0.79, 76), m.dome).renderOrder = -1;
  for (const sign of [-1, 1]) {
    const ear = group(head, sign * 1.51, -0.016, 0.01);
    ear.rotation.z = (-sign * PI) / 2;
    turned(ear, m.dark, [
      [0.36, -0.2],
      [0.49, 0.027],
      [0.49, 0.18],
      [0.35, 0.23],
    ]);
    band(ear, m.gold, 0.491, 0.175, 0.023);
    turned(ear, m.white, [
      [0.485, 0.18],
      [0.49, 0.24],
      [0.47, 0.31],
      [0.415, 0.377],
      [0.31, 0.41],
      [0.03, 0.43],
    ]);
    band(ear, m.green, 0.403, 0.379, 0.026);
    band(ear, m.gold, 0.34, 0.402, 0.012);
    mesh(ear, shell(ear, 0.325, 0.074, 0.325, 0.86, 1), m.red, 0, 0.393);
  }
  mesh(head, shell(head, 1.508, 0.982, 0.57, 0.765, 0.77, 84), m.edge, 0, -0.02, 0.626).renderOrder = -2;
  mesh(head, shell(head, 1.48, 0.946, 0.585, 0.765, 0.77, 84), m.dark, 0, -0.02, 0.664).renderOrder = -3;
  mesh(head, shell(head, 1.448, 0.909, 0.608, 0.78, 0.78, 88), m.face, 0, -0.02, 0.704).renderOrder = -4;

  const hat = group(head, -0.14, 1.064, 0);
  hat.rotation.set(0.19, -0.16, 0.116);
  turned(hat, m.red, [
    [0, -0.075],
    [0.645, -0.075],
    [0.695, -0.024],
    [0.713, 0.012],
    [0.71, 0.067],
    [0.608, 0.588],
    [0.601, 0.621],
    [0.575, 0.645],
    [0.52, 0.661],
    [0, 0.67],
  ]);
  band(hat, m.garnet, 0.664, 0.263, 0.017);
  band(hat, m.gold, 0.669, 0.246, 0.019);
  band(hat, m.gold, 0.66, 0.294, 0.009);
  band(hat, m.garnet, 0.591, 0.62, 0.012);
  bead(hat, m.gold, 0, 0.677, 0, 0.071).scale.y = 0.47;
  filament(hat, m.dark, 0.025, [
    [0, 0.698, 0],
    [0.26, 0.76, 0.076],
    [0.536, 0.7, 0.22],
    [0.652, 0.57, 0.317],
    [0.701, 0.359, 0.385],
  ]);
  const tassel = group(hat, 0.701, 0.355, 0.385);
  bead(tassel, m.dark, 0, -0.012, 0, 0.048);
  turned(tassel, m.dark, [
    [0, -0.29],
    [0.11, -0.29],
    [0.097, -0.246],
    [0.041, -0.026],
    [0, -0.018],
  ]);
  band(tassel, m.gold, 0.051, -0.058, 0.019);
  for (let i = 0; i < 7; i++) {
    const a = (2 * PI * i) / 7;
    filament(tassel, m.slate, 0.008, [
      [0.05 * Math.sin(a), -0.079, 0.05 * Math.cos(a)],
      [0.105 * Math.sin(a), -0.29, 0.105 * Math.cos(a)],
    ]);
  }
  return { head, tassel };
}

function torsoModel(body, m) {
  const core = group(body, 0, -1.25, 0);
  mesh(core, shell(core, 1.006, 1.27, 0.786, 0.83, 0.79, 60), m.body);
  turned(body, m.slate, [
    [0.4, -0.05],
    [0.38, 0.41],
  ]);
  band(body, m.gold, 0.403, 0.103, 0.034);
  // Le plastron épouse la courbure du thorax, jusque sous le col.
  const collar = group(body, 0, 0.01, 0);
  for (const sign of [-1, 1]) {
    const curve = [
      [0.342, 0.04, -0.06],
      [0.65, -0.206, 0.147],
      [0.604, -0.354, 0.398],
      [0.32, -0.64, 0.676],
      [0, -0.929, 0.773],
    ];
    const stripe = curve.map(([x, y, z]) => [sign * x, y, z]);
    filament(collar, m.green, 0.099, stripe);
    filament(
      collar,
      m.gold,
      0.014,
      stripe.map(([x, y, z]) => [x, y - 0.049, z + 0.087]),
    );
  }
  const badge = group(body, 0, -0.948, 0.927);
  mesh(badge, new T.CylinderGeometry(0.3, 0.3, 0.069, 64), m.gold).rotation.x = PI / 2;
  mesh(badge, new T.CylinderGeometry(0.256, 0.256, 0.09, 64), m.red).rotation.x = PI / 2;
  mesh(badge, new T.TorusGeometry(0.251, 0.01, 8, 40), m.garnet, 0, 0, 0.046);
  for (let i = 0; i < 5; i++) {
    const a = (2 * PI * i) / 5,
      b = a + (4 * PI) / 5;
    const v = (t) => [0.19 * Math.sin(t), 0.19 * Math.cos(t), 0.059];
    filament(badge, m.gold, 0.018, [v(a), v(b)]);
    bead(badge, m.gold, ...v(a), 0.018);
  }
}

// Même chaîne cinématique pour chaque côté. La symétrie respecte la
// perspective du passager, indépendamment du sens de lecture du texte.
function armModel(parent, m, side) {
  const body = group(parent);
  body.scale.x = side;
  const shoulder = group(body, 1.02, -0.594, -0.04);

  bead(shoulder, m.slate, -0.083, 0.055, -0.055, 0.344);
  mesh(shoulder, shell(shoulder, 0.349, 0.653, 0.391, 0.825, 0.9), m.white, 0, -0.306);
  const elbow = group(body, 1.604, -1.29, 0.169);
  bead(elbow, m.slate, 0, 0, 0, 0.269);
  turned(elbow, m.white, [
    [0.14, -0.246],
    [0.215, -0.222],
    [0.284, -0.148],
    [0.328, -0.035],
    [0.332, 0.225],
    [0.255, 1.124],
    [0.241, 1.152],
    [0, 1.154],
  ]);
  band(elbow, m.green, 0.265, 1.019, 0.043);
  band(elbow, m.gold, 0.266, 0.94, 0.014);
  band(elbow, m.slate, 0.231, 1.141, 0.016);

  const hand = group(body);
  bead(hand, m.dark, 0, 0.012, 0, 0.194);
  mesh(hand, shell(hand, 0.401, 0.371, 0.204, 0.686, 0.69), m.white, 0, 0.371, 0.018);
  mesh(hand, shell(hand, 0.375, 0.347, 0.184, 0.665, 0.75), m.slate, 0, 0.421, -0.062);
  const fingers = [];
  for (let i = 0; i < 4; i++) {
    const size = [0.945, 1, 0.915, 0.748][i];
    const base = group(
      hand,
      [-0.292, -0.092, 0.108, 0.3][i],
      0.69 - [0.021, 0, 0.023, 0.067][i],
      0,
    );
    const digit = group(base);
    digit.scale.y = size;
    bead(digit, m.slate, 0, 0.017, 0, 0.09);
    mesh(digit, shell(digit, 0.091, 0.172, 0.116, 0.658, 0.832, 22), m.white, 0, 0.192);
    bead(digit, m.dark, 0, 0.369, 0, 0.08);
    const tip = group(digit, 0, 0.372);
    mesh(tip, shell(tip, 0.09, 0.157, 0.109, 0.78, 0.85, 22), m.white, 0, 0.16);
    fingers.push({ base, digit, tip });
  }
  const thumbBase = group(hand, -0.275, 0.254, 0.033);
  const thumb = group(thumbBase);
  mesh(thumb, shell(thumb, 0.14, 0.222, 0.149, 0.83, 0.9, 28), m.white, 0, 0.161);
  bead(thumb, m.slate, 0, 0.364, 0, 0.104);
  const thumbTip = group(thumb, 0, 0.36);
  mesh(thumbTip, shell(thumbTip, 0.111, 0.165, 0.123, 0.764, 0.97, 28), m.white, 0, 0.164);

  const up = new T.Vector3(0, 1, 0),
    reach = new T.Vector3();
  return ({ wave, point, relax, listen = 0, below, rest, heart, clap, beat, present }) => {
    // Les articulations conservent la longueur réelle de l'avant-bras.
    // Au repos le poignet descend devant le buste, pas à travers celui-ci.
    const armsIn = clap + heart;
    const lift = Math.sin(rest * PI);
    elbow.position.set(
      1.604 - 0.134 * point + 0.326 * below - 0.205 * rest - 0.515 * armsIn + 0.085 * beat + 0.15 * listen,
      -1.29 + 0.498 * point + 0.216 * below - 0.11 * rest + 0.24 * armsIn + 0.21 * listen,
      0.169 + 0.46 * point - 0.297 * below + 0.56 * armsIn,
    );
    reach.subVectors(shoulder.position, elbow.position).normalize();
    shoulder.quaternion.setFromUnitVectors(up, reach);
    reach
      .set(
        0.57 +
          wave * 0.075 -
          0.18 * listen -
          point * 0.287 -
          1.033 * below -
          0.48 * rest -
          0.28 * lift -
          1.425 * armsIn -
          0.32 * present +
          0.22 * beat,
        1.235 +
          wave * 0.055 -
          relax * 0.51 -
          point * 0.24 -
          0.57 * below -
          2.45 * rest -
          0.75 * clap -
          1.055 * heart -
          0.95 * present,
        0.6 +
          point * 0.38 -
          0.155 * below +
          0.3 * lift -
          0.52 * rest +
          0.13 * clap -
          0.06 * heart +
          0.36 * present,
      )
      .normalize();
    elbow.quaternion.setFromUnitVectors(up, reach);
    hand.position.copy(elbow.position).addScaledVector(reach, 1.236);
    hand.rotation.set(
      0.055 + 0.62 * present,
      -0.117 + point * 0.063 - 1.42 * clap + 0.11 * beat - 0.8 * lift - 0.53 * listen,
      -0.18 +
        wave * 0.28 -
        1.109 * point +
        0.28 * listen +
        3.919 * below -
        2.68 * rest +
        1.48 * heart -
        0.74 * present +
        0.18 * clap,
    );
    for (const [i, { base, digit, tip }] of fingers.entries()) {
      const curl = (i === 0 ? 0 : point) + 0.19 * rest + 0.08 * present + 0.18 * listen;
      base.rotation.z = [0.141, 0.037, -0.058, -0.194][i] * (1 - point);
      digit.rotation.x = 0.026 + i * 0.05 + curl * 1.48;
      tip.rotation.x = 0.118 + curl * 1.27;
    }
    thumbBase.rotation.z = 1.079 - 0.68 * point;
    thumb.rotation.x = 0.38 + 0.943 * point;
    thumbTip.rotation.z = -0.475 - 0.7 * point;
    thumbTip.rotation.x = 0.12 + 0.32 * point;
  };
}

function finishes() {
  return {
    face: paint(0x162638, 0, 0, 0, true),
    dark: paint(0x172332, 0.17),
    slate: paint(0x405060, 0.46, 0.25),
    dome: paint(0xfff9f0, 0.47, 0, -2),
    white: paint(0xfff9f0, 0.42),
    body: paint(0xfff9f0, 0.47, 0, -1),
    edge: paint(0x92a4ab, 0.46, 0.53),
    green: paint(0x00765d, 0.312, 0.23),
    gold: paint(0xffb548, 0.7, 0.908),
    red: paint(0xe41634, 0.226, 0, 0.24),
    garnet: paint(0x89122a, 0.11),
  };
}

// Le rendu hors ligne du personnage qui marche réutilise exactement le modèle de la borne.
export { armModel, bead, band, finishes, group, headModel, mesh, paint, shell, torsoModel };

export function createAvatar(canvas) {
  const renderer = new T.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    powerPreference: "low-power",
  });
  renderer.setClearColor(0, 0);
  // Laisser le traitement des images caméra et les paquets de voix passer
  // avant une nouvelle animation si le dessin précédent reste en attente.
  const gl = renderer.getContext();
  let fence;
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const compact = info && /swiftshader|llvmpipe|software rasterizer|microsoft basic render/i.test(
    gl.getParameter(info.UNMASKED_RENDERER_WEBGL),
  );
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-2.6, 2.6, 2.6, -2.6, 0.1, 40);
  camera.position.set(0.45, 0.82, 12);
  const materials = finishes();
  scene.userData.compact = compact;
  const body = group(scene);
  torsoModel(body, materials);
  const { head, tassel } = headModel(body, materials);
  const armRight = armModel(body, materials, 1);
  const armLeft = armModel(body, materials, -1);
  const led = materials.face.uniforms;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  // Le dialogue de scan place le lecteur sous le robot sur écran étroit.
  const stacked = matchMedia("(max-width: 800px), (max-aspect-ratio: 4/5)");
  let state = "idle",
    zone = null,
    seated = 0,
    attentive = 0,
    speaking = false,
    voiceLevel = null,
    mouthEnvelope = 0,
    mouthPeak = 0.02,
    changedAt = 0,
    transitionUntil = 0,
    frame = 0,
    point = 0,
    below = 0,
    lean = 0,
    look = 0,
    intersects = true,
    active = false;
  const gestures = { idle: 0, left: 0, right: 0, heart: 0, clap: 0, cheer: 0, present: 0 };
  const poses = Object.keys(gestures);
  let last = 0,
    time = 0,
    closed = false,
    slow = 0,
    maxPixels = compact ? 320 : 1100,
    wave = 0;
  function draw(now) {
    if (!active) return;
    const gap = now - last;
    const dt = Math.min(0.1, gap / 1000);
    // Un rendu logiciel de la pose d’écoute en boucle peut bloquer la
    // prochaine image du capteur. Garder la dernière pose 3D entre les gestes.
    const settling = compact && !speaking && !["wave", "clap", "cheer", "talk"].includes(state);
    const hold = settling && now >= transitionUntil;
    if (!reduce.matches && !hold) frame = requestAnimationFrame(draw);
    const waiting = zone === "away" && seated > 0.99;
    const idleFrame = state === "idle" && !speaking;
    const interval = compact
      ? (idleFrame || state === "listen" || state === "think" ? 300 : 140)
      : idleFrame ? (waiting ? 100 : 40) : 16;
    if (gap < interval && !reduce.matches && !hold && last !== 0) return;
    if (fence) {
      if (!reduce.matches && !hold && gl.clientWaitSync(fence, 0, 0) === gl.TIMEOUT_EXPIRED) return;
      gl.deleteSync(fence);
      fence = null;
    }
    // Une carte intégrée peut saturer au rendu Retina. Ajuster la résolution
    // après plusieurs images lentes, jamais à la suite d'un seul à-coup.
    if (!reduce.matches && last && maxPixels > 224) {
      slow = gap > Math.max(interval + 35, 65) && gap < 1800 ? slow + 1 : Math.max(0, slow - 1);
      if (slow >= 6) {
        slow = 0;
        maxPixels = Math.max(224, Math.round(Math.min(maxPixels, Math.max(canvas.width, canvas.height)) * 0.78));
        resize();
      }
    }
    last = now;
    time += dt;
    const t = reduce.matches ? 0 : time;
    const age = t - changedAt;
    // Un appareil lent doit pouvoir lever la main avant le palier suivant.
    const elapsed = Math.min(0.45, gap / 1000);
    const fade = reduce.matches || hold ? 1 : 1 - Math.exp(-elapsed * 7.6);
    for (const name of poses) {
      gestures[name] += (Number(state === name) - gestures[name]) * fade;
    }
    const { idle, left, right, heart, clap, cheer, present } = gestures;
    const horizontal = left + right;
    const turn = right - left;
    const beat = clap * (0.5 + 0.5 * Math.cos(age * 13));
    const celebrate = cheer * Math.sin(age * 8.6);
    const isPoint = state === "point",
      listen = state === "listen",
      think = state === "think";
    point += (Number(isPoint) - point) * fade;
    below += (Number(isPoint && stacked.matches) - below) * fade;
    lean += (Number(listen) - lean) * fade;
    look += (Number(think) - look) * fade;
    // À distance, le robot salue depuis sa position basse. Il redresse
    // le buste avant de se pencher légèrement vers son interlocuteur.
    const resting = (zone === "away" || zone === "far") && (state === "idle" || state === "wave");
    const approachFade = reduce.matches || hold ? 1 : 1 - Math.exp(-elapsed * 5.4);
    seated += (Number(resting) - seated) * approachFade;
    attentive += (Number(zone === "near") - attentive) * approachFade;
    const delight = zone === "middle" ? 1 : zone === "near" ? 0.7 : zone === "far" ? 0.25 : 0;
    led.delight.value += (delight - led.delight.value) * approachFade;
    const target =
      state === "wave" && !reduce.matches
        ? Math.sin(age * 9.4) * Math.min(1, age * 5, Math.max(0, (2.24 - age) * 2))
        : 0.085 * Math.sin(t * 1.69) * (1 - point);
    wave += (target - wave) * (reduce.matches ? 1 : 1 - Math.exp(-dt * 27));
    const breath = Math.sin(t * 1.92),
      drift = Math.sin(0.91 * t);
    body.position.y = 0.028 * breath + 0.06 * celebrate - 0.058 * heart - 0.44 * seated;
    body.position.x =
      -0.048 * point + 0.42 * (idle + horizontal + clap + cheer + present + heart) - 0.31 * turn;
    body.rotation.y = 0.145 * turn;
    body.scale.setScalar(1 - 0.105 * (horizontal + cheer + present) - 0.095 * seated);

    head.rotation.set(
      0.017 +
        0.019 * Math.sin(1.5 * t) +
        0.036 * point -
        0.073 * look +
        0.147 * below +
        0.195 * heart +
        0.03 * beat -
        0.044 * celebrate +
        0.062 * attentive,
      0.078 + 0.04 * drift + 0.181 * point - 0.245 * below + 0.22 * turn - 0.041 * attentive,
      -0.034 +
        0.032 * drift +
        0.042 * wave -
        0.129 * lean +
        0.097 * look -
        0.086 * heart +
        0.052 * celebrate,
      "ZXY",
    );
    head.position.y = 1.391 + 0.029 * breath + 0.057 * lean;
    tassel.rotation.z = 0.105 + 0.065 * drift - 0.129 * wave;
    led.blink.value = reduce.matches || hold
      ? 1
      : 1 - 0.897 * Math.pow(Math.max(0, Math.cos(t * 1.923 + 1.2)), 164);
    led.gaze.value.set(
      0.053 * drift + 0.146 * point - 0.145 * below + 0.14 * turn,
      -0.018 * point -
        0.112 * below +
        0.104 * look +
        0.024 * breath -
        0.084 * heart +
        0.049 * cheer,
    );
    if (speaking && voiceLevel && !reduce.matches) {
      // Voix temps réel : ouvrir la bouche selon l'énergie réelle, relative au pic récent.
      const rms = voiceLevel();
      mouthPeak = Math.max(rms, mouthPeak * 0.992);
      mouthEnvelope += (rms - mouthEnvelope) * (rms > mouthEnvelope ? 0.9 : 0.5);
      led.mouth.value = Math.min(1, Math.max(0, (mouthEnvelope / Math.max(mouthPeak, 0.02) - 0.15) * 1.3));
    } else {
      led.mouth.value =
        (speaking || state === "talk") && !reduce.matches
          ? 0.53 + 0.34 * Math.sin(t * 17.6) + 0.117 * Math.cos(t * 9.41)
          : 0;
    }
    armRight({
      wave: wave + 0.54 * celebrate,
      point: point + right,
      relax: look,
      listen: lean,
      below,
      rest: idle + left,
      heart,
      clap,
      beat,
      present,
    });
    armLeft({
      wave: 0.54 * celebrate,
      point: left,
      relax: 0,
      below: 0,
      rest: 1 - left - clap - cheer - present,
      heart: 0,
      clap,
      beat,
      present,
    });

    renderer.render(scene, camera);
    if (!reduce.matches && !hold) fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
  }
  function schedule() {
    cancelAnimationFrame(frame);
    active =
      intersects &&
      !closed &&
      !document.hidden &&
      canvas.clientWidth > 0 &&
      canvas.clientHeight > 0;
    if (active) {
      transitionUntil = performance.now() + (state === "listen" || state === "think" ? 0 : 460);
      frame = requestAnimationFrame(draw);
    }
  }
  function resize() {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (w && h) {
      const scale = Math.min(devicePixelRatio, 2, maxPixels / Math.max(w, h));
      renderer.setSize(Math.round(w * scale), Math.round(h * scale), false);
      const halfY = Math.min(2.87, Math.max(2.666, (2.6 * h) / w));
      camera.top = halfY;
      camera.bottom = -halfY;
      camera.left = (-halfY * w) / h;
      camera.right = (halfY * w) / h;
      camera.position.y = 3.486 - halfY;
      camera.updateProjectionMatrix();
    }
    schedule();
  }
  const visibility = new IntersectionObserver(([entry]) => {
    intersects = entry.isIntersecting;
    schedule();
  });
  const sizes = new ResizeObserver(resize);
  visibility.observe(canvas);
  sizes.observe(canvas);
  document.addEventListener("visibilitychange", schedule);
  reduce.addEventListener("change", schedule);
  stacked.addEventListener("change", schedule);
  canvas.addEventListener("webglcontextrestored", schedule);
  resize();
  return {
    setApproach(next) {
      if (closed || zone === next) return;
      zone = next;
      schedule();
    },
    // La synthèse peut coïncider avec le salut ou le geste de scan.
    setSpeaking(enabled, level = null) {
      if (closed) return;
      voiceLevel = enabled && typeof level === "function" ? level : null;
      if (speaking === Boolean(enabled)) return;
      speaking = Boolean(enabled);
      if (compact) schedule();
    },
    setState(name) {
      if (closed) return;
      state = name;
      changedAt = time;
      schedule();
    },
    dispose() {
      if (closed) return;
      closed = true;
      schedule();
      sizes.disconnect();
      visibility.disconnect();
      document.removeEventListener("visibilitychange", schedule);
      reduce.removeEventListener("change", schedule);
      stacked.removeEventListener("change", schedule);
      canvas.removeEventListener("webglcontextrestored", schedule);
      scene.traverse((o) => o.geometry?.dispose());
      Object.values(materials).forEach((m) => m.dispose());
      if (fence) gl.deleteSync(fence);
      renderer.dispose();
    },
  };
}
