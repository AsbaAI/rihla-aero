// Schematic of the simulated route. Never derive turns from display positions.
export function renderMap(container, payload, name, kiosk) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 600 302");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("direction", "ltr");
  function add(tag, attrs, text) {
    const el = document.createElementNS(svg.namespaceURI, tag);
    Object.entries(attrs).forEach(([key, value]) => el.setAttribute(key, value));
    if (text) el.textContent = text;
    svg.append(el);
  }
  const nodes = payload.node_ids;
  const turn = payload.steps[0].turn;
  const departure = { left: -165, right: 165, straight: 0, backTurn: 0 };
  const points = nodes.map((id, i) => {
    const offset = {
      "poi.wc": 165,
      "poi.prayer": -165,
      "poi.train": 165,
      "node.east": 160,
      "node.hallB": 114,
      "node.hallA": -114,
      "poi.cafe": -160,
      "gate.A01": -212,
      "gate.A03": -70,
      "gate.B04": 180,
    };
    const dx = i === 0 ? 0 : i === 1 ? departure[turn] : offset[id];
    const progress = (i * 246) / (nodes.length - 1);
    return [300 + (dx || 0), turn === "backTurn" ? 29 + progress : 275 - progress];
  });
  for (const [stroke, width] of [
    ["#d7ede6", 32],
    ["#107e75", 6],
  ]) {
    add("polyline", {
      points: points.join(" "),
      pathLength: 1,
      class: width === 6 ? "routeStroke" : "routeTrack",
      fill: "none",
      stroke,
      "stroke-width": width,
      "stroke-linejoin": "round",
      "stroke-linecap": "round",
    });
  }
  nodes.forEach((id, i) => {
    const [x, y] = points[i],
      last = i === nodes.length - 1;
    const text = i === 0 ? kiosk : name(id);
    const width = Math.max(88, Math.min(172, text.length * 11 + 22));
    add("rect", {
      class: last ? "routeDestination" : "routeStop",
      x: x - width / 2,
      y: y - 18,
      width,
      height: 36,
      rx: 12,
      fill: last ? "#ffca77" : i ? "white" : "#083f47",
      stroke: i ? "#177771" : "#083f47",
      "stroke-width": 2,
    });
    add(
      "text",
      {
        x,
        y: y + 6,
        "text-anchor": "middle",
        fill: i ? "#0b3840" : "white",
        "font-size": 18,
        "font-weight": 700,
      },
      text,
    );
  });
  container.replaceChildren(svg);
}
