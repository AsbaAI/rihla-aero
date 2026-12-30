const tourLanguages = ["fr", "en", "ar", "es", "ary-MA"];

// Ces repères appartiennent uniquement au décor de démonstration. La galerie
// est réfléchie sur les virages à gauche, indépendamment de la langue.
function landmark(leg) {
  if (leg.turn !== "straight")
    return leg.to.startsWith("gate.") || ["poi.cafe", "node.east", "node.checkin"].includes(leg.to) ? null : "cafe";
  if (leg.from === "node.b01" && leg.to === "poi.help") return "cross";
  return leg.to === "node.checkin" ? null : "crafts";
}

// Cadres sur une grille de 836 × 470. Ne pas réutiliser les textes et codes
// de porte illustratifs des références pour guider (notamment E3 sur la 03).
const cafe = ["02-galerie", 647, 112, 189, 160];
const boutique = ["02-galerie", 80, 182, 172, 95];
const desk = ["01-enregistrement", 0, 165, 164, 134];
const seating = ["03-embarquement", 510, 16, 326, 315];
const tarmac = ["03-embarquement", 630, 80, 206, 118];
const palm = ["07-passage-est", 591, 103, 142, 176];
const arrivals = {
  "node.central": ["06-centre", 0, 0, 836, 316],
  "node.east": ["07-passage-est", 0, 102, 836, 210],
  "node.checkin": ["08-formalites", 90, 161, 656, 168],
  "node.hallA": ["09-galerie-a", 164, 78, 410, 254],
  "node.hallB": ["10-galerie-b", 0, 148, 836, 182],
  "poi.cafe": cafe,
  "poi.help": ["05-accueil", 173, 16, 429, 269],
  "poi.prayer": ["11-services", 0, 35, 231, 295],
  "poi.wc": ["11-services", 601, 41, 235, 259],
  "poi.train": ["12-gare", 453, 109, 383, 212],
};
function materialsFor(to) {
  const destination = arrivals[to] || arrivals[to.startsWith("gate.B") ? "node.hallB" : "node.hallA"];
  const lounge = to === "node.east" ? palm : seating;
  const counter = to === "node.checkin" ? desk : boutique;
  return { destination, lounge, counter, cafe, tarmac, palm };
}

function surface(width, height) {
  const image = document.createElement("canvas");
  image.width = width;
  image.height = height;
  return image;
}

// Une requête par fichier. Ne conserver que les petits cadrages en mémoire,
// jamais l'ensemble des panoramas décodés de 1,6 Mpx.
const textures = new Map();
const files = new Map();
const sourceRegions = new Set([boutique, desk, seating, tarmac, palm, ...Object.values(arrivals)]);
function loadMaterial([name]) {
  if (!files.has(name)) {
    const image = new Image();
    image.src = "/tour/cmn/" + name + ".webp";
    files.set(name, image.decode().then(() => {
      const sx = image.width / 836, sy = image.height / 470;
      for (const crop of sourceRegions) {
        if (crop[0] !== name) continue;
        const [, x, y, w, h] = crop;
        const tile = surface(Math.min(1050, w * 2), Math.min(540, h * 2));
        tile.getContext("2d").drawImage(image, x * sx, y * sy, w * sx, h * sy, 0, 0, tile.width, tile.height);
        textures.set(crop, tile);
      }
    }).catch(() => files.delete(name)));
  }
  return files.get(name);
}

const activeScene = new WeakMap();
const facades = new Map();
let pillar;

function gradient(ctx, width, colors) {
  const paint = ctx.createLinearGradient(0, 0, width, 0);
  colors.forEach((color, i) => paint.addColorStop(i / (colors.length - 1), color));
  return paint;
}

// Rosaces en laiton ajouré des frises et des chapiteaux.
function lattice(ctx, x, y, width, height, unit) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, width, height);
  ctx.clip();
  ctx.fillStyle = "#664427";
  ctx.fillRect(x, y, width, height);
  ctx.strokeStyle = "#ffdaa0";
  ctx.lineWidth = unit * .052;
  ctx.beginPath();
  for (let u = x; u <= x + width + unit; u += unit) {
    for (let v = y; v <= y + height + unit; v += unit) {
      for (let i = 0; i <= 16; i++) {
        const angle = i * Math.PI / 8;
        const r = unit * (i % 2 ? .31 : .55);
        const px = u + Math.cos(angle) * r, py = v + Math.sin(angle) * r;
        if (i) ctx.lineTo(px, py);
        else ctx.moveTo(px, py);
      }
    }
  }
  ctx.stroke();
  ctx.restore();
}

function columnTexture() {
  const image = surface(140, 860);
  const c = image.getContext("2d");
  const steel = gradient(c, 140, ["#675444", "#c2ad96", "#fffbeb", "#bda995", "#928273",
    "#988879", "#c3b5a6", "#ede9e4", "#d3d5d7", "#9a9389", "#66574b"]);
  c.fillStyle = steel;
  c.fillRect(0, 0, 140, 859);
  lattice(c, 0, 158, 140, 95, 35);
  c.globalAlpha = .27;
  c.fillRect(0, 158, 140, 95);
  c.globalAlpha = 1;
  for (const y of [1, 151, 254, 786, 835]) {
    c.fillStyle = "#6e5333";
    c.fillRect(0, y, 140, 7);
    c.fillStyle = "#ffe6b7";
    c.fillRect(0, y + 4, 140, 3);
  }
  return image;
}

