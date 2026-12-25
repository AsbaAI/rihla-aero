"use strict";
const $ = (id) => document.getElementById(id);
const paths = {
  home: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  bot: "M12 3v4M10 3h4M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2M8 12v2m8-2v2M1 11v5m22-5v5",
  office: "M2 21h20M5 21V3h10v18M15 9h5v12M9 7h2M9 11h2M9 15h2",
  models: "m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
  log: "M3 11a9 9 0 1 1 2 7M3 5v6h5M12 7v5l3 2",
  chat: "M5 3h14a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-9l-6 4v-4l-1-1V5a2 2 0 0 1 2-2M8 9h8M8 13h4",
  speed: "M3 18a10 10 0 1 1 18 0H3M12 15l5-6",
  tick: "M3 12a9 9 0 1 1 18 0 9 9 0 1 1-18 0M8 12l3 3 5-6",
  euro: "M19 6a8 9 0 1 0 0 12M3 10h12M3 14h11",
  shield: "M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6",
  reset: "M3 11a9 9 0 1 1 2 7M3 5v6h6",
  search: "M3 10a7 7 0 1 1 14 0 7 7 0 1 1-14 0M15 15l6 6",
  arrow: "m9 6 6 6-6 6",
  close: "M6 6l12 12M6 18 18 6",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3M12 14v3",
};
const icon = (key) => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' + paths[key] + '"/></svg>';
document.querySelectorAll("[data-icon]").forEach((el) => (el.innerHTML = icon(el.dataset.icon)));
const fmt = (v, p = 0) =>
  v === null ? "—" : v.toLocaleString("fr-FR", { minimumFractionDigits: p, maximumFractionDigits: p });
const esc = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const option = (id, text, selected) =>
  '<option value="' +
  esc(id) +
  '" ' +
  (id === selected ? "selected" : "") +
  ">" +
  esc(text) +
  "</option>";
const unique = (list) => [...new Set(list)];
const listOptions = (list, value) => list.map((s) => option(s, s, value)).join("");
const tabs = {
  home: "Vue d’ensemble",
  bot: "Agents",
  office: "Organisations",
  models: "Modèles IA",
  log: "Journal",
};
const badge = (s) =>
  '<span class="pill ' +
  s +
  '">' +
  (s === "protected" ? icon("lock") : "<i></i>") +
  Fleet.types[s] +
  "</span>";
const identity = (a) =>
  '<div class="identity"><strong class="avatar a' +
  a.id +
  '">' +
  (a.locked ? icon("shield") : a.name[0]) +
  "</strong><div><b>" +
  a.name +
  "</b><small>" +
  a.sector +
  "</small></div></div>";
const empty = (message) => '<p class="empty">' + message + "</p>";
const storeKey = "asba.control.sandbox.v1";
let state = Fleet.initial(),
  tab = "home",
  days = 1,
  scope = [],
  view,
  selected,
  storage = true;
try {
  // Seules les commandes valides sont rejouées. Le catalogue est immuable.
  const saved = JSON.parse(sessionStorage.getItem(storeKey) || "[]");
  for (const e of saved) {
    if (!Number.isFinite(e.at)) throw Error();
    state = Fleet.change(state, e.id, e.action, e.version - 1, e.config);
    state.events[0].at = e.at;
  }
} catch {
  state = Fleet.initial();
  storage = false;
}
function save() {
  try {
    sessionStorage.setItem(storeKey, JSON.stringify([...state.events].reverse()));
    storage = true;
  } catch {
    storage = false;
  }
}
let toast;
function notify(msg) {
  $("toast").textContent = msg + (storage ? "" : " Stockage indisponible. Session temporaire.");
  $("toast").hidden = false;
  clearTimeout(toast);
  toast = setTimeout(() => ($("toast").hidden = true), 4500);
}
$("menu").innerHTML = Object.entries(tabs)
  .map(([k, name]) => '<button data-tab="' + k + '">' + icon(k) + name + "</button>")
  .join("");
$("status").innerHTML =
  option("", "Tous les états") +
  Object.entries(Fleet.types)
    .map(([id, title]) => option(id, title))
    .join("");
