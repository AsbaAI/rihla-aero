"use strict";
const $ = (id) => document.getElementById(id);
let token = "",
  data,
  timer,
  toast,
  tab = "activity",
  generation = 0,
  revision,
  dirty = false,
  polling = 0;
const captions = {
  "01": "01 · Présence",
  "02": "02 · Billet",
  "03": "03 · Affluence",
  usb: "Caméra USB",
  rtsp: "Caméra IP · RTSP",
  off: "À l’arrêt",
  disabled: "Suspendue",
  stale: "Signal perdu",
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
// Les mêmes libellés servent à la fermeture des passages et à la lecture des films.
const passages = {
  central_in: "B01 → Escalier central",
  central_out: "Escalier central → B02",
  east_in: "B01 → Ascenseur",
  east_out: "Ascenseur → B02",
  cafe_in: "B01 → Café",
  cafe_out: "Café → B02",
  hall_a: "B02 → Galerie A",
  hall_b: "B02 → Galerie B (B03)",
  hallB_hallA: "B03 → Galerie A",
  gate_a01: "Galerie A → Porte A01",
  gate_a03: "Galerie A → Porte A03",
  gate_b04: "B03 → Porte B04",
};
const amenities = { help: "Information", wc: "Toilettes", prayer: "Salle de prière", train: "Gare", cafe: "Café" };
function passage(id) {
  const [origin, service] = id.split("_");
  const kiosk = { b01: "B01", checkin: "B02", hallB: "B03" }[origin];
  return passages[id] || (kiosk && amenities[service] ? kiosk + " → " + amenities[service] : id);
}
const messages = {
  CONFIG_CHANGED:
    "Ce profil a été modifié ailleurs. Rechargez-le avant d’appliquer vos changements.",
  CONFIG_WRITE_FAILED: "Échec de la sauvegarde. Les réglages précédents restent en vigueur.",
  MODEL_NOT_ALLOWED: "Modèle absent de la liste autorisée.",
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
async function api(path, body, image = false) {
  const opts = {
    headers: { Authorization: "Bearer " + token, "X-Rihla": "1" },
    cache: "no-store",
    redirect: "error",
  };
  if (path === "config") opts.headers["If-Match"] = String(revision);
  if (body) {
    opts.method = "POST";
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const r = await fetch("/v2/admin/" + path, opts);
  if (!r.ok) throw Error((await r.json()).detail);
  return image ? r.blob() : r.json();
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
      const epoch = generation;
      await fn();
      if (epoch === generation) await refresh();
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
    for (const name of kiosks) kiosk.add(new Option(name, name));
    source.id = role + "Input";
    if (camera) kiosk.id = "assignedKiosk";
    const item = data.sources[role];
    if (item) {
      source.value = item.source;
      kiosk.value = item.kiosk;
    }
    const status = make("div");
    status.id = role + "Live";
    block.append(status, source);
    if (camera) block.append(kiosk);
    const set = async (s) => {
      await api("source", { source: s, role, kiosk: kiosk.value });
      if (s !== "off") {
        $("origin").value = ["01", "02", "03"].includes(s) ? "clip" : "live";
        $("zone").value = "all";
        notice("Source lancée. Consultez les mesures dans Flux par zone.");
      }
    };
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
    "Mis à jour à " +
    new Date().toLocaleTimeString("fr-FR", { timeZone: "Africa/Casablanca" }) +
    " · toutes les 2,5 s";
  $("stale").hidden = true;
  $("connection").textContent = "Connecté";
  $("drill").hidden = d.settings.alert === "off";
  $("exportFlow").disabled = false;
  $("download").disabled = false;
  if (tab === "campaign") updateTicket();
  renderFlows();
  $("kpis").replaceChildren();
  for (const [k, v] of [
    ["Sessions ouvertes", d.active_sessions],
    ["Accueils après 4 s", c.greetings || 0],
    ["Trajets réutilisables", d.saved_journeys],
    ["Trajets calculés", c.routes || 0],
    ["Billets proposés", c.ticket_candidates || 0],
    ["Demandes en attente", d.requests.length],
  ]) {
    const cell = make("div");
    cell.append(make("span", k), make("b", v));
    $("kpis").append(cell);
  }
  rows("agentActivity", [
    ["Vols", c.agent_flight || 0],
    ["Services", c.agent_poi || 0],
    ["Événements", c.agent_event || 0],
    ["Transport", c.agent_transport || 0],
    ["Correspondances", c.agent_connection || 0],
    ["Bagages", c.agent_baggage || 0],
    ["Enregistrement", c.agent_checkin || 0],
    ["Assistance", c.agent_assistance || 0],
  ]);
  $("requests").replaceChildren();
  if (!d.requests.length) $("requests").append(make("p", "Aucune demande en attente."));
  for (const item of d.requests) {
    const line = metric(
      $("requests"),
      item.kiosk +
        " · " +
        captions[item.kind] +
        " · " +
        new Date(item.time).toLocaleTimeString("fr-FR"),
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
    ["Reprises interbornes", c.resumes || 0],
    ["Tenue · suggestions / essais consentis à B02 et B03", c.outfit_trials
      ? (c.outfit_hints || 0) + " / " + c.outfit_trials + " (" +
        Math.round(100 * (c.outfit_hints || 0) / c.outfit_trials) + " %)" : "—"],
    ["Trajets refusés", c.refusals || 0],
    ["Calculs avec vidéo disponible", c.routes_with_film || 0],
    ["Détours", c.advice_DETOUR || 0],
    ["Marges serrées", c.advice_TIGHT || 0],
    ["Pauses café", c.advice_PAUSE_SELECTED || 0],
    ["Visites de boutique", c.advice_SHOP_SELECTED || 0],
    ["Attentes sur place", c.advice_STAY_SELECTED || 0],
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
  str: ["model", "alert", "ad", "ad_flight", "voice_style"],
  num: [
    "idle_fps",
    "active_fps",
    "threshold",
    "presence_ms",
    "voice_rate",
    "zellige",
    "arrow_seconds",
    "arrow_size",
    "priority_minutes",
    "coffee_minutes",
    "shopping_minutes",
    "coupon_minutes",
  ],
  bool: [
    "guidance",
    "vision",
    "llm",
    "voice",
    "scan",
    "force_busy",
    "gestures",
    "comfort",
    "offer_comfort",
  ],
};
function load() {
  revision = data.revision;
  const c = data.settings;
  for (const id of [...types.str, ...types.num]) $(id).value = c[id] ?? "";
  for (const id of types.bool) $(id).checked = c[id];
  loadSettings();
  dirty = false;
  $("saved").textContent = data.persistent
    ? "Profil enregistré sur le serveur"
    : "Profil temporaire en mémoire";
  $("closed").replaceChildren();
  for (const edge of data.edges) {
    const label = make("label"),
      box = make("input");
    box.type = "checkbox";
    box.value = edge;
    box.checked = c.closed.includes(edge);
    label.title = edge;
    label.append(box, " " + passage(edge));
    $("closed").append(label);
  }
}
function markDirty() {
  dirty = true;
  $("saved").textContent = "Modifications en attente";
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
    $("filmStatus").textContent =
      count +
      " / " +
      rows.length +
      " films disponibles · " +
      (active ? "Guidage vidéo actif" : "Lecture suspendue");
    for (const [index, row] of rows.entries()) {
      const name = row.filename.slice(4, -4).replaceAll("-", " · ");
      $("filmPick").add(
        new Option(row.kiosk + " → " + name + (row.video ? "" : " · indisponible"), index),
      );
    }
    $("filmPick").onchange = () => {
      stopPreview();
      const row = rows[$("filmPick").selectedIndex];
      if (!row) return;
      $("filmFile").textContent =
        row.filename +
        (row.video
          ? " · " + row.video.duration_s + " s · " + row.video.source
          : " · repli sur le plan");
      $("filmEdges").textContent = row.edges.map(passage).join(" · ");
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
    if (on) $("pageTitle").textContent = b.textContent.trim();
  }
  $("apply").hidden = !$("settings").contains($(tab)) && !dirty;
  if (tab === "campaign") updateTicket();
  renderFlows();
  window.scrollTo(0, 0);
}
for (const button of document.querySelectorAll("[data-tab]"))
  button.onclick = () => show(button.dataset.tab);
async function refresh(initial = false, saved = false) {
  const id = generation,
    call = ++polling;
  clearTimeout(timer);
  try {
    const next = await api("overview");
    if (id !== generation || call !== polling) return false;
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
    if (saved || (changed && !dirty)) load();
    if (revision !== data.revision && dirty)
      $("saved").textContent = "Le profil a changé ailleurs. Annulez pour recharger.";
    render();
    return true;
  } catch (e) {
    if (id !== generation || call !== polling) return false;
    if (initial || e.message === "ADMIN_LOCKED") {
      lock();
      error(e);
    } else {
      $("stale").hidden = false;
      $("connection").textContent = "Hors ligne";
      $("exportFlow").disabled = $("download").disabled = true;
      for (const key of flowZones) {
        const row = $("row-" + key);
        if (row) {
          row.cells[1].textContent = "Signal indisponible";
          row.cells[2].textContent = "—";
        }
      }
      clearTicket();
    }
    return false;
  } finally {
    if (id === generation && call === polling && token && !document.hidden) {
      clearTimeout(timer);
      timer = setTimeout(() => refresh(), 2500);
    }
  }
}
initSettings();
$("settings").oninput = (e) => {
  if (e.target.id !== "eventPicker") markDirty();
  if (
    [
      "vision",
      "agent_commercial",
      "comfort",
      ...kiosks.map((k) => "orientation" + k),
      "arrow_size",
      "zellige",
    ].includes(e.target.id)
  )
    previewJourney();
};
$("openSources").onclick = () => show("cameras");
$("exportFlow").onclick = exportFlows;
for (const id of ["period", "origin", "zone"])
  $(id).onchange = () => {
    inspectedMinute = null;
    renderFlows();
  };
document.addEventListener("visibilitychange", () => {
  if (document.hidden) clearTimeout(timer);
  else if (token && data) refresh();
});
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
  if (!readSettings(cfg)) return;
  const epoch = generation;
  const submit = $("apply").querySelector("button");
  submit.disabled = true;
  try {
    const result = await api("config", cfg);
    if (epoch !== generation) return;
    if (await refresh(false, true)) {
      notice(
        result.restart_sources
          ? "Configuration appliquée. Capteurs arrêtés."
          : "Configuration appliquée sur les bornes.",
      );
      if (!$("settings").contains($(tab))) $("apply").hidden = true;
    } else if (epoch === generation)
      notice("Profil enregistré. Vérifiez les réglages à la reconnexion.");
  } catch (ex) {
    if (epoch === generation) error(ex);
  } finally {
    submit.disabled = false;
  }
};
$("revert").onclick = () => {
  load();
  show(tab);
  notice("Réglages du serveur rechargés.");
};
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
  const csv = [
    keys.join(","),
    ...data.series.map((r) => keys.map((k) => r[k] || 0).join(",")),
  ].join("\n");
  downloadCsv("NourIA-60min", [csv]);
};
function lock() {
  stopPreview();
  generation++;
  token = "";
  data = null;
  fixtures = [];
  activeFixture = editingFixture = null;
  clearTicket();
  $("message").hidden = true;
  $("zone").value = "all";
  $("origin").value = "live";
  $("period").value = "15";
  inspectedMinute = null;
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