// Maquette fictive. Projection perspective de surfaces 3D sur une toile de 1120
// de large. La vue d'origine mesure 490 de haut ; un écran vertical montre en
// plus le plafond et le sol, sans rien couper ni déformer.
const VIEW = 490, TALLEST = 1400;
export function sceneHeight(box) {
  const ratio = box?.clientWidth ? box.clientHeight / box.clientWidth : 0;
  return Math.round(Math.max(VIEW, Math.min(TALLEST, 1120 * ratio)) / 10) * 10;
}
function renderLeg(canvas, leg, locale, rtl, captions = true, marker = null, H = VIEW) {
  const gate = leg.to.slice(5),
    departure = leg.to.startsWith("gate.");
  const left = leg.turn === "left",
    straight = leg.turn === "straight",
    flip = left ? -1 : 1;
  const tr = (...strings) => strings[locale];
  const num = rtl ? "\u2066" + gate + "\u2069" : gate;
  const label = departure
    ? tr("Porte ", "Gate ", "بوابة ", "Puerta ", "البوابة ") + num
    : namesById[leg.to][locale];
  const caption = [
    tr("Suivez le balisage", "Follow the signs", "اتبع الإشارات", "Sigue las señales", "تبع العلامات"),
    straight
      ? tr("Tout droit", "Straight ahead", "إلى الأمام", "Todo recto", "نيشان")
      : left
        ? tr("Tournez à gauche", "Turn left", "انعطف يسارًا", "Gira a la izquierda", "دور على اليسر")
        : tr("Tournez à droite", "Turn right", "انعطف يمينًا", "Gira a la derecha", "دور على اليمين"),
    tr("Continuez tout droit", "Continue straight ahead", "تابع السير إلى الأمام",
      "Sigue todo recto", "كمّل نيشان"),
    label,
  ];
  const demo = tr("SIMULATION", "SIMULATION", "محاكاة", "SIMULACIÓN", "تجربة");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", [demo, label, ...caption].join(" · "));
  canvas.lang = tourLanguages[locale];
  const ctx = canvas.getContext("2d"),
    W = 1120,
    // Part ajoutée au-dessus de la vue d'origine. Le reste prolonge le sol.
    top = Math.round((H - VIEW) * .44),
    F = 705,
    pi = Math.PI;
  let camX, camZ, eye, cs, sn, cy;

  // Conserver le même cadrage en réduisant la surface à peindre sur téléphone.
  const width = canvas.parentElement?.clientWidth;
  const scale = width && width <= 540 ? .7 : 1;
  if (canvas.width !== W * scale) canvas.width = W * scale;
  if (canvas.height !== H * scale) canvas.height = H * scale;
  // Le guide marche dans la vue d'origine, quelle que soit la hauteur affichée.
  canvas.parentElement?.style.setProperty("--view-top", 100 * top / H + "%");
  canvas.parentElement?.style.setProperty("--view-height", 100 * VIEW / H + "%");
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  const g = (a, b, stops) => {
    const v = ctx.createLinearGradient(0, a, 0, b);
    stops.forEach((s, i) => v.addColorStop(i / (stops.length - 1), s));
    return v;
  };
  const ceiling = g(0, 230 + top, ["#bd9d7f", "#ebd4b8", "#96806d"]);
  const sky = g(60, 329 + top, ["#69b6dc", "#a2d6e7", "#f5ead0", "#b49679"]);
  const floor = g(208 + top, H, ["#c1a58b", "#f2dfc7", "#e0cdb4", "#b09984"]);
  function plane(points, color) {
    let src = [],
      out = [],
      l = true,
      r = true,
      a = true,
      b = true;
    for (let i = 0; i < points.length; i++) {
      const p = points[i],
        x = p[0] - camX,
        z = p[2] - camZ,
        u = x * cs - z * sn,
        v = x * sn + z * cs,
        y = p[1] - eye;
      src.push([u, y, v]);
      if (F * u >= -560 * v) l = false;
      if (F * u <= 560 * v) r = false;
      if (F * y <= cy * v) a = false;
      if (F * y >= (cy - H) * v) b = false;
    }
    if (l || r || a || b) return;
    let p = src[src.length - 1];
    for (const q of src) {
      if (q[2] > 0.15 !== p[2] > 0.15) {
        const t = (0.15 - p[2]) / (q[2] - p[2]);
        out.push([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]), 0.15]);
      }
      if (q[2] > 0.15) out.push(q);
      p = q;
    }
    if (out.length < 3) return;
    ctx.beginPath();
    for (const p of out) ctx.lineTo(560 + (flip * F * p[0]) / p[2], cy - (F * p[1]) / p[2]);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  }
  function project(p) {
    const x = p[0] - camX,
      z = p[2] - camZ,
      v = x * sn + z * cs;
    return v > 0.18 ? [560 + (flip * F * (x * cs - z * sn)) / v, cy - (F * (p[1] - eye)) / v, v] : null;
  }
  const arrows = [],
    ground = [],
    roof = [],
    walls = [],
    approach = [],
    turnSign = [],
    afterTurn = [],
    arrivalSign = [];
  function batch(list, x, z) {
    const draws = [];
    list.push({ x, z, draws });
    return (p, col) => draws.push([p, col]);
  }
  function flat(q, x, z, x2, z2, y, c) {
    q(
      [
        [x, y, z],
        [x2, y, z],
        [x2, y, z2],
        [x, y, z2],
      ],
      c,
    );
  }
  const G = batch(ground, 0, 0),
    C = batch(roof, 0, 0);
  flat(G, -8, -3, 43, 40, 0, floor);
  // Granit poli, joints et incrustations. Le couloir tourne autour de (5, 24).
  for (let x = -6; x <= 40; x += 1.5) flat(G, x, 0, x + .012, 35, 0, "#88746289");
  for (let z = 0; z <= 35; z += 1.5) flat(G, -6, z, 40, z + .012, 0, "#88746289");
  for (let k = 0; k < (straight ? 1 : 2); k++) {
    const point = (x, y, z) => (k ? [z, y, 29 - x] : [x, y, z]);
    const f = (q, x, z, X, Z, y, c) => q([point(x, y, z), point(X, y, z), point(X, y, Z), point(x, y, Z)], c);
    const from = k ? 6 : 0, to = k ? 40 : 35;
    f(C, -6.1, from, 6.1, to, 5.3, ceiling);
    for (let x = -6; x < 6; x += .16) f(C, x, from, x + .023, to, 5.29, "#6f51395a");
    for (const x of [-4.6, -2.8, 2.8, 4.6]) {
      f(C, x, from, x + .11, to, 5.26, "#7a5c43");
      f(C, x, from, x + .075, to, 5.22, "#fffce1");
    }
    for (let z = from; z < to - 3; z += 4) {
      f(C, -2.31, z, 2.31, z + 3.84, 5.27, "#856b55");
      f(C, -2.2, z + .1, 2.2, z + 3.72, 5.26, "#e0f3ff");
      for (const sign of [-1, 1]) {
        const x = sign * 2.2;
        for (const v of [z, z + 3.84])
          C([point(0, 5.22, z + 1.92), point(x, 5.22, v),
             point(x, 5.22, v + .12), point(0, 5.22, z + 2.04)], "#b3987c");
        f(C, x, z, x + .06, z + 3.8, 5.22, "#fce6c5");
        f(C, 3.1 * sign, z + .34, 4.26 * sign, z + .43, 5.2, "#fff9e7");
      }
      f(C, -.04, z, .04, z + 3.84, 5.21, "#b49b80");
      f(C, -2.2, z + 1.88, 2.2, z + 1.96, 5.21, "#b49b80");
      G([point(-6, 0, z), point(3.5, 0, z - 3.8), point(3.5, 0, z - 2), point(-6, 0, z + 2.3)], "#fff8da43");
      f(G, -1.85, z, 1.85, z + 2.8, 0, "#ffffff20");
    }
    for (const x of [-3.65, 3.45]) {
      const end = k ? 40 : straight ? 35 : 23;
      f(G, x, from, x + .2, end, 0, "#53483dec");
      f(G, x + .08, from, x + .12, end, 0, "#ddbe82");
    }
  }
  function path(s, offset = 0) {
    if (straight) return [offset, 0.03, s];
    const turn = Math.max(0, Math.min(pi / 2, (s - 24) / 5)),
      extra = Math.max(0, s - 24 - (5 * pi) / 2);
    return [
      5 - (5 - offset) * Math.cos(turn) + extra,
      0.03,
      Math.min(s, 24) + (5 - offset) * Math.sin(turn),
    ];
  }
  // Les chevrons sont des surfaces au sol. Trois épaisseurs conservent leur
  // silhouette sur les reflets, dans les virages et en vision monochrome.
  function chevron(mark, s, width, thickness, shift, color) {
    const base = s + shift;
    mark([path(base, -width), path(base + width), path(base, width),
       path(base + thickness, width), path(base + width + thickness),
       path(base + thickness, -width)], color);
  }
  for (let s = 2.6; s < (straight ? 33.3 : 65.1); s += 2.45) {
    const [x, , z] = path(s + .8);
    const mark = batch(arrows, x, z);
    chevron(mark, s, .94, .86, -.13, "#63151a76");
    chevron(mark, s, .92, .79, -.055, "#fffaf1");
    chevron(mark, s, .85, .57, .12, "#e00b24");
  }
  // Décor fictif, sans lien avec les offres ni les destinations du moteur de guidage.
  const shops = [
    ["ARGAN", "أركان", "#813a2b"],
    ["MÉDINA", "المدينة", "#065547"],
    ["MARJANE", "مرجان", "#154480"],
    ["CAFÉ ATLAS", "مقهى الأطلس", "#743619"],
    ["THÉ DU RIF", "شاي الريف", "#1b5044"],
    ["BAB FÈS", "باب فاس", "#853044"],
  ];
  const crops = materialsFor(leg.to);
  const column = (pillar ??= columnTexture());
  const placeholders = new Map();
  const columns = [];
  // Les vitrines et la destination sont des plans verticaux dans le volume
  // de la galerie. Les reflets prolongent chaque plan sous le dallage.
  function facade(x, z, dx, dz, w, style, index) {
    const q = batch(walls, x + w * dx / 2, z + w * dz / 2);
    const pt = (u, y) => [x + dx * u, y, z + dz * u];
    q({ a: pt(-.01, 5.32), b: pt(w + .01, 5.32), bottom: pt(0, 0), style, index }, null);
    if (style === "glass" || (style === "shop" && index % 2)) columns.push([x + dz * 1.13, 0, z - dx * 1.13]);
  }
  for (let i = 0; i < 7; i++) facade(-6, i * 5, 0, 1, 5, "glass", i);
  for (let i = 0; i < (straight ? 6 : 4); i++)
    facade(6, (i + 1) * 5.75, 0, -1, 5.75, "shop", i);
  if (straight) facade(-6, 35, 1, 0, 12, "exit", 0);
  else {
    for (let i = 0; i < 8; i++) facade(-6 + i * 5.75, 35, 1, 0, 5.75, "glass", i);
    for (let i = 0; i < 6; i++) facade(40 - i * (34 / 6), 23, -1, 0, 34 / 6, "shop", i);
    facade(40, 35, 0, -1, 12, "exit", 0);
  }

  function facadeTexture({ style, index }) {
    const shop = style === "shop", exit = style === "exit";
    const scenery = [crops.lounge, crops.palm, crops.tarmac][index % 3];
    const crop = shop ? (index === 3 ? crops.cafe : crops.counter) : exit ? crops.destination : scenery;
    const key = shop ? index + ":" + rtl + ":" + crop[0] : exit ? style : scenery;
    // Les façades déjà chargées sont communes à plusieurs étapes. La grande
    // vue d'arrivée et les solutions de repli restent propres à ce tronçon.
    const loaded = textures.has(crop);
    const panels = loaded && !exit ? facades : placeholders;
    if (panels.has(key)) return panels.get(key);
    const w = exit ? 1200 : 560, h = 532;
    const size = !loaded ? .25 : exit ? .8 : .5;
    const tile = surface(w * size, h * 2 * size), c = tile.getContext("2d");
    c.scale(size, size);
    const rect = (color, x, y, width, height) => {
      c.fillStyle = color;
      c.fillRect(x, y, width, height);
    };
    const photo = (crop, x, y, width, height) => {
      const img = textures.get(crop);
      if (img) c.drawImage(img, x, y, width, height);
    };
    const steel = gradient(c, w, ["#54483f", "#ddcdb7", "#594938", "#ebdfcd"]);
    const windows = c.createLinearGradient(0, 0, 0, h);
    windows.addColorStop(0, "#8ecde9");
    windows.addColorStop(.7, "#eaf8ff");
    windows.addColorStop(1, "#5a6769");
    rect(windows, 0, 0, w, h);
    if (shop) {
      const [name, ar, color] = shops[index % shops.length];
      rect("#846044", 0, 0, w, h);
      for (let x = 0; x < w; x += 12) rect("#d6b791", x, 0, 8, 85);
      if (loaded) lattice(c, 0, 83, w, 62, 42);
      rect(color, 0, 145, w, 84);
      rect("#ffe29d", 0, 224, w, 5);
      c.direction = rtl ? "rtl" : "ltr";
      c.fillStyle = "#fff9e4";
      c.font = "bold 55px Arial,sans-serif";
      c.textAlign = "center";
      c.fillText(rtl ? ar : name, w / 2, 204, w - 76);
      for (let i = 0; i < 5; i++) {
        rect("#435053", i * 112, 231, 107, 294);
        for (let j = 0; j < 4; j++) rect("#edc677", i * 112, 368 + j * 35, 107, 5);
      }
      photo(crop, 0, 230, w, 298);
      for (let x of [0, 164, 392, 551]) rect("#392e23", x, 230, 9, 300);
    } else if (exit) {
      const [, , , cw, ch] = crops.destination;
      const width = Math.min(w, Math.round(h * cw / ch));
      const height = Math.min(h, Math.round(w * ch / cw));
      const margin = (w - width) / 2;
      if (margin > 0) for (const x of [0, w - margin]) {
        photo(crops.lounge, x, 0, margin, h);
      }
      for (let i = 0; i < w; i += 100) rect("#504c4a", i, 0, 6, h);
      rect(steel, 0, 0, w, h - height);
      if (h - height > 30) lattice(c, 0, h - height - 45, w, 45, 45);
      photo(crops.destination, margin, h - height, width, height);
      for (const x of [margin - 36, w - margin]) {
        rect("#ca9451", x, 0, 36, h);
        lattice(c, x + 3, 0, 30, h, 30);
      }
    } else {
      photo(scenery, 0, 0, w, h);
      if (scenery === tarmac) {
        for (let i = 0; i < w; i += 140) rect("#3c3932", i, 0, 6, h);
        rect(steel, 0, 348, w, 7);
        rect("#665d51", 0, 488, w, 42);
      }
      rect("#deedff26", 0, 0, w, h);
      rect("#534939", 0, 0, 12, h);
      rect("#cfc3b4", 12, 0, 4, h);
      rect(steel, 0, 89, w, 8);
    }
    rect(steel, 0, h - 6, w, 6);
    // Le reflet est calculé une seule fois et s'estompe au loin.
    c.translate(0, h * 2);
    c.scale(1, -1);
    c.globalAlpha = exit ? .14 : .18;
    c.drawImage(tile, 0, 0, tile.width, tile.height / 2, 0, 0, w, h);
    const fade = c.createLinearGradient(0, 0, 0, h);
    fade.addColorStop(0, "#000");
    fade.addColorStop(1, "#0000");
    c.globalCompositeOperation = "destination-out";
    c.globalAlpha = .96;
    rect(fade, 0, 0, w, h);
    panels.set(key, tile);
    return tile;
  }
  function sign(group, x, z, rot, right, w) {
    const q = batch(group, x, z),
      pt = (a, y) => (rot ? [x, y, z - a] : [x + a, y, z]);
    for (let l of [-w * 0.37, w * 0.37])
      q([pt(l, 3.80), pt(l + 0.034, 3.80), pt(l + 0.034, 5.34), pt(l, 5.34)], "#193535");
    q([pt(-w / 2, 3.84), pt(w / 2, 3.84), pt(w / 2, 2.49), pt(-w / 2, 2.49)], "#102c32");
    q(
      { a: pt(-w / 2 + 0.06, 3.78), b: pt(w / 2 - 0.06, 3.78), bottom: pt(-w / 2 + 0.06, 2.55), right },
      null,
    );
  }
  sign(approach, 0, 20, 0, !straight, 6.7);
  // En simulation, suspendre à gauche le pictogramme du plan. Ce repère
  // ne change ni le trajet ni sa destination (le guichet Information).
  if (marker === "cross") {
    const suspended = batch(approach, -4.25, 20);
    const panel = (x, y, w, h, color) => suspended(
      [[x, y, 20], [x + w, y, 20], [x + w, y + h, 20], [x, y + h, 20]], color);
    panel(-4.29, 3.9, .08, 1.4, "#193535");
    panel(-5.05, 2.35, 1.6, 1.6, "#006345");
    panel(-4.96, 2.44, 1.42, 1.42, "#fffaf1");
    panel(-4.45, 2.55, .4, 1.2, "#006345");
    panel(-4.85, 2.95, 1.2, .4, "#006345");
  }
  if (straight) sign(arrivalSign, 0, 34.45, 0, false, 5.1);
  else {
    sign(afterTurn, 19, 29, 1, false, 6.7);
    sign(arrivalSign, 39.45, 29, 1, false, 5.1);
    const way = batch(turnSign, 0, 34.92);
    way(
      [
        [-1.82, 1.22, 34.9],
        [4.82, 1.22, 34.9],
        [4.82, 3.02, 34.9],
        [-1.82, 3.02, 34.9],
      ],
      "#102c32",
    );
    way(
      { a: [-1.75, 2.95, 34.86], b: [4.75, 2.95, 34.86], bottom: [-1.75, 1.29, 34.86], right: true },
      null,
    );
  }
  // Rendre la référence latine à part pour les moteurs qui inversent le code
  // de porte dans les textures arabes, même en présence des isolats Unicode.
  function legend(t, text, x, y, w) {
    if (!rtl || !departure || !text.endsWith(num)) {
      t.fillText(text, x, y, w);
      return;
    }
    const ar = text.slice(0, -num.length).trim(),
      space = t.measureText(" ").width;
    const a = t.measureText(ar).width,
      b = t.measureText(gate).width;
    t.save();
    t.translate(x, y);
    t.scale(Math.min(1, w / (a + b + space)), 1);
    t.direction = "rtl";
    t.fillText(ar, (b + space) / 2, 0);
    t.direction = "ltr";
    t.fillText(gate, -(a + space) / 2, 0);
    t.restore();
  }
  // Projection d’un plan vertical par bandes. Couper au plan proche avant la
  // division, sinon un pan entier de vitrine disparaît au passage de la caméra.
  function panel(o) {
    const a = left ? o.b : o.a, b = left ? o.a : o.b;
    const height = a[1] - o.bottom[1];
    const depth = p => (p[0] - camX) * sn + (p[2] - camZ) * cs;
    const da = depth(a), db = depth(b);
    if (da < .2 && db < .2) return;
    const lo = da < .2 ? (.2 - da) / (db - da) : 0;
    const hi = db < .2 ? (.2 - da) / (db - da) : 1;
    const point = t => project([a[0] + t * (b[0] - a[0]), a[1], a[2] + t * (b[2] - a[2])]);
    const A = point(lo), B = point(hi), width = B[0] - A[0];
    if (width < .5 || B[0] < 0 || A[0] > W) return;
    const im = o.style ? facadeTexture(o) : o.texture;
    const h = height * F * (o.style ? 2 : 1);
    if (Math.abs(A[2] - B[2]) < .01) {
      ctx.drawImage(im, A[0], A[1], width, h / A[2]);
      return;
    }
    const start = Math.max(0, A[0]), end = Math.min(W, B[0]);
    const tex = u => im.width * (lo + (hi - lo) * u * A[2] / (B[2] + u * (A[2] - B[2])));
    const step = o.style ? (o.style === "shop" ? 3.5 : 5) : 2;
    const bands = Math.ceil(scale * (end - start) / step);
    let sx = tex((start - A[0]) / width);
    for (let j = 0; j < bands; j++) {
      const x = start + (end - start) * j / bands;
      const x2 = start + (end - start) * (j + 1) / bands;
      const u = ((x + x2) / 2 - A[0]) / width;
      const sx2 = tex((x2 - A[0]) / width);
      ctx.drawImage(im, sx, 0, sx2 - sx, im.height, x, A[1] + (B[1] - A[1]) * u,
                    x2 - x + .6 / scale, h * ((1 - u) / A[2] + u / B[2]));
      sx = sx2;
    }
  }

  // Au début du coude, le mur intérieur (x = 6, z = 23) occulte encore
  // les chevrons et les colonnes de la seconde galerie.
  function drawCorridor() {
    draw(arrows);
    const visible = columns.filter(visibleFromCorner).map(project)
      .filter(p => p && p[0] > -100 && p[0] < W + 100);
    for (const [x, y, depth] of visible.sort((a, b) => b[2] - a[2])) {
      const scale = F / depth, w = scale * .86, h = scale * 5.36;
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(w, w * .24);
      const shade = ctx.createRadialGradient(0, 0, .22, 0, 0, 1.3);
      shade.addColorStop(0, "#231e18ab");
      shade.addColorStop(1, "#231a1100");
      ctx.fillStyle = shade;
      ctx.fillRect(-1.3, -1.3, 2.6, 2.6);
      ctx.restore();
      ctx.drawImage(column, x - w / 2, y - h, w, h);
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(1, -1);
      ctx.globalAlpha = .15;
      ctx.drawImage(column, -w / 2, -h, w, h);
      ctx.restore();
    }
  }
  function visibleFromCorner([x, , z]) {
    return straight || camZ >= 23 || x <= 6 || (x - camX) * (23 - camZ) <= (6 - camX) * (z - camZ);
  }
  function paintPanel(o) {
    if (o.style) return panel(o);
    if (!o.texture) {
      const el = (o.texture = document.createElement("canvas"));
      const t = el.getContext("2d");
      el.width = 1080;
      el.height = 248;
      const ink = "#ffda48";
      t.fillStyle = "#151d25";
      t.fillRect(0, 0, 1080, 248);
      t.strokeStyle = ink;
      t.fillStyle = ink;
      t.lineWidth = 13;
      t.lineJoin = "round";
      if (departure) {
        t.save();
        t.translate(122, 123);
        t.rotate(flip * 0.61);
        t.beginPath();
        t.moveTo(-12, -30);
        t.bezierCurveTo(-17, -123, 17, -123, 12, -30);
        for (const [x, y] of [
          [92, 17],
          [92, 37],
          [11, 13],
          [8, 65],
          [35, 84],
          [35, 95],
          [0, 86],
          [-35, 95],
          [-35, 84],
          [-8, 65],
          [-11, 13],
          [-92, 37],
          [-92, 17],
        ])
          t.lineTo(x, y);
        t.closePath();
        t.fill();
        t.restore();
      } else {
        t.beginPath();
        t.arc(103, 124, 68, 0, 2 * pi);
        t.stroke();
        t.fillRect(90, 120, 25, 52);
        t.fillRect(90, 78, 25, 25);
      }
      t.direction = rtl ? "rtl" : "ltr";
      t.textAlign = "center";
      t.font = "bold " + (departure ? 134 : 112) + "px Arial,sans-serif";
      legend(t, label, 534, 166, 598);
      t.save();
      t.translate(958, 124);
      t.rotate(o.right ? (left ? pi : 0) : -pi / 2);
      t.lineWidth = 26;
      t.beginPath();
      t.moveTo(-70, 0);
      t.lineTo(66, 0);
      t.moveTo(0, -67);
      t.lineTo(67, 0);
      t.lineTo(0, 67);
      t.stroke();
      t.restore();
    }
    panel(o);
  }
  function draw(list, sort) {
    if (sort) list.sort((a, b) => (b.x - a.x) * sn + (b.z - a.z) * cs);
    for (const part of list) {
      if (list === arrows && !visibleFromCorner([part.x, 0, part.z])) continue;
      for (const [p, c] of part.draws) {
        if (c) plane(p, c);
        else paintPanel(p);
      }
    }
  }
  let lastProgress;
  const pending = Object.values(crops).filter(crop => !textures.has(crop));
  activeScene.set(canvas, paint);
  paint.ready = Promise.all(pending.map(loadMaterial)).then(() => {
    if (!pending.length) return;
    placeholders.clear();
    // Une arrivée tardive ne doit jamais afficher un ancien trajet, même
    // après un aller-retour entre deux étapes ou une pause.
    if (canvas.isConnected && activeScene.get(canvas) === paint && lastProgress !== undefined)
      paint(lastProgress);
  });
  function paint(progress) {
    const t = progress,
      ratio = t < 0.09 ? (t * t) / 0.18 : t > 0.91 ? 0.91 - ((1 - t) * (1 - t)) / 0.18 : t - 0.045;
    const s = 3 + (ratio / 0.91) * (straight ? 22 : 24 + (5 * pi) / 2 + 25 - 3),
      loc = path(s);
    lastProgress = progress;
    camX = loc[0];
    camZ = loc[2];
    eye = 1.60 + 0.007 * Math.sin(s * 2) * Math.sin(pi * t);
    const ahead = path(s + 3.8);
    const h = Math.atan2(ahead[0] - camX, ahead[2] - camZ);
    sn = Math.sin(h);
    cs = Math.cos(h);
    cy = top + 217 + 8 * t - 18 * Math.max(0, 1 - Math.abs(s - 28) / 7);
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);
    draw(ground);
    draw(roof);
    draw(walls, true);
    drawCorridor();
    // Un seul panneau pour l'étape, même quand deux portiques s'alignent.
    if (camZ < 13) draw(approach);
    else if (!straight && sn <= .68) draw(turnSign);
    else if (!straight && camX < 12) draw(afterTurn);
    else draw(arrivalSign);
    if (!captions) return;
    if (captions === "demo") return drawDemo();
    const text = caption[progress > 0.91 ? 3 : s < 14 ? 0 : t <= .50 || straight ? 1 : 2];
    ctx.save();
    ctx.direction = rtl ? "rtl" : "ltr";
    ctx.textAlign = "center";
    ctx.fillStyle = "rgba(16,44,50,.91)";
    ctx.fillRect(23, 20, 320, 52);
    ctx.fillStyle = "#c1f885";
    ctx.fillRect(23, 68, 320 * progress, 4);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 23px Arial, sans-serif";
    legend(ctx, text, 183, 54, 292);
    ctx.restore();
    drawDemo();
  }
  function drawDemo() {
    ctx.save();
    ctx.direction = rtl ? "rtl" : "ltr";
    ctx.textAlign = "center";
    ctx.fillStyle = "#102c32";
    ctx.fillRect(894, 20, 203, 33);
    ctx.fillStyle = "#c1f885";
    ctx.font = "bold 16px Arial,sans-serif";
    ctx.fillText(demo, 995, 43, 180);
    ctx.restore();
  }
  return paint;
}

