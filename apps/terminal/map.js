// Plan illustratif du graphe terminal-demo-v2. Les repères non routables
// ne modifient jamais les étapes, durées ni consignes du serveur.
const positions = {
  "node.b01": [380, 466],
  "node.central": [380, 340],
  "node.east": [554, 381],
  "node.checkin": [380, 227],
  "node.hallA": [248, 137],
  "node.hallB": [530, 137],
  "gate.A01": [69, 64],
  "gate.A03": [202, 64],
  "gate.B04": [682, 64],
  "poi.cafe": [197, 381],
  "poi.prayer": [100, 446],
  "poi.help": [380, 170],
  "poi.wc": [601, 300],
  "poi.train": [658, 454],
};

// Coudes des allées, de l'entrée jusqu'au comptoir ou à la porte.
const aisles = {
  b01_prayer: [[100, 466]],
  b01_train: [[658, 466]],
  b01_help: [
    [380, 432],
    [233, 432],
    [233, 246],
    [380, 246],
  ],
  east_in: [[554, 466]],
  east_out: [
    [554, 251],
    [380, 251],
  ],
  cafe_in: [[197, 466]],
  cafe_out: [
    [197, 251],
    [380, 251],
  ],
  checkin_cafe: [[197, 227]],
  hall_a: [[248, 227]],
  hall_b: [[530, 227]],
  gate_a01: [[69, 137]],
  gate_a03: [[202, 137]],
  gate_b04: [[682, 137]],
  hallB_help: [[380, 137]],
  hallB_cafe: [[197, 137]],
  hallB_prayer: [
    [197, 137],
    [197, 446],
  ],
  hallB_wc: [
    [592, 137],
    [592, 300],
  ],
  b01_wc: [
    [592, 466],
    [592, 300],
  ],
  checkin_wc: [
    [592, 227],
    [592, 300],
  ],
  checkin_prayer: [
    [30, 227],
    [30, 446],
  ],
  checkin_train: [
    [592, 227],
    [592, 466],
    [658, 466],
  ],
};

const symbols = {
  cafe: "M3 6H17V12Q17 18 11 18H9Q3 18 3 12Z M17 7H19A3 3 0 0 1 19 13H17 M2 21H21",
  pharmacy: "M9 2H15V9H22V15H15V22H9V15H2V9H9Z",
  train:
    "M5 15V6Q5 3 8 3H16Q19 3 19 6V15Q19 18 16 18H8Q5 18 5 15Z M5 11H19 M9 18L5 22 M15 18L19 22 M9 14H9.1 M15 14H15.1",
  prayer: "M3 21H21 M5 21V13Q5 9 12 5Q19 9 19 13V21 M10 21V16Q12 12 14 16V21 M12 5V2",
  wc: "M12 3V21 M5 4V5 M2 15L5 8L8 15Z M5 15V21 M18 4V5 M15 14V8H21V14 M18 8V21",
  stairs: "M2 20H7V15H12V10H17V5H22",
  lift: "M2 3H22V21H2Z M8 8V16 M5 11L8 8L11 11 M16 8V16 M13 13L16 16L19 13",
};

