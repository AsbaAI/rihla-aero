"use strict";
const $ = (id) => document.getElementById(id);
let token = "",
  data,
  timer,
  toast,
  tab = "activity",
  generation = 0,
  revision;
const captions = {
  "01": "01 · Présence",
  "02": "02 · Billet",
  "03": "03 · Affluence",
  usb: "Caméra USB",
  rtsp: "Caméra IP · RTSP",
  idle: "Repos",
  starting: "Démarrage",
  running: "En cours",
  stopped: "Arrêt",
  retrying: "Reconnexion",
  ended: "Lecture terminée",
  error: "Erreur",
  staff: "Personnel",
  medical: "Aide médicale",
  lost_child: "Enfant perdu",
};
const messages = {
  NO_RTSP: "Définissez RIHLA_RTSP_URL sur le serveur.",
  NO_YOLO: "Indiquez le fichier ONNX sur le serveur.",
  NO_LLM: "Configurez l’URL et le nom du modèle sur le serveur.",
  CAMERA_UNAVAILABLE: "Vérifiez la caméra et sa configuration.",
  DEVICE_IN_USE: "Cette source est déjà active sur une autre zone.",
  VISION_DISABLED: "La vision est suspendue.",
  ADMIN_LOCKED: "Accès refusé. Vérifiez la clé du serveur.",
  INVALID_INPUT: "Vérifiez les paramètres et les cadences.",
};
function make(tag, txt) {
  const el = document.createElement(tag);
  if (txt !== undefined) el.textContent = txt;
  return el;
}
function notice(msg) {
  $("message").textContent = msg;
  $("message").hidden = false;
  clearTimeout(toast);
  toast = setTimeout(() => ($("message").hidden = true), 7000);
}
function error(e) {
  notice(messages[e.message] || "Opération impossible. Vérifiez le serveur local.");
}
async function api(path, body) {
  const opts = {
    headers: { Authorization: "Bearer " + token, "X-Rihla": "1" },
    cache: "no-store",
    redirect: "error",
  };
  if (body) {
    opts.method = "POST";
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const r = await fetch("/v2/admin/" + path, opts);
  if (!r.ok) throw Error((await r.json()).detail);
  return r.json();
}
function metric(parent, title, v) {
  const div = make("div");
  div.className = "metric";
  div.append(make("span", title), make("b", v));
  parent.append(div);
  return div;
}
function rows(id, items) {
  $(id).replaceChildren();
  for (const pair of items) metric($(id), ...pair);
}
function command(text, fn) {
  const b = make("button", text);
  b.type = "button";
  b.onclick = async () => {
    b.disabled = true;
    try {
      await fn();
      await refresh();
    } catch (e) {
      error(e);
    } finally {
      b.disabled = false;
    }
  };
  return b;
}
function sources() {
  $("sources").replaceChildren();
  for (const role of ["kiosk", "corridor"]) {
    const block = make("article"),
      camera = role === "kiosk",
      source = make("select");
    source.setAttribute("aria-label", camera ? "Source borne" : "Source couloir");
    block.append(make("h2", camera ? "Présence à la borne" : "Passage central"));
    for (const key of camera ? ["01", "02", "usb", "rtsp"] : ["03", "usb", "rtsp"])
      source.add(new Option(captions[key], key));
    const kiosk = make("select");
    kiosk.setAttribute("aria-label", "Borne");
    for (const name of ["B01", "B02"]) kiosk.add(new Option(name, name));
    const item = data.sources[role];
    if (item) {
      source.value = item.source;
      kiosk.value = item.kiosk;
    }
    const status = make("div");
    status.id = role + "Live";
    block.append(status, source);
    if (camera) block.append(kiosk);
    const set = (s) => api("source", { source: s, role, kiosk: kiosk.value });
    block.append(
      command("Démarrer", () => set(source.value)),
      command("Arrêter", () => set("off")),
    );
    block.append(
      make(
        "p",
        camera
          ? "Détection de présence uniquement. Présentez les billets sur la borne avec votre accord."
          : "Le signal de ce couloir peut déclencher un nouveau calcul de trajet sur les deux bornes.",
      ),
    );
    $("sources").append(block);
  }
}
function render() {
  const d = data,
    c = d.totals;
  $("stamp").textContent =
    (d.settings.alert !== "off" ? "Exercice actif · " : "") +
    "Mise à jour " +
    new Date().toLocaleTimeString("fr-FR") +
    " · " +
    Math.floor(d.uptime_s / 60) +
    " min";
  $("kpis").replaceChildren();
  for (const [k, v] of [
    ["Sessions ouvertes", d.active_sessions],
    ["Accueils après 4 s", c.greetings || 0],
    ["Trajets en mémoire · 12 h", d.saved_journeys],
    ["Trajets calculés", c.routes || 0],
    ["Billets proposés", c.ticket_candidates || 0],
    ["Demandes en attente", d.requests.length],
  ]) {
    const cell = make("div");
    cell.append(make("span", k), make("b", v));
    $("kpis").append(cell);
  }
  const values = d.series.map((item) => (item.sensor_entries || 0) + (item.sensor_exits || 0));
  const max = Math.max(1, ...values);
  $("bars").replaceChildren(
    ...values.map((v, i) => {
      const col = make("span");
      col.style.height = (100 * v) / max + "%";
      col.title = new Date(d.series[i].minute * 60000).toLocaleTimeString("fr-FR") + " · " + v;
      return col;
    }),
  );
  $("flow").textContent =
    "Depuis le démarrage · " +
    (c.sensor_entries || 0) +
    " entrées, " +
    (c.sensor_exits || 0) +
    " sorties. Mesures du navigateur exclues.";
  $("requests").replaceChildren();
  if (!d.requests.length) $("requests").append(make("p", "Aucune demande en attente."));
  for (const item of d.requests) {
    const line = metric(
      $("requests"),
      item.kiosk + " · " + captions[item.kind] + " · " + new Date(item.time).toLocaleTimeString("fr-FR"),
      item.reference,
    );
    line.append(command("Acquitter", () => api("ack/" + item.reference, {})));
  }
  rows("resources", [
    ["CPU moyen", d.cpu_cores + " cœur(s)"],
    ["Traitement JPEG · p95", d.p95_ms == null ? "—" : d.p95_ms + " ms"],
    ["Images navigateur", c.browser_frames || 0],
    ["Images capteurs", c.sensor_frames || 0],
    ["Replis vidéo navigateur", c.fallback_frames || 0],
    ["Appels modèle", c.model_calls || 0],
    ["Jetons déclarés", c.tokens || 0],
  ]);
  rows("agents", [
    ["Questions", c.questions || 0],
    ["Réponses de recadrage", c.agent_guardrails || 0],
    ["Reprises B02", c.resumes || 0],
    ["Trajets refusés", c.refusals || 0],
    ["Calculs avec vidéo disponible", c.routes_with_film || 0],
    ["Détours", c.advice_DETOUR || 0],
    ["Marges serrées", c.advice_TIGHT || 0],
    ["Calculs avec pause", c.advice_PAUSE_SELECTED || 0],
    ["Demandes acquittées", c.ack || 0],
  ]);
  for (const role of ["kiosk", "corridor"]) {
    const s = d.sources[role];
    rows(
      role + "Live",
      s
        ? [
            ["Source", captions[s.source]],
            ["État", captions[s.status]],
            ["Moteur effectif", s.model],
            ["Images", s.frames],
            ["Objets estimés", s.last.count ?? "—"],
            ["Reconnexions", s.retries],
          ]
        : [["État", "À l’arrêt"]],
    );
  }
  const conf = (v) => (v ? "Configuré" : "À configurer");
  rows("systems", [
    ["Programme de vols", d.feed],
    ["Flux RTSP", conf(d.available.RTSP_URL)],
    ["Poids YOLO", conf(d.available.YOLO_ONNX)],
    ["Serveur LLM", conf(d.available.LLM_URL)],
    ["OCR Tesseract", d.ocr ? "Détecté" : "Non installé"],
  ]);
}
const types = {
  str: ["model", "alert", "ad", "ad_flight"],
  num: ["idle_fps", "active_fps", "threshold"],
  bool: ["guidance", "vision", "llm", "voice", "scan", "force_busy"],
};
const eventFields = ["team", "opponent", "stadium", "city", "time"];
function load() {
  revision = data.revision;
  const c = data.settings;
  for (const id of [...types.str, ...types.num]) $(id).value = c[id] ?? "";
  for (const id of types.bool) $(id).checked = c[id];
  $("event").checked = !!c.match;
  for (const id of eventFields) $(id).value = c.match?.[id] || "";
  $("closed").replaceChildren();
  for (const edge of data.edges) {
    const label = make("label"),
      box = make("input");
    box.type = "checkbox";
    box.value = edge;
    box.checked = c.closed.includes(edge);
    label.append(box, " " + edge);
    $("closed").append(label);
  }
}
function stopPreview() {
  const old = $("preview").querySelector("video");
  if (old) {
    old.pause();
    old.removeAttribute("src");
    old.load();
    old.remove();
  }
}
async function previewFilms() {
  const epoch = generation;
  $("filmPick").replaceChildren();
  $("filmFile").textContent = $("filmEdges").textContent = "";
  $("filmStatus").textContent = "Chargement du catalogue…";
  try {
    const catalog = await api("films");
    if (tab !== "films" || generation !== epoch) return;
    const rows = catalog.films;
    const count = rows.filter((row) => row.video).length;
    const active = catalog.enabled && data.settings.alert === "off";
    $("filmStatus").textContent = count + " / " + rows.length + " films disponibles · " +
      (active ? "Guidage vidéo actif" : "Lecture suspendue");
    for (const [index, row] of rows.entries()) {
      const name = row.filename.slice(4, -4).replaceAll("-", " · ");
      $("filmPick").add(new Option(row.kiosk + " → " + name + (row.video ? "" : " · indisponible"), index));
    }
    $("filmPick").onchange = () => {
      stopPreview();
      const row = rows[$("filmPick").selectedIndex];
      if (!row) return;
      $("filmFile").textContent = row.filename + (row.video
        ? " · " + row.video.duration_s + " s · " + row.video.source : " · repli sur le plan");
      $("filmEdges").textContent = row.edges.join(" → ");
      if (active && row.video) {
        const player = make("video");
        player.controls = player.playsInline = player.muted = true;
        player.preload = "metadata";
        player.src = row.video.url;
        player.setAttribute("aria-label", row.filename);
        $("preview").append(player);
      }
    };
    const pos = rows.findIndex((row) => row.filename === "b01-zone1-direct.mp4");
    if (pos >= 0) $("filmPick").selectedIndex = pos;
    $("filmPick").onchange();
  } catch (e) {
    if (epoch === generation) error(e);
  }
}
function show(name) {
  stopPreview();
  tab = name;
  if (tab === "films") previewFilms();
  for (const b of document.querySelectorAll("[data-tab]")) {
    const on = b.dataset.tab === tab;
    b.setAttribute("aria-pressed", String(on));
    $(b.dataset.tab).hidden = !on;
  }
  $("apply").hidden = !["policy", "campaign"].includes(tab);
}
for (const button of document.querySelectorAll("[data-tab]"))
  button.onclick = () => show(button.dataset.tab);
async function refresh(initial = false) {
  const id = generation;
  clearTimeout(timer);
  try {
    const next = await api("overview");
    if (id !== generation) return;
    const changed = data && data.revision !== next.revision;
    data = next;
    if (!initial && changed && tab === "films") {
      stopPreview();
      previewFilms();
    }
    if (initial) {
      sources();
      load();
      show("activity");
      $("content").hidden = $("out").hidden = false;
      $("access").hidden = true;
    }
    render();
  } catch (e) {
    if (initial || e.message === "ADMIN_LOCKED") lock();
    error(e);
  } finally {
    if (id === generation && token) {
      clearTimeout(timer);
      timer = setTimeout(() => refresh(), 2500);
    }
  }
}
$("settings").onsubmit = async (e) => {
  e.preventDefault();
  if (revision !== data.revision)
    return notice("Réglages modifiés ailleurs. Annulez les modifications pour les recharger.");
  const cfg = {};
  for (const k of types.str) cfg[k] = $(k).value.trim();
  cfg.ad_flight = cfg.ad_flight || null;
  for (const k of types.num) cfg[k] = Number($(k).value);
  for (const k of types.bool) cfg[k] = $(k).checked;
  cfg.closed = [...document.querySelectorAll("#closed input:checked")].map((b) => b.value);
  cfg.match = $("event").checked
    ? Object.fromEntries(eventFields.map((k) => [k, $(k).value.trim()]))
    : null;
  try {
    const r = await api("config", cfg);
    await refresh();
    load();
    notice(r.restart_sources ? "Configuration appliquée. Capteurs arrêtés." : "Configuration appliquée.");
  } catch (ex) {
    error(ex);
  }
};
$("revert").onclick = () => load();
$("download").onclick = () => {
  const keys = [
    "minute",
    "sensor_entries",
    "sensor_exits",
    "sensor_frames",
    "browser_frames",
    "routes",
    "sessions",
    "questions",
    "model_calls",
    "tokens",
  ];
  const csv = [keys.join(","), ...data.series.map((r) => keys.map((k) => r[k] || 0).join(","))].join(
    "\n",
  );
  const a = make("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = "rihla-60min.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
function lock() {
  stopPreview();
  generation++;
  token = "";
  data = null;
  clearTimeout(timer);
  $("content").hidden = $("out").hidden = true;
  $("access").hidden = false;
  $("requests").replaceChildren();
  $("settings").reset();
}
$("access").onsubmit = (e) => {
  e.preventDefault();
  token = $("key").value;
  $("key").value = "";
  generation++;
  refresh(true);
};
$("out").onclick = lock;
window.addEventListener("pagehide", lock);