const namesById = {
  "node.central": ["Centre", "Central passage", "الممر الأوسط", "Centro", "الوسط"],
  "node.checkin": ["Formalités", "Check-in", "التسجيل", "Facturación", "التسجيل"],
  "node.east": ["Passage Est", "East passage", "الممر الشرقي", "Este", "الشرق"],
  "node.hallA": ["Galerie A", "Hall A", "قاعة A", "Sala A", "القاعة A"],
  "node.hallB": ["Galerie B", "Hall B", "قاعة B", "Sala B", "القاعة B"],
  "poi.cafe": ["Café", "Café", "المقهى", "Cafetería", "القهوة"],
  "poi.help": ["Information", "Information", "الاستقبال", "Información", "الاستعلامات"],
  "poi.prayer": ["Salle de prière", "Prayer room", "قاعة الصلاة", "Sala de oración", "المصلّى"],
  "poi.train": ["Gare", "Train station", "المحطة", "Estación de tren", "محطة التران"],
  "poi.wc": ["Toilettes", "Restrooms", "المراحيض", "Aseos", "الطواليط"],
};

// Même cadence pour les films du catalogue et la visite interactive.
// Les secondes de présentation sont indépendantes des minutes de marche.
function routeTimeline(steps, fps) {
  const arrival = 2 * fps;
  const total = (12 + 5 * (steps.length - 1)) * fps;
  const turns = steps.map((s) => (s.turn === "straight" ? 0 : fps));
  const travel = total - arrival - turns.reduce((sum, n) => sum + n, 0);
  const base = Math.floor(travel / steps.length);
  const extra = travel % steps.length;
  const durations = turns.map((bonus, i) => base + bonus + (i < extra ? 1 : 0));
  durations[durations.length - 1] += arrival;
  return { total, arrival, durations };
}

