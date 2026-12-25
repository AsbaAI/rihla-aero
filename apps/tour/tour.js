const tourLanguages = ["fr", "en", "ar", "es", "ary-MA"];

// Maquette fictive. Projection perspective de surfaces 3D sur une toile 1120 × 490.
function renderLeg(canvas, leg, locale, rtl, captions = true, signsOnly = false) {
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
    H = 490,
    F = 735,
    pi = Math.PI;
  let camX, camZ, eye, cs, sn, cy, glow;

  if (canvas.width !== W) canvas.width = W;
  if (canvas.height !== H) canvas.height = H;
  const g = (a, b, stops) => {
    const v = ctx.createLinearGradient(0, a, 0, b);
    stops.forEach((s, i) => v.addColorStop(i / (stops.length - 1), s));
    return v;
  };
  const ceiling = g(0, 310, ["#b9b4a6", "#e9dec9", "#e6d7bb"]);
  const sky = g(60, 329, ["#69b6dc", "#a2d6e7", "#f5ead0", "#b49679"]);
  const floor = g(264, 490, ["#c2bbaa", "#dad4c5", "#bfb6a4"]);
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
  const ground = [],
    roof = [],
    walls = [],
    objects = [];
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
  for (let x = -6; x <= 40; x += 1.5) flat(G, x, 0, x + 0.012, 35, 0, "#968e7e");
  for (let z = 0; z <= 35; z += 1.5) flat(G, -6, z, 40, z + 0.012, 0, "#9d9483");
  for (let k = 0; k < 2; k++) {
    const tr = (x, y, z) => (k ? [z, y, 29 - x] : [x, y, z]);
    const f = (q, x, z, X, Z, y, c) => q([tr(x, y, z), tr(X, y, z), tr(X, y, Z), tr(x, y, Z)], c);
    const from = k ? 6 : 0,
      to = k ? 40 : 35;
    f(C, -6.2, from, 6.2, to, 6.3, ceiling);
    for (let x = -6; x < 6; x += 0.6) f(C, x, from, x + 0.018, to, 6.29, "#998974");
    for (let z = from; z < to; z += 4) {
      f(C, -6, z, 6, z + 0.32, 6.23, "#a67249");
      f(C, -6, z + 0.04, 6, z + 0.25, 6.21, "#d5a271");
      for (let x = -4; x <= 4; x += 2) f(C, x, z + 0.6, x + 0.09, z + 3.68, 6.2, "#fffdf4");
      G([tr(-6, 0.01, z), tr(1, 0.01, z - 3), tr(1, 0.01, z - 0.4), tr(-6, 0.01, z + 2.7)], "#fff7d449");
    }
    for (let x of [-4.7, -4.5, 4.5, 4.7]) f(C, x, from, x + 0.08, to, 6.18, "#fffbe9");
    for (let x of [-3.9, 3.9]) f(G, x, from, x + 0.055, k ? 40 : 23, 0.01, "#9a795a");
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
  for (let s = 2; s < (straight ? 34 : 66.3); s += 0.5)
    G([path(s, -0.6), path(s, 0.6), path(s + 0.51, 0.6), path(s + 0.51, -0.6)], "#007c695a");
  for (let s = 3; s < (straight ? 34 : 65.9); s += 2.8)
    G(
      [
        path(s, -0.49),
        path(s + 0.67),
        path(s, 0.49),
        path(s + 0.24, 0.49),
        path(s + 0.91),
        path(s + 0.24, -0.49),
      ],
      "#fbfff6",
    );
  // Décor fictif, sans lien avec les offres ni les destinations du moteur de guidage.
  const shops = [
    ["ARGAN", "أركان", "#813a2b"],
    ["MÉDINA", "المدينة", "#065547"],
    ["MARJANE", "مرجان", "#154480"],
    ["CAFÉ ATLAS", "مقهى الأطلس", "#743619"],
    ["THÉ DU RIF", "شاي الريف", "#1b5044"],
    ["BAB FÈS", "باب فاس", "#853044"],
  ];
  function facade(x, z, dx, dz, nx, nz, w, style, index) {
    if (signsOnly && style !== "shop") return;
    const q = batch(walls, x + (w * dx) / 2, z + (w * dz) / 2);
    const pt = (u, y, d = 0) => [x + dx * u + nx * d, y, z + dz * u + nz * d];
    function rect(l, b, r, t, col, d = 0) {
      q([pt(l, b, d), pt(r, b, d), pt(r, t, d), pt(l, t, d)], col);
    }
    function beam(l, b, r, t, width, col) {
      q([pt(l, b), pt(l + width, b), pt(r + width, t), pt(r, t)], col);
    }
    rect(-0.02, -0.1, w + 0.02, 6.43, "#e8d7ba");
    if (style === "glass") {
      rect(0.06, 0.28, w - 0.06, 5.96, sky);
      for (let i = 0; i < 6; i++) {
        const h = 0.9 + 0.35 * Math.sin(index * 6 + i * 5);
        rect((w * i) / 6, 0.3, (w * (i + 1)) / 6, h, "#9dabb2");
        rect((w * i) / 6 + 0.1, 0.5, (w * (i + 1)) / 6 - 0.1, h - 0.1, "#c4c2b7");
      }
      for (let k = 1; k < 4; k++) rect((k * w) / 4 - 0.028, 0.2, (k * w) / 4 + 0.028, 5.96, "#426367");
      for (let y of [0.3, 1.1, 3.45, 5.84]) rect(0.04, y, w - 0.04, y + 0.055, "#506b6c");
      for (let i = 0; i < 4; i++) {
        let l = (w * i) / 4,
          r = l + w / 4;
        beam(l, 3.5, r, 5.84, 0.034, "#a2683c");
        beam(l, 5.84, r, 3.5, 0.034, "#a2683c");
        beam(l, 4.67, (l + r) / 2, 5.84, 0.034, "#a2683c");
        beam(l, 4.67, (l + r) / 2, 3.5, 0.034, "#a2683c");
        beam(r, 4.67, (l + r) / 2, 5.84, 0.034, "#a2683c");
        beam(r, 4.67, (l + r) / 2, 3.5, 0.034, "#a2683c");
      }
    } else {
      const shop = shops[index % shops.length];
      const head = style === "exit" ? label : shop[rtl ? 1 : 0];
      rect(0.07, 0.03, w - 0.07, 4.18, "#19383a");
      rect(0.14, 0.06, w - 0.14, 3.25, "#4a6461");
      for (let k = 0; k < 5; k++) {
        let l = 0.18 + (k * (w - 0.36)) / 5,
          r = l + (w - 0.36) / 5;
        rect(l, 0.11, r - 0.04, 3.17, k === 2 ? "#243f43" : k % 2 ? "#71918e" : "#648280");
        if (k !== 2 && style !== "exit") {
          rect(l + 0.09, 0.43, r - 0.12, 1.01, "#be925b");
          for (let a = 0; a < 3; a++) {
            rect(l + 0.07, 1.16 + 0.43 * a, r - 0.08, 1.22 + 0.43 * a, "#f4da99");
            rect(l + 0.17, 1.22 + 0.43 * a, r - 0.17, 1.42 + 0.43 * a, a === 1 ? "#b97050" : "#d5b881");
          }
        }
      }
      rect(0.08, 3.26, w - 0.08, 4.14, index === 2 ? "#006b58" : "#14383b");
      rect(0.06, 3.23, w - 0.06, 3.28, "#ffd989");
      for (let a = 0.15; a < w; a += 0.22) rect(a, 4.18, a + 0.07, 6.22, "#b68c60");
      if (style === "exit" && departure) {
        // Seuil, baies, portes vitrées et repères de la zone d'embarquement.
        rect(0.11, 0.15, w - 0.11, 3.2, "#153d43");
        for (let j = 0; j < 8; j++) {
          const l = 0.18 + j * 1.46;
          rect(l, 0.21, l + 1.39, 3.13, j === 3 || j === 4 ? "#72b7b1" : "#86bac5");
          rect(l, 0.25, l + 1.39, 0.92, "#849b9f");
          rect(l, 1.18, l + 1.39, 1.27, "#effbee");
          beam(l + 0.03, 1.33, l + 0.73, 3.08, 0.32, "#ffffff29");
        }
        rect(5.86, 0.18, 6.03, 3.2, "#153d43");
        for (const l of [3.24, 7.46]) {
          rect(l, 0.13, l + 1.19, 3.16, "#123337");
          rect(l + 0.045, 2.05, l + 1.145, 3.09, "#ffda48");
          q(
            { a: pt(l + 0.05, 2.89), b: pt(l + 1.14, 2.89), bottom: pt(l + 0.05, 2.27), plate: true },
            null,
          );
          for (let j = 0; j < 5; j++) rect(l + 0.1, 0.4 + 0.24 * j, l + 1.09, 0.43 + 0.24 * j, "#316966");
        }
      }
      q(
        {
          a: pt(0.12, 4.12),
          b: pt(w - 0.12, 4.12),
          bottom: pt(0.12, 3.27),
          head,
          shop: true,
          color: shop[2],
          exit: style === "exit",
        },
        null,
      );
    }
    for (let x of [0, w - 0.16]) rect(x, 0, x + 0.16, 6.33, "#a48055");
    rect(0, 0, w, 0.12, "#395354");
  }
  for (let i = 0; i < 7; i++) facade(-6, i * 5, 0, 1, 1, 0, 5, "glass", i);
  for (let i = 0; i < (straight ? 6 : 4); i++) facade(6, (i + 1) * 5.75, 0, -1, -1, 0, 5.75, "shop", i);
  if (straight) facade(-6, 35, 1, 0, 0, -1, 12, "exit", 0);
  else for (let i = 0; i < 8; i++) facade(-6 + i * 5.75, 35, 1, 0, 0, -1, 5.75, "glass", i);
  for (let i = 0; i < 6; i++) facade(40 - i * (34 / 6), 23, -1, 0, 0, 1, 34 / 6, "shop", i);
  facade(40, 35, 0, -1, -1, 0, 12, "exit", 0);
  function sign(x, z, rot, right, w) {
    const q = batch(objects, x, z),
      pt = (a, y) => (rot ? [x, y, z - a] : [x + a, y, z]);
    for (let l of [-w * 0.37, w * 0.37])
      q([pt(l, 5.14), pt(l + 0.055, 5.14), pt(l + 0.055, 6.33), pt(l, 6.33)], "#193535");
    q([pt(-w / 2, 5.18), pt(w / 2, 5.18), pt(w / 2, 3.15), pt(-w / 2, 3.15)], "#102c32");
    q(
      { a: pt(-w / 2 + 0.06, 5.12), b: pt(w / 2 - 0.06, 5.12), bottom: pt(-w / 2 + 0.06, 3.23), right },
      null,
    );
  }
  sign(0, 21, 0, !straight, 7.4);
  sign(19, 29, 1, false, 7.4);
  if (!departure) sign(35, 29, 1, false, 8.1);
  if (!straight) {
    const way = batch(objects, 0, 34.92);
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
  function paintPanel(o) {
    const A = project(left ? o.b : o.a),
      B = project(left ? o.a : o.b),
      C = project(left ? [o.b[0], o.bottom[1], o.b[2]] : o.bottom);
    if (!A || !B || !C || B[0] - A[0] < 14 || B[0] < 0 || A[0] > W) return;
    if (!o.texture) {
      const el = (o.texture = document.createElement("canvas"));
      const t = el.getContext("2d");
      el.width = 1080;
      el.height = o.plate ? 604 : o.shop ? 162 : 248;
      const ink = "#102c32";
      if (o.plate) {
        t.fillStyle = ink;
        t.textAlign = "center";
        t.font = "bold 515px Arial,sans-serif";
        t.fillText(gate, 540, 482, 1030);
      } else if (o.shop) {
        t.direction = rtl ? "rtl" : "ltr";
        if (!o.exit) {
          t.fillStyle = o.color;
          t.fillRect(0, 0, 1080, 162);
          t.fillStyle = "#f7c36e";
          t.fillRect(0, 0, 1080, 6);
          t.fillRect(0, 156, 1080, 6);
          for (const x of [72, 1008]) {
            t.save();
            t.translate(x, 81);
            t.strokeStyle = "#ffda8e";
            t.lineWidth = 6;
            t.strokeRect(-29, -29, 58, 58);
            t.rotate(pi / 4);
            t.strokeRect(-29, -29, 58, 58);
            t.restore();
          }
        }
        t.font = "bold 101px Arial, sans-serif";
        t.fillStyle = "#fff9e4";
        t.textAlign = "center";
        t.translate(540, 116);
        if (o.exit) t.scale(0.57, 1);
        legend(t, o.head, 0, 0, o.exit ? 1690 : 800);
      } else {
        t.fillStyle = "#ffda48";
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
    }
    const im = o.texture,
      h1 = C[1] - A[1],
      h2 = (h1 * A[2]) / B[2];
    ctx.save();
    if (Math.abs(A[2] - B[2]) < 0.05) {
      ctx.drawImage(im, A[0], A[1], B[0] - A[0], h1);
    } else {
      const count = o.shop ? Math.min(125, Math.ceil((B[0] - A[0]) / 2)) : 40;
      const pos = (u) => (u * B[2]) / (A[2] + u * (B[2] - A[2]));
      for (let j = 0; j < count; j++) {
        const u = pos(j / count),
          r = pos((j + 1) / count),
          x = A[0] + (B[0] - A[0]) * u,
          x2 = A[0] + (B[0] - A[0]) * r;
        if (x2 < 0 || x > W) continue;
        ctx.drawImage(
          im,
          (im.width * j) / count,
          0,
          im.width / count,
          im.height,
          x,
          A[1] + (B[1] - A[1]) * u,
          x2 - x + 0.7,
          h1 + (h2 - h1) * u,
        );
      }
    }
    // Liseré lumineux sur le panneau, dans le plan de ses quatre coins.
    if (!o.shop || o.exit) {
      ctx.beginPath();
      ctx.moveTo(A[0], A[1]);
      ctx.lineTo(B[0], B[1]);
      ctx.lineTo(B[0], B[1] + h2);
      ctx.lineTo(A[0], A[1] + h1);
      ctx.closePath();
      ctx.strokeStyle = "#d7ff89";
      ctx.globalAlpha = 0.34 + 0.62 * glow;
      ctx.lineWidth = Math.max(2, Math.min(5, (h1 + h2) * 0.02));
      ctx.shadowColor = "#edff83";
      ctx.shadowBlur = 5 + 9 * glow;
      ctx.stroke();
    }
    ctx.restore();
  }
  function draw(list, sort) {
    if (sort) list.sort((a, b) => (b.x - a.x) * sn + (b.z - a.z) * cs);
    for (const part of list) {
      if (list === objects && ((part.x > 0 && sn < 0.64) || (part.x === 0 && part.z < 30 && sn > 0.02)))
        continue;
      for (const [p, c] of part.draws) {
        if (c) plane(p, c);
        else paintPanel(p);
      }
    }
  }
  const signs = signsOnly ? walls.flatMap(wall => wall.draws
    .filter(([panel, color]) => !color && panel.shop && !panel.exit).map(([panel]) => panel)) : [];
  function paint(progress) {
    const t = progress,
      ratio = t < 0.09 ? (t * t) / 0.18 : t > 0.91 ? 0.91 - ((1 - t) * (1 - t)) / 0.18 : t - 0.045;
    const s = 3 + (ratio / 0.91) * (straight ? 22 : 24 + (5 * pi) / 2 + 25 - 3),
      loc = path(s);
    glow = 0.5 - 0.5 * Math.cos(progress * 4 * pi);
    camX = loc[0];
    camZ = loc[2];
    eye = 1.68 + 0.007 * Math.sin(s * 2) * Math.sin(pi * t);
    const h = straight ? 0 : Math.min(pi / 2, Math.max(0, (s - 24) / 5));
    sn = Math.sin(h);
    cs = Math.cos(h);
    cy = 283 + 18 * t - 36 * Math.max(0, 1 - Math.abs(s - 28) / 7);
    if (signsOnly) {
      ctx.clearRect(0, 0, W, H);
      for (const sign of signs) paintPanel(sign);
      return;
    }
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);
    draw(ground);
    draw(roof);
    draw(walls, true);
    draw(objects, true);
    if (!captions) return;
    const text = caption[progress > 0.91 ? 3 : s < 14 ? 0 : s < 31.85 ? 1 : 2];
    ctx.save();
    ctx.direction = rtl ? "rtl" : "ltr";
    ctx.textAlign = "center";
    ctx.fillStyle = "rgba(16,44,50,.91)";
    ctx.fillRect(23, 20, 388, 52);
    ctx.fillStyle = "#c1f885";
    ctx.fillRect(23, 68, 388 * progress, 4);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 23px Arial, sans-serif";
    legend(ctx, text, 217, 54, 344);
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
export function mountTour(container, payload, lang = "fr", onStep = () => {}, resume) {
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
  canvas.style.cssText = "width:100%;height:auto;display:block;border-radius:14px";
  const scene = document.createElement("div");
  scene.className = "tourScene";
  scene.append(canvas);
  container.replaceChildren(scene, controls);
  let index = 0,
    t = 0,
    last = 0,
    lastPaint = 0,
    frame = 0,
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
    reportFrame(steps, timeline, index, current, playing, onStep);
  }
  function show(n, progress = 0) {
    index = n;
    t = progress;
    last = 0;
    const leg = steps[index],
      name = namesById[leg.to]?.[i] || leg.to.slice(5);
    readout.textContent = index + 1 + " / " + steps.length + " · " + name;
    paint = renderLeg(canvas, leg, i, rtl);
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
  const stop = () => {
    playing = false;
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
function reportFrame(steps, timeline, index, frame, playing, onStep) {
  const leg = steps[index].turn;
  const camera = cameraAt(steps, timeline, index, frame);
  const remaining = timeline.durations[index] - 1 - frame;
  const arrival = index === steps.length - 1 && remaining <= timeline.arrival - 1
    ? Math.max(0, 1 - remaining / (timeline.arrival - 1)) : null;
  const turn = arrival !== null ? "arrival" : camera > .5 ? "straight" : leg;
  onStep(index, turn, playing, { leg, camera, frame: Math.floor(frame), arrival });
}

// Les films de la maquette sont exportés à 24 i/s. Les films opérateur n'ont
// pas de repères temporels vérifiés et ne doivent jamais employer cette horloge.
export function filmCues(steps, onStep, holder, lang = "fr") {
  const timeline = routeTimeline(steps, 24);
  // Mêmes projection et horloge que le film. Ne repeindre que les enseignes,
  // jamais les flèches, le bandeau du film ou les vidéos de l’exploitant.
  const canvas = holder && document.createElement("canvas");
  const locale = Math.max(0, tourLanguages.indexOf(lang === "ma" ? "ary-MA" : lang));
  let lastIndex, lastFrame, paint;
  return (seconds, playing) => {
    let frame = Math.min(timeline.total - 1, Math.floor(seconds * 24 + .0001));
    let index = 0;
    while (frame >= timeline.durations[index]) frame -= timeline.durations[index++];
    reportFrame(steps, timeline, index, frame, playing, onStep);
    if (!canvas || (lastIndex === index && lastFrame === frame)) return;
    if (lastIndex !== index) {
      if (!canvas.parentNode) holder.querySelector(".walkLayer")?.prepend(canvas);
      canvas.className = "shopSigns";
      paint = renderLeg(canvas, steps[index], locale, locale === 2 || locale === 4, false, true);
      lastIndex = index;
    }
    lastFrame = frame;
    paint(cameraAt(steps, timeline, index, frame));
  };
}
