// Public presentation. No session, capture, analytics or calls to the airport.
// The only shared components are the actual kiosk portrait, map, labels and icons.
import { welcomePortrait } from "/portrait.js";
import { renderMap } from "/map.js";
import { label } from "/labels.js";
import { icon } from "/icons.js";

const $ = (id) => document.getElementById(id);
const nav = [...document.querySelectorAll("[data-kiosk]")];
const progress = document.querySelector("progress");
const services = document.querySelector("dialog");
const portrait = welcomePortrait($("stage"));
const nodes = ["node.b01", "node.east", "node.checkin", "node.hallB", "gate.B04"];
const edges = ["east_in", "east_out", "hall_b", "gate_b04"];
const stepForKiosk = [0, 5, 7];
const steps = [
  [
    0,
    0,
    "Bienvenue à Casablanca",
    "Bonjour, je suis NourIA. Comment puis-je vous aider ?",
    "wave",
    "greeting",
  ],
  [
    5,
    0,
    "La demande de Driss",
    "« Je vais à Dakar retrouver ma fille. J’aimerais éviter les escaliers. »",
    "listen",
    "preferences",
  ],
  [
    10,
    0,
    "Votre billet, juste ici",
    "Présentez votre billet devant la caméra de la borne.",
    "point",
    "ticket",
  ],
  [
    15,
    0,
    "Dakar · Porte B04",
    "Prenez à droite vers l’ascenseur. Votre trajet sans escalier dure 37 minutes.",
    "right",
    "map",
  ],
  [
    22,
    0,
    "Emportez votre trajet",
    "Gardez ce code pour reprendre votre chemin à la prochaine borne.",
    "present",
    "pass",
  ],
  [28, 1, "Reprendre un trajet ?", "Présentez votre code pour continuer.", "listen", "resume"],
  [
    34,
    1,
    "Encore 23 minutes",
    "Vous êtes aux formalités. Prenez à droite vers la galerie B.",
    "right",
    "map",
  ],
  [41, 2, "De retour à la borne", "Bonjour ! Souhaitez-vous reprendre votre trajet ?", "wave", "resume"],
  [
    47,
    2,
    "Vous êtes sur le bon chemin",
    "Continuez à droite vers la porte B04. Il reste cinq minutes de marche.",
    "right",
    "map",
  ],
  [
    55,
    2,
    "Bon voyage, Driss !",
    "Profitez bien de votre séjour à Dakar. À très bientôt !",
    "heart",
    "farewell",
  ],
];
const total = 60;
let current = -1,
  elapsed = 0,
  playing = false,
  previousTime,
  timer,
  clothing = false;
let narrate = false,
  speech,
  lostCode = false;
const synth = window.speechSynthesis;
const voices = () => synth?.getVoices().filter((v) => v.localService && /^fr\b/i.test(v.lang)) || [];