function cameraAt(legs, timeline, index, frame) {
  const final = index === legs.length - 1;
  const travel = timeline.durations[index] - (final ? timeline.arrival : 0);
  // Freiner dans le virage, puis laisser deux secondes pour lire le dernier panneau.
  const t = frame >= travel
    ? 0.96 + 0.04 * (frame - travel + 1) / timeline.arrival
    : ((final ? 0.96 : 1) * frame) / (travel - 1);
  return legs[index].turn === "straight" ? t : t + 0.065 * Math.sin(2 * Math.PI * t);
}

// Chaque tronçon est une scène pédagogique indépendante. La maquette ne décrit
// ni les distances réelles ni le plan d'un aéroport existant.
export function mountTour(container, payload, lang = "fr", onStep = () => {}, resume, simulated = false) {
  const code = lang === "ma" || lang === "ary" ? "ary-MA" : lang;
  const i = Math.max(0, tourLanguages.indexOf(code));
  const rtl = code === "ar" || code === "ary-MA";
  const tr = (...labels) => labels[i];
  const steps = payload.steps;
  if (
    !steps?.length ||
    steps.length + 1 !== payload.node_ids.length ||
    !steps.every(
      (s, n) =>
        s.from === payload.node_ids[n] &&
        s.to === payload.node_ids[n + 1] &&
        (Object.hasOwn(namesById, s.to) || /^gate\.[AB][0-9]{2}$/.test(s.to)) &&
        ["straight", "left", "right"].includes(s.turn),
    )
  ) {
    container.textContent = tr("Aperçu indisponible", "Preview unavailable", "العرض غير متاح",
      "Vista no disponible", "هاد العرض ما متوفرش");
    return () => {};
  }
  const fps = 24;
  const timeline = routeTimeline(steps, fps);
  const canvas = document.createElement("canvas"),
    controls = document.createElement("div");
  controls.lang = tourLanguages[i];
  controls.dir = rtl ? "rtl" : "ltr";
  controls.style.cssText = "display:flex;align-items:center;gap:8px;padding-block:7px;flex-wrap:wrap";
  canvas.style.cssText = "width:100%;height:100%;object-fit:cover;display:block;border-radius:14px";
  const scene = document.createElement("div");
  scene.className = "tourScene";
  scene.append(canvas);
  container.replaceChildren(scene, controls);
  let index = 0,
    t = 0,
    last = 0,
    lastPaint = 0,
    frame = 0,
    height,
    paint;
  let playing = resume ? resume.playing : !matchMedia("(prefers-reduced-motion: reduce)").matches;
  function button(text, action) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    b.className = "minor";
    b.onclick = action;
    b.style.cssText = "padding:8px 14px;min-height:42px;font-size:14px";
    controls.append(b);
    return b;
  }
  const prev = button(tr("Précédent", "Back", "السابق", "Anterior", "اللي فات"), () => show(index - 1));
  const play = button("", () => {
    if (t === 1 && index === steps.length - 1) {
      playing = true;
      show(0);
    } else {
      playing = !playing;
      last = 0;
      sync();
    }
  });
  const next = button(tr("Suivant", "Next", "التالي", "Siguiente", "اللي جاي"), () => show(index + 1));
  const readout = document.createElement("strong");
  readout.style.cssText = "margin-inline-start:auto;font-size:14px";
  controls.append(readout);
  function sync() {
    cancelAnimationFrame(frame);
    report();
    play.textContent = playing
      ? tr("Pause", "Pause", "توقف", "Pausa", "وقّف")
      : t === 1 && index === steps.length - 1
        ? tr("Revoir", "Replay", "إعادة", "Volver a ver", "عاود شوف")
        : tr("Lecture", "Play", "تشغيل", "Reproducir", "شغّل");
    prev.disabled = index === 0;
    next.disabled = index === steps.length - 1;
    if (playing) frame = requestAnimationFrame(tick);
  }
  function report() {
    const current = t * (timeline.durations[index] - 1);
    reportFrame(steps, timeline, index, current, playing, onStep, simulated, i);
  }
  function show(n, progress = 0) {
    index = n;
    t = progress;
    last = 0;
    const leg = steps[index],
      name = namesById[leg.to]?.[i] || leg.to.slice(5);
    readout.textContent = index + 1 + " / " + steps.length + " · " + name;
    height = sceneHeight(scene);
    paint = renderLeg(canvas, leg, i, rtl, true, simulated ? landmark(leg) : null, height);
    paint(cameraAt(steps, timeline, index, t * (timeline.durations[index] - 1)));
    sync();
  }
  function tick(now) {
    if (!canvas.isConnected || !playing) return;
    const frames = timeline.durations[index];
    if (last && !document.hidden)
      t = Math.min(1, t + (Math.min(100, now - last) * fps) / (1000 * frames));
    last = now;
    if (now - lastPaint >= 40 || t === 1) {
      paint(cameraAt(steps, timeline, index, t * (frames - 1)));
      report();
      lastPaint = now;
    }
    if (t === 1) {
      if (index < steps.length - 1) show(index + 1);
      else {
        playing = false;
        sync();
        container.dispatchEvent(new Event("routecomplete"));
      }
    } else frame = requestAnimationFrame(tick);
  }
  show(resume?.index ?? 0, resume?.t);
  // Rotation du téléphone, plein écran : recadrer sans changer d'étape.
  const resize = new ResizeObserver(() => {
    if (!canvas.isConnected || sceneHeight(scene) === height) return;
    height = sceneHeight(scene);
    paint = renderLeg(canvas, steps[index], i, rtl, true, simulated ? landmark(steps[index]) : null, height);
    paint(cameraAt(steps, timeline, index, t * (timeline.durations[index] - 1)));
  });
  resize.observe(scene);
  const stop = () => {
    playing = false;
    resize.disconnect();
    cancelAnimationFrame(frame);
    container.replaceChildren();
  };
  stop.position = () => ({ index, t, playing });
  stop.pause = () => {
    playing = false;
    sync();
  };
  return stop;
}

