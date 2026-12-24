"use strict";

// Vue de terminal-demo-v1. L’API décide du chemin et des durées.
const nodes = {
  "node.b01": [295, 296, "B01 · Accueil"],
  "node.central": [295, 221, "Centre"],
  "node.east": [474, 221, "Couloir est"],
  "poi.cafe": [116, 221, "Café"],
  "node.checkin": [295, 155, "Formalités"],
  "node.hallA": [160, 93, "Galerie A"],
  "node.hallB": [460, 93, "Galerie B"],
  "gate.A01": [80, 34, "A01"],
  "gate.A03": [240, 34, "A03"],
  "gate.B04": [460, 34, "B04"],
};
const edges = {
  central_in: ["node.b01", "node.central"],
  central_out: ["node.central", "node.checkin"],
  east_in: ["node.b01", "node.east"],
  east_out: ["node.east", "node.checkin"],
  cafe_in: ["node.b01", "poi.cafe"],
  cafe_out: ["poi.cafe", "node.checkin"],
  hall_a: ["node.checkin", "node.hallA"],
  hall_b: ["node.checkin", "node.hallB"],
  gate_a01: ["node.hallA", "gate.A01"],
  gate_a03: ["node.hallA", "gate.A03"],
  gate_b04: ["node.hallB", "gate.B04"],
};
const advisory = {
  TIGHT: "Rejoignez la porte sans pause. Vérifiez le délai auprès du personnel.",
  DIRECT: "Suivez le trajet indiqué jusqu’à la porte.",
  PAUSE_OPTION: "Vous avez le temps d’ajouter une pause café de 10 min.",
  PAUSE_SELECTED: "La durée affichée inclut la pause de 10 min et le détour.",
  DETOUR: "Ce trajet évite le passage central encombré.",
};

const $ = id => document.getElementById(id);
const flights = [...document.querySelectorAll("[data-flight]")];
let selected = null;
let pending = null;
let expiry = null;

// Le guidage reste autonome si le lecteur multimédia ne se charge pas.
function notifyHost(state, detail = {}) {
  window.dispatchEvent(new CustomEvent("rihla:avatar", {detail: {state, ...detail}}));
}

function drawMap(path = []) {
  const map = $("map");
  map.textContent = "";
  function add(tag, props) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
    map.appendChild(el);
    return el;
  }
  const point = id => nodes[id].slice(0, 2).join(",");
  for (const [id, pair] of Object.entries(edges)) {
    const busy = id === "central_in" && $("busy").checked;
    add("polyline", { points: pair.map(point).join(" "), fill: "none",
      stroke: busy ? "#ad5911" : "#cadcd4", "stroke-width": 8,
      "stroke-dasharray": busy ? "8 6" : "none" });
  }
  if (path.length) {
    add("polyline", { points: path.map(point).join(" "), fill: "none",
      stroke: "#006c57", "stroke-width": 9, "stroke-linejoin": "round" });
  }
  for (const [id, [x, y, label]] of Object.entries(nodes)) {
    const primary = id === "node.b01" || path.includes(id);
    const destination = id === path[path.length - 1];
    const width = Math.max(72, label.length * 10 + 22);
    add("rect", { x: x - width / 2, y: y - 18, width, height: 36, rx: 10,
      fill: destination ? "#ccff9e" : primary ? "#0a5149" : "white",
      stroke: primary ? "#0a5149" : "#becfc7" });
    add("text", { x, y: y + 6, "text-anchor": "middle", "font-size": 18,
      "font-weight": 680, fill: primary && !destination ? "white" : "#123e37" }).textContent = label;
  }
}

function clearResult(message, error = false) {
  clearTimeout(expiry);
  for (const id of ["gate", "details", "coffee"]) $(id).hidden = true;
  for (const id of ["gate", "path", "duration", "arrival", "boarding", "margin", "advice", "coffee"]) {
    $(id).textContent = "";
  }
  $("message").textContent = message;
  $("message").hidden = false;
  $("message").classList.toggle("error", error);
  drawMap();
}

function reset() {
  pending?.abort();
  pending = null;
  selected = null;
  $("busy").checked = false;
  $("end").disabled = true;
  flights.forEach(button => button.setAttribute("aria-pressed", "false"));
  notifyHost("idle");
  clearResult("Sélectionnez un vol pour afficher votre trajet depuis la borne B01.");
}