// Never submit a sentence to a remote speech service. Only offer a local voice
// if the browser exposes one. Text, controls and timings work independently.
function syncVoices() {
  $("sound").hidden = !voices().length;
  if ($("sound").hidden) narrate = false;
  $("sound").setAttribute("aria-pressed", String(narrate));
  $("sound").replaceChildren(icon(document.createElement("i"), narrate ? "sound" : "muted"));
}
function silence() {
  if (speech) {
    speech = null;
    synth.cancel();
  }
  $("stage").classList.remove("speaking");
  portrait.speak(null);
}
function say() {
  silence();
  if (!playing || !narrate || current < 0 || current === 1) return;
  const local = voices();
  if (!local.length) return;
  const text = steps[current][3];
  const item = new SpeechSynthesisUtterance(text);
  speech = item;
  item.voice =
    local.find((v) =>
      /female|femme|amelie|audrey|hortense|julie|marie|salma|lea/i.test(
        v.name.normalize("NFD").replace(/\p{M}/gu, ""),
      ),
    ) || local[0];
  item.lang = item.voice.lang;
  item.onstart = () => {
    if (speech !== item) return;
    $("stage").classList.add("speaking");
    portrait.speak({ text, rate: 1 });
  };
  item.onend = item.onerror = () => {
    if (speech !== item) return;
    speech = null;
    silence();
  };
  synth.speak(item);
}
syncVoices();
synth?.addEventListener?.("voiceschanged", syncVoices);
$("sound").onclick = () => {
  narrate = !narrate;
  syncVoices();
  say();
};
for (const el of document.querySelectorAll("[data-icon]")) icon(el, el.dataset.icon);
const action = (title, handler, parent = $("actions")) => {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = title;
  button.onclick = handler;
  parent.append(button);
  return button;
};
function tag(symbol, text) {
  const el = document.createElement("div");
  el.className = "tag";
  if (symbol) el.append(icon(document.createElement("i"), symbol));
  el.append(text);
  $("visual").append(el);
  return el;
}
const station = (id) => (id.startsWith("gate.") ? id.slice(5) : label(id, "fr"));
function showMap(kiosk) {
  const offset = [0, 2, 3][kiosk];
  const map = document.createElement("div");
  map.className = "route";
  $("visual").append(map);
  renderMap(
    map,
    { node_ids: nodes.slice(offset), edge_ids: edges.slice(offset) },
    station,
    "B0" + (kiosk + 1),
  );
  map.querySelector(".mapTools button").addEventListener("click", pause);
}
function scene(index) {
  current = index;
  lostCode = false;
  const [, kiosk, title, line, pose, type] = steps[index] || [
    0,
    0,
    "",
    "Suivez Driss dans l’aéroport de Casablanca, de l’accueil à sa porte d’embarquement.",
    "heart",
    "intro",
  ];
  $("stage").dataset.pose = pose;
  for (const [i, b] of nav.entries()) {
    if (i === kiosk) b.setAttribute("aria-current", "step");
    else b.removeAttribute("aria-current");
  }
  $("location").replaceChildren(
    icon(document.createElement("i"), "pin"),
    type === "intro"
      ? "Casablanca · Mohammed V"
      : "B0" + (kiosk + 1) + " · " + ["Hall d’accueil", "Formalités", "Galerie B"][kiosk],
  );
  $("headline").textContent = title;
  $("line").textContent = line;
  $("line").classList.toggle("bubble", type === "preferences");
  const visual = $("visual");
  visual.replaceChildren();
  $("actions").replaceChildren();
  if (type === "intro") {
    $("headline").innerHTML = "Une demande,<br><em>trois bornes.</em>";
    action("Démarrer la démo", start).prepend(icon(document.createElement("i"), "play"));
    tag("clock", "1 minute");
    tag("access", "Parcours sans escalier");
  } else if (type === "greeting") {
    tag("auto", "Présence simulée");
    tag("mic", "Français");
  } else if (type === "preferences") {
    tag("flight", "Dakar");
    tag("access", "Sans escalier");
    action("Présenter le billet", () => jump(2));
  } else if (type === "ticket") {
    visual.innerHTML =
      '<div class="ticket"><div class="journey">Casablanca <i></i> Dakar</div><div><small>Vol</small><strong>RX103</strong></div><div><small>Porte</small><strong>B04</strong></div><div><small>Embarq.</small><strong>16 h 00</strong></div><div class="barcode"></div></div>';
    icon(visual.querySelector("i"), "flight");
    action("Voir le trajet", () => jump(3));
  } else if (type === "pass") {
    visual.innerHTML =
      '<img class="pass" src="/demo/pass.svg" alt="Exemple de QR sans données personnelles"><strong>QR de démonstration<br>Français · Sans escalier</strong>';
    action("Passer à B02", () => jump(5));
    action("Aller directement à B03", () => jump(7));
    const option = action("", () => {
      pause();
      clothing = !clothing;
      setOption();
    });
    function setOption() {
      option.setAttribute("aria-pressed", String(clothing));
      option.textContent = clothing ? "Désactiver l’indice de tenue" : "Simuler l’indice de tenue";
    }
    setOption();
  } else if (type === "resume") {
    if (clothing) {
      const row = tag("", "Tenue similaire · À confirmer par code");
      const swatch = document.createElement("i");
      swatch.className = "fabric";
      row.prepend(swatch);
    } else tag("scan", "Lecture du QR simulée");
    action("Valider le QR", () => jump(index + 1));
    action("Je n’ai plus le code", () => {
      pause();
      lostCode = true;
      $("headline").textContent = "Un nouveau trajet";
      $("line").textContent =
        "Présentez votre billet ou indiquez votre destination. Le trajet précédent reste confidentiel.";
      visual.replaceChildren();
      $("actions").replaceChildren();
      action("Revenir au scénario", () => scene(index));
      action("Recommencer", reset);
    });
  } else if (type === "map") {
    showMap(kiosk);
  } else if (type === "farewell") {
    tag("flight", "Porte B04");
    tag("clock", "Fin du trajet simulé");
  }
  say();
  refresh();
}
function refresh() {
  $("previous").disabled = current < 0;
  $("next").disabled = current === steps.length - 1;
  $("play").textContent = playing
    ? "Pause"
    : elapsed === total
      ? "Rejouer"
      : current < 0
        ? "Lecture"
        : "Reprendre";
  progress.value = elapsed;
  $("elapsed").textContent =
    (elapsed === total ? "1:00" : "0:" + String(Math.floor(elapsed)).padStart(2, "0")) + " / 1:00";
  document.body.toggleAttribute("data-paused", !playing);
}
function jump(index) {
  if (index < 0) return reset();
  elapsed = steps[index][0];
  previousTime = performance.now();
  scene(index);
}
function tick() {
  const now = performance.now();
  elapsed = Math.min(total, elapsed + (now - previousTime) / 1000);
  previousTime = now;
  if (elapsed === total) {
    clothing = false;
    pause();
    if (current !== steps.length - 1) scene(steps.length - 1);
    $("actions").replaceChildren();
    action("Rejouer la démo", start);
    return;
  }
  const i = steps.findLastIndex(([t]) => t <= elapsed);
  if (i !== current) scene(i);
  else refresh();
}
function pause() {
  clearInterval(timer);
  playing = false;
  silence();
  refresh();
}
function start() {
  if (playing) return;
  playing = true;
  previousTime = performance.now();
  if (current < 0 || elapsed === total) jump(0);
  else if (lostCode) jump(current);
  else {
    say();
    refresh();
  }
  timer = setInterval(tick, 150);
}
function reset() {
  pause();
  elapsed = 0;
  clothing = false;
  scene(-1);
}
for (const [i, b] of nav.entries()) b.onclick = () => jump(stepForKiosk[i]);
$("restart").onclick = reset;
$("previous").onclick = () => jump(current - 1);
$("next").onclick = () => jump(current + 1);
$("play").onclick = () => (playing ? pause() : start());
window.addEventListener("pagehide", reset);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) pause();
});