$("org").innerHTML =
  option("", "Toutes les organisations") + listOptions(unique(Fleet.rows(state).map((a) => a.org)));
function sites() {
  const rows = Fleet.rows(state).filter((a) => !$("org").value || a.org === $("org").value);
  $("site").innerHTML = option("", "Tous les sites") + listOptions(unique(rows.map((a) => a.site)));
}
function openTab(k, filter = "") {
  tab = k;
  $("query").value = filter;
  $("status").value = "";
  render();
  window.scrollTo(0, 0);
}
$("org").onchange = () => {
  sites();
  openTab(tab);
};
$("site").onchange = () => openTab(tab);
$("query").oninput = table;
$("status").onchange = table;
function render() {
  scope = Fleet.rows(state).filter(
    (a) =>
      (!$("org").value || a.org === $("org").value) && (!$("site").value || a.site === $("site").value),
  );
  view = Fleet.report(scope, days);
  $("title").textContent = tabs[tab];
  for (const el of $("menu").children)
    el.setAttribute("aria-current", el.dataset.tab === tab ? "page" : "false");
  $("overview").hidden = tab !== "home";
  $("directory").hidden = !["home", "bot"].includes(tab);
  $("other").hidden = !$("directory").hidden;
  if (tab === "home") dashboard();
  if (!$("directory").hidden) table();
  else extra();
}
function dashboard() {
  const span = days === 1 ? "24 h" : days + " jours";
  const data = [
    ["chat", "Conversations", fmt(view.total || null), "Sur " + span],
    [
      "speed",
      "Temps de réponse",
      view.delay ? fmt(view.delay / 1000, 2) + " s" : "—",
      "Moyenne pondérée",
    ],
    ["tick", "Résolution", view.resolved ? fmt(view.resolved, 1) + " %" : "—", "Demandes résolues"],
    ["euro", "Coût IA estimé", view.cost ? fmt(view.cost, 2) + " €" : "—", "Sur " + span],
  ];
  $("metrics").innerHTML = data
    .map(
      ([key, name, num, txt]) =>
        '<article><div class="metric">' +
        icon(key) +
        name +
        "</div><strong>" +
        num +
        "</strong><small>" +
        txt +
        "</small></article>",
    )
    .join("");
  for (const b of $("ranges").children) b.setAttribute("aria-pressed", Number(b.dataset.days) === days);
  $("source").textContent =
    "Historique fictif arrêté au 30 juin 2026 · Heure de Casablanca · NourIA exclue des calculs";
  draw();
  const colors = ["#07816c", "#eb9e30", "#718cba", "#ce5262", "#bdc8c8"];
  let offset = 0,
    arcs = "",
    legend = "";
  for (const [i, [key, label]] of Object.entries(Fleet.types).entries()) {
    const count = scope.filter((a) => a.status === key).length;
    const fraction = (100 * count) / scope.length;
    arcs +=
      '<circle cx="60" cy="60" r="50" pathLength="100" stroke="' +
      colors[i] +
      '" stroke-dasharray="' +
      Math.max(0, fraction - (fraction === 100 ? 0 : 0.9)) +
      ' 100" stroke-dashoffset="' +
      -offset +
      '"/>';
    offset += fraction;
    legend +=
      '<button data-state="' +
      key +
      '" ' +
      (!count ? "disabled" : "") +
      '><i style="background:' +
      colors[i] +
      '"></i>' +
      label +
      "<b>" +
      count +
      "</b></button>";
  }
  $("chart").innerHTML =
    '<div class="donut"><svg aria-hidden="true" viewBox="0 0 120 120">' +
    arcs +
    "</svg><div><strong>" +
    scope.length +
    "</strong><small>Agent" +
    (scope.length > 1 ? "s" : "") +
    "</small></div></div><div>" +
    legend +
    "</div>";
}
function draw() {
  const { series, before, total } = view;
  const cursor = $("cursor");
  cursor.parentElement.hidden = !total;
  if (!total) {
    cursor.oninput = null;
    cursor.removeAttribute("aria-valuetext");
    $("reading").textContent = "";
    $("plot").innerHTML = empty("Aucune télémétrie connectée pour NourIA.");
    return;
  }
  const w = Math.max(220, $("plot").clientWidth),
    h = 175,
    left = 43,
    end = w - 16;
  const max = 4 * Math.ceil(Math.max(...series, ...before) / 4);
  const x = (i) => left + ((end - left) * i) / (series.length - 1);
  const y = (v) => h - 8 - ((h - 21) * v) / max;
  const points = (a) => a.map((v, i) => x(i) + "," + y(v)).join(" ");
  const label = (i) => (days === 1 ? String(i).padStart(2, "0") + " h" : 31 - days + i + "/06");
  const old = (i) =>
    days === 1
      ? "29/06 · " + label(i)
      : new Date(Date.UTC(2026, 5, 31 - 2 * days + i)).toLocaleDateString("fr-FR", {
          timeZone: "UTC",
          day: "2-digit",
          month: "2-digit",
        });
  let svg =
    '<svg aria-hidden="true" width="100%" height="200"><defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="#10ae88" stop-opacity=".27"/><stop offset="1" stop-color="#10ae88" stop-opacity=".015"/></linearGradient></defs>';
  for (let i = 0; i <= 4; i++) {
    const v = (i * max) / 4;
    svg +=
      '<text text-anchor="end" x="35" y="' +
      (y(v) + 4) +
      '">' +
      fmt(v) +
      '</text><path d="M' +
      left +
      " " +
      y(v) +
      "H" +
      end +
      '" stroke="#e2e9e6" stroke-dasharray="4 4"/>';
  }
  const steps = Math.min(series.length - 1, Math.max(2, Math.floor((end - left) / 70)));
  for (let i = 0; i <= steps; i++) {
    const idx = Math.round((i * (series.length - 1)) / steps);
    svg += '<text text-anchor="middle" x="' + x(idx) + '" y="190">' + label(idx) + "</text>";
  }
  $("plot").innerHTML =
    svg +
    '<polygon fill="url(#shade)" points="' +
    left +
    "," +
    y(0) +
    " " +
    points(series) +
    " " +
    end +
    "," +
    y(0) +
    '"/><polyline points="' +
    points(before) +
    '" fill="none" stroke="#b37c31" stroke-width="2" stroke-dasharray="5 4"/><polyline points="' +
    points(series) +
    '" stroke-linejoin="round" fill="none" stroke="#00775f" stroke-width="3"/><g id="marker"></g></svg>';
  cursor.max = series.length - 1;
  function inspect(i) {
    cursor.value = i;
    const desc = label(i) + " · " + fmt(series[i]) + "  /  " + old(i) + " · " + fmt(before[i]);
    $("reading").textContent = desc;
    cursor.setAttribute("aria-valuetext", desc);
    $("marker").innerHTML =
      '<path stroke="#438875" stroke-dasharray="3 3" d="M' +
      x(i) +
      " 10V" +
      y(0) +
      '"/><circle fill="#00775f" stroke="white" stroke-width="2" cx="' +
      x(i) +
      '" cy="' +
      y(series[i]) +
      '" r="5"/>';
  }
  cursor.oninput = () => inspect(Number(cursor.value));
  $("plot").querySelector("svg").onclick = (e) =>
    inspect(
      Math.max(
        0,
        Math.min(
          series.length - 1,
          Math.round(
            ((e.clientX - $("plot").getBoundingClientRect().left - left) / (end - left)) *
              (series.length - 1),
          ),
        ),
      ),
    );
  inspect(series.indexOf(Math.max(...series)));
}
new ResizeObserver(() => {
  if (tab === "home" && view) draw();
}).observe($("plot"));
function table() {
  const norm = (s) =>
    s
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  const q = norm($("query").value.trim()),
    status = $("status").value;
  const list = scope.filter(
    (a) =>
      (!status || a.status === status) &&
      norm([a.name, a.org, a.site, a.sector, a.config?.model].join(" ")).includes(q),
  );
  $("listTitle").textContent = "Parc d’agents (" + list.length + ")";
  $("table").innerHTML = list.length
    ? "<table><thead><tr><th>Agent</th><th>Organisation et site</th><th>État actuel</th><th>Modèle configuré</th><th>Version</th><th></th></tr></thead><tbody>" +
      list
        .map(
          (a) =>
            '<tr data-agent="' +
            a.id +
            '"><td>' +
            identity(a) +
            "</td><td>" +
            a.org +
            "<small>" +
            a.site +
            "</small></td><td>" +
            badge(a.status) +
            "</td><td>" +
            (a.config?.model || "Non connecté") +
            "</td><td>" +
            (a.locked ? "—" : "v" + a.version) +
            '</td><td><button aria-label="Ouvrir ' +
            a.name +
            '">' +
            icon("arrow") +
            "</button></td></tr>",
        )
        .join("") +
      "</tbody></table>"
    : empty("Aucun agent ne correspond à ces filtres.");
}
function extra() {
  if (tab === "log") {
    const events = state.events.filter((e) => scope.some((a) => a.id === e.id));
    $("other").innerHTML =
      "<article><h2>Opérations simulées</h2>" +
      (events
        .map(
          (e) =>
            '<div class="log"><div><b>' +
            Fleet.rows(state)[e.id].name +
            " · " +
            Fleet.actions[e.action] +
            "</b><small>" +
            new Date(e.at).toLocaleString("fr-FR") +
            " · v" +
            e.version +
            " · " +
            e.config.model +
            " · " +
            e.config.profile +
            "</small></div>" +
            badge(e.after) +
            "</div>",
        )
        .join("") || empty("Aucune opération dans cette session.")) +
      "</article>";
    return;
  }
  const key = tab === "models" ? "model" : "org";
  const groups = unique(scope.map((a) => (key === "model" ? a.config?.model : a.org)).filter(Boolean));
  $("other").innerHTML =
    '<div class="groups">' +
    groups
      .map((name) => {
        const group = scope.filter((a) => (key === "model" ? a.config?.model : a.org) === name);
        return (
          "<article><h2>" +
          name +
          "</h2><small>" +
          (key === "model" ? "Configuration simulée" : group[0].sector) +
          "</small>" +
          group
            .map(
              (a) =>
                '<button class="group" data-agent="' +
                a.id +
                '"><span>' +
                a.name +
                "<small>" +
                a.site +
                "</small></span>" +
                icon("arrow") +
                "</button>",
            )
            .join("") +
          "</article>"
        );
      })
      .join("") +
    "</div>" +
    (groups.length ? "" : empty("Aucun modèle connecté."));
}
const drawer = $("drawer"),
  check = $("check");