export function renderMap(container, payload, name, kiosk, degrees = 0, onInspect) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const sideways = degrees === 90 || degrees === 270;
  svg.setAttribute("viewBox", sideways ? "0 0 536 760" : "0 0 760 536");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("direction", "ltr");
  function add(tag, attrs, parent = svg, text) {
    const el = document.createElementNS(svg.namespaceURI, tag);
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
    if (text) el.textContent = text;
    parent.append(el);
    return el;
  }
  const floor = add("g", {
    transform: `translate(${sideways ? "268 380" : "380 268"}) rotate(${-degrees}) translate(-380 -268)`,
  });
  const ink = "#133e39",
    green = "#006449",
    red = "#bd1038";
  function rect(x, y, width, height, fill, rx = 8, stroke = "none", parent = floor) {
    return add("rect", { x, y, width, height, rx, fill, stroke, "stroke-width": 2 }, parent);
  }
  function upright(x, y) {
    return add("g", { transform: `translate(${x} ${y}) rotate(${degrees})` }, floor);
  }
  const labels = [];
  function text(group, value, size, fill, width, y = 0) {
    const label = add(
      "text",
      {
        x: 0,
        y: y + size * 0.34,
        fill,
        "font-size": size,
        "font-weight": 800,
        "text-anchor": "middle",
        direction: /^[\u0600-\u06FF]/.test(value) ? "rtl" : "ltr",
      },
      group,
      value,
    );
    labels.push({ label, width, estimate: value.length * size * 0.62 });
  }
  function icon(group, key, color, y = 0) {
    add(
      "path",
      {
        d: symbols[key],
        transform: `translate(-12 ${y - 12})`,
        stroke: color,
        fill: key === "pharmacy" ? color : "none",
        "stroke-width": 2.3,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
      },
      group,
    );
  }
  const viewport = document.createElement("div");
  viewport.className = "mapViewport";
  viewport.dir = "ltr";
  viewport.append(svg);
  container.replaceChildren(viewport);
  const { node_ids: nodes, edge_ids: edges } = payload;
  const origin = nodes[0],
    end = nodes.at(-1),
    gallery = origin === "node.hallB";
  rect(0, 0, 760, 536, "#e0eceb", 20);
  // Passerelles côté piste, parois et îlots de sièges dans les deux galeries.
  for (const x of [69, 202, 682]) {
    rect(x - 13, 0, 26, 49, "#b3c9cd", 3);
    rect(x - 7, 0, 14, 49, "#f7fafb", 2);
  }
  add(
    "path",
    {
      d: "M12 48H278L311 81H452L485 48H748V238L731 255V500H425L408 526H352L335 500H29V255L12 238Z",
      fill: "#fffef9",
      stroke: "#91afaf",
      "stroke-width": 4,
      "stroke-linejoin": "round",
    },
    floor,
  );
  for (const [x, w] of [
    [30, 238],
    [492, 238],
  ]) {
    rect(x, 92, w, 21, "#d5e7f2", 5);
    for (let i = x + 7; i < x + w - 8; i += 15) rect(i, 96, 10, 13, "#9cbacd", 2);
  }
  for (const x of [47, 281, 419, 612]) {
    rect(x, 163, 99, 40, "#e3ebec", 5, "#c4d4d7");
    for (let i = 1; i <= 3; i++) rect(x + i * 25, 164, 2, 38, "#fff", 0);
  }
  for (const x of [53, 250, 417, 609]) {
    const w = x === 53 ? 120 : 99;
    rect(x, 257, w, 176, x === 53 ? "#e1f1e8" : "#edf1f3", 9, "#cbdcda");
    rect(x + 1, 343, w - 2, 4, "#fff", 0);
  }
  rect(53, 351, 120, 82, "#f8e9d1", 8, "#e7ceab");
  rect(609, 352, 99, 81, "#e1edf7", 8);
  for (const x of [265, 432]) {
    for (const y of [270, 300, 363, 393]) {
      rect(x, y, 66, 22, "#c6d6da", 4);
      rect(x + 7, y + 4, 52, 14, "#f9fcfb", 3);
    }
  }
  // Le premier déplacement suit l'orientation de la borne, y compris en arabe.
  const points = [positions[origin]];
  edges.forEach((edge, i) => points.push(...(aisles[edge] || []), positions[nodes[i + 1]]));
  for (const [cls, stroke, width] of [
    ["routeTrack", "#ffd3d9", 15],
    ["routeStroke", red, 7],
  ]) {
    add(
      "polyline",
      {
        points: points.join(" "),
        pathLength: 1,
        class: cls,
        fill: "none",
        stroke,
        "stroke-width": width,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
      },
      floor,
    );
  }
  for (let i = 1; i < points.length; i++) {
    const [x, y] = points[i - 1],
      dx = points[i][0] - x,
      dy = points[i][1] - y;
    if (Math.hypot(dx, dy) < 110) continue;
    add(
      "path",
      {
        d: "M-5 -7L4 0L-5 7",
        fill: "none",
        stroke: red,
        "stroke-width": 4,
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
        transform: `translate(${x + dx * 0.55} ${y + dy * 0.55}) rotate(${(Math.atan2(dy, dx) * 180) / Math.PI})`,
      },
      floor,
    );
  }
  function marker(id, x, y, value, width, fill = "#fff", color = ink, size = 20) {
    const group = upright(x, y);
    group.dataset.place = id;
    const last = id === end,
      first = id === origin,
      via = nodes.includes(id);
    const w = sideways ? Math.min(width, 78) : width;
    const box = rect(
      -w / 2,
      -17,
      w,
      34,
      first ? green : last ? "#ffca77" : fill,
      9,
      via ? (first ? green : red) : "#b1c9c9",
      group,
    );
    if (last || via) box.setAttribute("class", last ? "routeDestination" : "routeStop");
    text(group, first ? kiosk : value, size, first ? "#fff" : last ? ink : color, w - 10);
  }
  for (const id of ["gate.A01", "gate.A03", "gate.B04", "node.hallA", "node.hallB"]) {
    const gate = id.startsWith("gate");
    marker(
      id,
      ...positions[id],
      name(id),
      gate ? 86 : 130,
      gate ? "#153f51" : "#e8f1fa",
      gate ? "white" : "#21496a",
      gate ? 23 : 20,
    );
  }
  if (gallery) {
    marker("gallery", 380, 235, name("node.hallB"), 130, green, "white", 21);
  } else {
    marker("node.checkin", 380, 227, name("node.checkin"), sideways ? 54 : 180, "#e0f3eb", green);
    marker("zone", 380, sideways ? 96 : 112, name("mapZone"), 110, green, "white", 21);
    marker("node.b01", 380, 466, name("node.b01"), sideways ? 100 : 156, "#e0f3eb", green);
  }
  marker("poi.help", 380, 170, name("poi.help"), sideways ? 52 : 108);
  for (const [id, x, y, key, label, color] of [
    ["pharmacy", 113, 300, "pharmacy", "mapPharmacy", green],
    ["poi.cafe", 113, 392, "cafe", "poi.cafe", "#824706"],
    ["poi.wc", 658, 300, "wc", "poi.wc", "#194863"],
    ["poi.train", 658, 393, "train", "poi.train", "#194863"],
  ]) {
    if (gallery && id === "poi.train") continue;
    const group = upright(x, y);
    icon(group, key, color, -14);
    text(group, name(label), 19, color, sideways ? 78 : x === 113 ? 112 : 95, 13);
    if (id === end) {
      const [tx, ty] = positions[id];
      add(
        "circle",
        { cx: tx, cy: ty, r: 12, fill: "#ffca77", stroke: red, "stroke-width": 4, class: "routeDestination" },
        floor,
      );
      const half = x === 113 ? 60 : 50;
      rect(x - half, y - 40, half * 2, 80, "none", 9, red);
    }
  }
  marker("poi.prayer", 100, 461, name("poi.prayer"), 108);
  if (!nodes.includes("poi.prayer") && !nodes.includes("poi.cafe") && !sideways)
    icon(upright(180, 466), "prayer", ink);
  for (const [id, key] of [
    ["node.central", "stairs"],
    ["node.east", "lift"],
  ]) {
    const [x, y] = positions[id];
    const group = upright(x, y);
    rect(-19, -19, 38, 38, "white", 8, nodes.includes(id) ? red : "#b1c9c9", group);
    icon(group, key, ink);
    if (nodes.includes(id)) {
      const caption = upright(x, y + (sideways ? 53 : 32));
      rect(-32, -12, 64, 24, "#fff", 6, "none", caption);
      text(caption, name(id), 17, ink, 60);
    }
  }
  // Mesurer en une passe pour ne pas recalculer toute la page à chaque texte.
  const lengths = labels.map(({ label, estimate }) => label.getComputedTextLength() || estimate);
  labels.forEach(({ label, width }, index) => {
    if (lengths[index] > width) {
      label.setAttribute("textLength", width);
      label.setAttribute("lengthAdjust", "spacingAndGlyphs");
    }
  });
  const note = document.createElement("small");
  note.textContent = name("mapDemo");
  const zoom = document.createElement("button");
  zoom.type = "button";
  zoom.className = "plain";
  zoom.textContent = name("mapZoom");
  zoom.setAttribute("aria-pressed", "false");
  zoom.onclick = () => {
    // Laisser le passager lire le plan sans basculer en vidéo en plein zoom.
    if (container.classList.contains("tracing")) onInspect?.();
    const enlarged = viewport.classList.toggle("enlarged");
    zoom.setAttribute("aria-pressed", String(enlarged));
    zoom.textContent = name(enlarged ? "mapReset" : "mapZoom");
    if (enlarged) {
      const start = svg.querySelector("[data-place='" + origin + "']").getBoundingClientRect();
      const view = viewport.getBoundingClientRect();
      viewport.scrollLeft = start.x + start.width / 2 - view.x - view.width / 2;
      viewport.scrollTop = start.y + start.height / 2 - view.y - view.height / 2;
    }
  };
  const tools = document.createElement("div");
  tools.className = "mapTools";
  tools.append(note, zoom);
  container.append(tools);
}