const choices = [
  ["Café", "poi.cafe", "cafe_in", "À gauche · 8 min"],
  ["Toilettes", "poi.wc", "b01_wc", "À droite · 3 min"],
  ["Salle de prière", "poi.prayer", "b01_prayer", "À gauche · 5 min"],
  ["Gare", "poi.train", "b01_train", "À droite · 9 min"],
  [
    "Pharmacie",
    "poi.help",
    "b01_help",
    "Tout droit vers le comptoir d’information · 2 min. Demandez l’emplacement de la pharmacie.",
  ],
  [
    "Aide urgente",
    null,
    null,
    "Demandez immédiatement à un agent de contacter les secours. Aucun appel réel dans cette simulation.",
  ],
];
function service(index) {
  const [, target, edge, text] = choices[index];
  for (const [i, b] of [...$("options").children].entries())
    b.setAttribute("aria-pressed", String(i === index));
  $("instructions").textContent = text;
  const map = $("serviceMap");
  map.replaceChildren();
  if (target) renderMap(map, { node_ids: [nodes[0], target], edge_ids: [edge] }, station, "B01");
}
for (const [i, [title]] of choices.entries()) action(title, () => service(i), $("options"));
let resume;
$("services").onclick = () => {
  resume = playing;
  pause();
  services.showModal();
  service(0);
};
services.onclose = () => {
  if (resume && !document.hidden) start();
};
scene(-1);
if (location.hash === "#start") start();