function agent(id) {
  const a = Fleet.rows(state)[id];
  selected = a;
  const c = a.config;
  const head =
    '<div class="head"><h2 id="agentTitle">Fiche de l’agent</h2><button aria-label="Fermer" data-dismiss>' +
    icon("close") +
    '</button></div><div class="hero">' +
    identity(a) +
    badge(a.status) +
    "</div><p>" +
    a.org +
    " · " +
    a.site +
    "</p>";
  if (a.locked) {
    drawer.innerHTML =
      head +
      '<div class="note"><b>Assistant protégé</b><p>NourIA fonctionne indépendamment de ce panel. Son état réel est inconnu. La configuration et les commandes à distance sont désactivées.</p></div>';
  } else {
    const cmd = (k) =>
      '<button type="button" data-command="' +
      k +
      '" class="' +
      (k === "stop" ? "danger" : "outline") +
      '">' +
      Fleet.actions[k] +
      "</button>";
    const select = (key, title, list) =>
      "<label>" +
      title +
      '<select name="' +
      key +
      '">' +
      listOptions(list, c[key]) +
      "</select></label>";
    const field = (key, title, min, max) =>
      "<label>" +
      title +
      '<input type="number" required min="' +
      min +
      '" max="' +
      max +
      '" name="' +
      key +
      '" value="' +
      c[key] +
      '"></label>';
    const r = Fleet.report([a], days);
    drawer.innerHTML =
      head +
      '<div class="summary"><div><small>Réponse moyenne</small>' +
      fmt(r.delay / 1000, 2) +
      " s</div><div><small>Résolution</small>" +
      fmt(r.resolved, 1) +
      " %</div><div><small>Conversations</small>" +
      fmt(r.total) +
      "</div></div>" +
      "<small>Historique simulé · " +
      days +
      " j · 30 juin 2026</small>" +
      '<h3>Commandes de simulation</h3><div class="actions">' +
      Fleet.allowed(a)
        .filter((k) => !["save", "undo"].includes(k))
        .map(cmd)
        .join("") +
      "</div>" +
      "<h3>Configuration · v" +
      a.version +
      '</h3><form id="settings"><div class="grid">' +
      select("profile", "Profil de départ", Object.keys(Fleet.profiles)) +
      select("model", "Modèle", Fleet.models) +
      select("effort", "Raisonnement", ["Faible", "Moyen", "Élevé"]) +
      field("tokens", "Jetons en sortie", 16, 4096) +
      field("limit", "Appels / minute", 1, 120) +
      field("budget", "Budget / jour (€)", 1, 10000) +
      '</div><p>Ces réglages sont simulés dans cet onglet. Aucun appel API, aucune facturation.</p><div class="actions"><button class="primary">Appliquer les réglages</button>' +
      (a.prior ? cmd("undo") : "") +
      "</div></form>";
    const form = $("settings");
    form.elements.profile.onchange = (e) => {
      for (const [key, val] of Object.entries(Fleet.profiles[e.target.value]))
        form.elements[key].value = val;
    };
    form.onsubmit = (e) => {
      e.preventDefault();
      const cfg = Object.fromEntries(new FormData(form));
      for (const k of ["budget", "tokens", "limit"]) cfg[k] = Number(cfg[k]);
      confirmChange("save", cfg);
    };
  }
  if (!drawer.open) drawer.showModal();
}
function confirmChange(action, config) {
  const a = selected,
    reset = action === "reset";
  const text = reset ? "Réinitialiser la démonstration" : Fleet.actions[action] + " · " + a.name;
  const preview = config || a?.prior;
  const msg = reset
    ? "Les changements et le journal de cet onglet seront effacés."
    : ["save", "undo"].includes(action)
      ? preview.model +
        " · " +
        preview.profile +
        " · " +
        preview.effort +
        " · " +
        preview.tokens +
        " jetons · " +
        preview.limit +
        " appels/min · " +
        preview.budget +
        " €/jour"
      : "Seul cet agent fictif changera d’état. Les modifications non appliquées seront perdues.";
  check.innerHTML =
    '<h2 id="confirmation">' +
    text +
    " ?</h2><p>" +
    msg +
    '</p><p id="failure" role="alert"></p><div class="actions"><button class="outline" data-cancel>Annuler</button><button id="apply" class="' +
    (reset || action === "stop" ? "danger" : "primary") +
    '">Confirmer</button></div>';
  check.showModal();
  $("apply").onclick = () => {
    try {
      state = reset ? Fleet.initial() : Fleet.change(state, a.id, action, a.version, config);
      save();
      check.close();
      drawer.close();
      if (reset) {
        $("org").value = "";
        sites();
        days = 1;
        openTab("home");
      } else render();
      notify(
        reset
          ? "Démonstration réinitialisée."
          : "Simulation enregistrée · " + a.name + " · v" + state.agents[a.id].version,
      );
    } catch (err) {
      $("failure").textContent = err.message;
    }
  };
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("button,[data-agent]");
  if (!b) return;
  const d = b.dataset;
  if (d.tab) openTab(d.tab);
  if (d.days) {
    days = Number(d.days);
    render();
  }
  if (d.state) {
    openTab("bot");
    $("status").value = d.state;
    table();
  }
  if (d.command) confirmChange(d.command);
  if (b.closest("[data-agent]")) agent(Number(b.closest("[data-agent]").dataset.agent));
  if ("dismiss" in d) drawer.close();
  if ("cancel" in d) check.close();
  if (b.id === "reset") confirmChange("reset");
});
sites();
render();
if (!storage) notify("Session vierge.");