// Même seuil de sortie du virage et même arrêt que dans tools/guidage/footer.js.
function reportFrame(steps, timeline, index, frame, playing, onStep, simulated, locale) {
  const leg = steps[index].turn;
  const camera = cameraAt(steps, timeline, index, frame);
  const remaining = timeline.durations[index] - 1 - frame;
  const arrival = index === steps.length - 1 && remaining <= timeline.arrival - 1
    ? Math.max(0, 1 - remaining / (timeline.arrival - 1)) : null;
  const turn = arrival !== null ? "arrival" : camera > .5 ? "straight" : leg;
  const marker = simulated && turn === leg ? landmark(steps[index]) : null;
  const sign = simulated ? namesById[steps[index].to]?.[locale] : null;
  onStep(index, turn, playing, { leg, camera, frame: Math.floor(frame), arrival, marker, sign });
}

// Les films de la maquette sont exportés à 24 i/s. Les films opérateur n'ont
// pas de repères temporels vérifiés et ne doivent jamais employer cette horloge.
export function filmCues(steps, onStep, holder, lang = "fr", simulated = false) {
  const timeline = routeTimeline(steps, 24);
  // Remplacer le seul cadre central de la simulation, en conservant les
  // bandeaux et la synchronisation de la vidéo. Aucun film opérateur ici.
  const canvas = holder && document.createElement("canvas");
  const locale = Math.max(0, tourLanguages.indexOf(lang === "ma" || lang === "ary" ? "ary-MA" : lang));
  let lastIndex, lastFrame, lastHeight, paint;
  return (seconds, playing) => {
    if (canvas) holder.classList.add("immersive");
    let frame = Math.min(timeline.total - 1, Math.floor(seconds * 24 + .0001));
    let index = 0;
    while (frame >= timeline.durations[index]) frame -= timeline.durations[index++];
    reportFrame(steps, timeline, index, frame, playing, onStep, simulated, locale);
    if (!canvas) return;
    const height = sceneHeight(holder);
    if (lastIndex === index && lastFrame === frame && lastHeight === height) return;
    if (lastIndex !== index || lastHeight !== height) {
      lastHeight = height;
      if (!canvas.parentNode) holder.querySelector(".walkLayer")?.prepend(canvas);
      canvas.className = "tourView";
      paint = renderLeg(canvas, steps[index], locale, locale === 2 || locale === 4, "demo",
        simulated ? landmark(steps[index]) : null, height);
      lastIndex = index;
    }
    lastFrame = frame;
    paint(cameraAt(steps, timeline, index, frame));
  };
}