// Horloge figée du jeu d’essai. La validité s’écoule à partir du calcul.
function render(result) {
  const p = result.payload;
  const ttl = Date.parse(result.valid_until) - Date.parse(result.as_of);
  const path = p.node_ids;
  if (result.version !== 1 || result.mode !== "simulation" ||
      result.dataset !== "aero-demo-v1" || result.graph_version !== "terminal-demo-v1" ||
      result.decision !== "GUIDE" || !p.flight_id.endsWith("." + selected) ||
      !Array.isArray(path) || path[0] !== "node.b01" || path[path.length - 1] !== p.gate_id ||
      !p.gate_id.startsWith("gate.") || !Array.isArray(p.edge_ids) ||
      p.edge_ids.length !== path.length - 1 ||
      !p.edge_ids.every((id, i) => edges[id]?.[0] === path[i] && edges[id][1] === path[i + 1]) ||
      !Object.prototype.hasOwnProperty.call(advisory, p.advice) || !Number.isInteger(p.duration_min) ||
      !Number.isInteger(p.margin_min) || !Number.isFinite(Date.parse(p.boarding_at)) ||
      !Number.isFinite(Date.parse(p.arrival_at)) || !(ttl > 0)) {
    throw Error("Décision non exploitable");
  }
  $("message").hidden = true;
  $("gate").textContent = "Porte " + nodes[p.gate_id][2];
  $("path").textContent = path.map(id => nodes[id][2]).join(" → ");
  $("duration").textContent = p.duration_min + " min";
  // Les trois vols fictifs sont fournis dans le même fuseau que la borne, le 17 juin 2030.
  $("arrival").textContent = p.arrival_at.slice(11, 16).replace(":", " h ");
  $("boarding").textContent = p.boarding_at.slice(11, 16).replace(":", " h ");
  $("margin").textContent = (p.margin_min > 0 ? "+" : "") + p.margin_min + " min";
  $("advice").textContent = advisory[p.advice];
  $("advice").classList.toggle("warning", p.advice === "TIGHT");
  $("gate").hidden = $("details").hidden = false;
  $("coffee").hidden = !["PAUSE_OPTION", "PAUSE_SELECTED"].includes(p.advice);
  $("coffee").textContent = p.advice === "PAUSE_OPTION" ? "Ajouter la pause" : "Retirer la pause";
  drawMap(path);
  notifyHost("guide", {gate: nodes[p.gate_id][2], minutes: p.duration_min, advice: p.advice});
  expiry = setTimeout(reset, Math.min(ttl, 60000));
}

async function requestRoute(coffee = false) {
  pending?.abort();
  const controller = new AbortController();
  pending = controller;
  const timeout = setTimeout(() => controller.abort(), 5000);
  notifyHost("pending");
  clearResult("Calcul du trajet…");
  try {
    const response = await fetch("/v1/route", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
      signal: controller.signal,
      body: JSON.stringify({ flight_code: selected, busy: $("busy").checked, coffee }),
    });
    if (!response.ok) throw Error("API indisponible");
    const result = await response.json();
    if (pending === controller && !controller.signal.aborted) render(result);
  } catch {
    if (pending === controller) {
      notifyHost("error");
      clearResult("Trajet indisponible. Sélectionnez à nouveau le vol ou consultez un agent.", true);
      expiry = setTimeout(reset, 60000);
    }
  } finally {
    clearTimeout(timeout);
    if (pending === controller) pending = null;
  }
}

for (const button of flights) {
  button.addEventListener("click", () => {
    selected = button.dataset.flight;
    flights.forEach(b => b.setAttribute("aria-pressed", String(b === button)));
    $("end").disabled = false;
    requestRoute();
  });
}
$("busy").addEventListener("change", () => {
  $("end").disabled = !selected && !$("busy").checked;
  if (selected) requestRoute();
  else drawMap();
});
$("coffee").addEventListener("click", () => requestRoute($("coffee").textContent === "Ajouter la pause"));
$("end").addEventListener("click", () => {
  reset();
  flights[0].focus();
});
window.addEventListener("pagehide", reset);
reset();
