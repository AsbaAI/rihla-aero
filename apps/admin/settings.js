"use strict";
// Brouillons partagés entre les onglets, sans conserver de secret ni toucher
// aux réglages en cours lors de la relève périodique des compteurs.
let fixtures = [],
  activeFixture,
  editingFixture,
  ticketUrl,
  ticketKey;
const matchFields = [
  "team",
  "opponent",
  "event_id",
  "stadium",
  "city",
  "time",
  "phase",
  "team_color",
  "opponent_color",
  "team_score",
  "opponent_score",
  "jersey",
];
const services = ["commercial", "baggage", "checkin", "connection", "transport"];
function clearTicket() {
  ticketKey = null;
  if (ticketUrl) URL.revokeObjectURL(ticketUrl);
  ticketUrl = null;
  $("qr").removeAttribute("src");
  $("saveQr").removeAttribute("href");
  $("ticketBox").hidden = true;
  $("qrNotice").hidden = false;
  $("qrNotice").textContent = "Le QR de test sera disponible après publication du match.";
}
async function updateTicket() {
  const match = data.settings.match;
  const key = match && data.settings.alert === "off" ? data.revision + "/" + match.event_id : null;
  if (ticketKey === key) return;
  clearTicket();
  if (!key) return;
  ticketKey = key;
  const epoch = generation;
  try {
    const blob = await api("match-ticket/" + match.event_id + ".png", undefined, true);
    if (epoch !== generation || ticketKey !== key) return;
    ticketUrl = URL.createObjectURL(blob);
    $("qr").src = $("saveQr").href = ticketUrl;
    $("saveQr").download = "NourIA-match-" + match.event_id + ".png";
    $("qrNotice").hidden = true;
    $("ticketBox").hidden = false;
    $("printedMatch").textContent = match.team + " – " + match.opponent;
    $("ticketCode").textContent = "RIHLA:MATCH:" + match.event_id;
  } catch {
    if (epoch !== generation || ticketKey !== key) return;
    ticketKey = null;
    $("qrNotice").textContent = "QR indisponible. Vérifiez le match publié.";
  }
}
function eventLabel(m) {
  return (m.team || "Équipe 1") + " – " + (m.opponent || "Équipe 2");
}
function paintScoreboard() {
  const m = editingFixture;
  const noScore = m.phase === "upcoming";
  $("team_score").disabled = $("opponent_score").disabled = noScore;
  $("team_score").required = $("opponent_score").required = m.phase === "finished";
  const board = $("scoreboard");
  board.replaceChildren();
  for (const key of ["team", "opponent"]) {
    const row = make("div"),
      shirt = make("i");
    shirt.style.backgroundColor = m[key + "_color"];
    row.append(
      shirt,
      make("bdi", m[key] || "Équipe"),
      make("strong", noScore ? "" : (m[key + "_score"] ?? "–")),
    );
    board.append(row);
  }
  $("matchPlace").textContent = [$("phase").selectedOptions[0].text, m.stadium, m.city, m.time]
    .filter(Boolean)
    .join(" · ");
  const complete = m.team_score != null && m.opponent_score != null;
  $("fanGreeting").textContent = noScore
    ? "Bonne chance à l’équipe choisie."
    : m.phase === "live"
      ? "Encouragements pendant le match."
      : !complete
        ? "Saisissez les deux scores pour déterminer le résultat."
        : m.team_score === m.opponent_score
          ? "Match nul · Félicitations aux deux équipes."
          : "Félicitations aux supporters de " +
            (m.team_score > m.opponent_score ? m.team : m.opponent) +
            " et bon courage à ceux de " +
            (m.team_score > m.opponent_score ? m.opponent : m.team) +
            ".";
  $("eventState").textContent = activeFixture
    ? "Match publié après application · " + eventLabel(activeFixture)
    : "Après application, aucun match ne sera visible.";
  for (const [index, item] of fixtures.entries()) {
    $("eventPicker").options[index].text =
      (item === activeFixture ? "● " : "") + eventLabel(item) + " · " + item.event_id;
  }
}
function setPaletteFields(key, item) {
  const accent = item[key + "_accent"];
  $(key + "_detail").checked = !!accent;
  $(key + "_trim").hidden = !accent;
  $(key + "_accent").value = accent || "#ffffff";
  const kit = Object.entries(data.kits || {}).find(([, [name, main, detail]]) =>
    item[key] === name && item[key + "_color"]?.toLowerCase() === main.toLowerCase() &&
    accent?.toLowerCase() === detail.toLowerCase());
  $(key + "_kit").value = kit?.[0] || "";
}
function editFixture(item) {
  editingFixture = item;
  $("matchEditor").hidden = $("matchEditor").disabled = $("scorecard").hidden = !item;
  $("noMatch").hidden = !!item;
  $("deleteMatch").disabled = $("eventPicker").disabled = !item;
  $("sampleMatch").disabled = $("addMatch").disabled = fixtures.length >= 12;
  $("eventCount").textContent = fixtures.length + " / 12";
  $("eventPicker").replaceChildren(...fixtures.map((m, i) => new Option(eventLabel(m), i)));
  if (!item) {
    $("eventPicker").add(new Option("Aucun match", ""));
    return;
  }
  $("eventPicker").value = fixtures.indexOf(item);
  for (const id of matchFields) {
    if (id === "jersey") $(id).checked = item.jersey;
    else $(id).value = item[id] ?? "";
  }
  for (const key of ["team", "opponent"]) setPaletteFields(key, item);
  $("event").checked = item === activeFixture;
  paintScoreboard();
}
function newFixture(sample) {
  if (fixtures.length >= 12) return;
  let i = 1;
  const nextId = () => "MATCH" + String(i).padStart(2, "0");
  while (fixtures.some((m) => m.event_id === nextId())) i++;
  const fixture = {
    event_id: nextId(),
    phase: "upcoming",
    jersey: false,
    team_color: "#C1272D",
    opponent_color: "#1559B7",
    team_score: null,
    opponent_score: null,
    team: "",
    opponent: "",
    stadium: "",
    city: "",
    time: "",
  };
  if (sample)
    Object.assign(fixture, {
      team: "Atlas",
      opponent: "Lions",
      city: "Casablanca",
      stadium: "Stade démo",
      time: "Samedi · 19 h",
      jersey: true,
    });
  fixtures.push(fixture);
  if (!activeFixture) activeFixture = fixture;
  editFixture(fixture);
  markDirty();
  $("team").focus();
}
function fixtureError(m) {
  if (!/^[A-Z0-9]{2,16}$/.test(m.event_id))
    return "Code attendu · 2 à 16 lettres majuscules ou chiffres.";
  if (fixtures.some((other) => other !== m && other.event_id === m.event_id))
    return "Chaque rencontre doit avoir un code distinct.";
  if (["team", "opponent", "stadium", "city", "time"].some((k) => !m[k] || /[<>]/.test(m[k])))
    return "Complétez les équipes, le stade, la ville et l’horaire du match.";
  if (m.team.toLowerCase() === m.opponent.toLowerCase())
    return "Les deux équipes doivent être distinctes.";
  if (
    (m.team_score == null) !== (m.opponent_score == null) ||
    (m.phase === "finished" && m.team_score == null) ||
    [m.team_score, m.opponent_score].some(
      (x) => x != null && (!Number.isInteger(x) || x < 0 || x > 99),
    )
  )
    return "Saisissez les deux scores, de 0 à 99.";
}
function initSettings() {
  $("addMatch").onclick = () => newFixture(false);
  $("sampleMatch").onclick = () => newFixture(true);
  $("deleteMatch").onclick = () => {
    if (!editingFixture) return;
    fixtures.splice(fixtures.indexOf(editingFixture), 1);
    if (activeFixture === editingFixture) activeFixture = null;
    editFixture(activeFixture || fixtures[0]);
    markDirty();
    notice("Retrait en attente. Appliquez les réglages ou annulez les modifications.");
  };
  $("eventPicker").onchange = () => editFixture(fixtures[$("eventPicker").selectedIndex]);
  $("matchEditor").oninput = (e) => {
    const el = e.target,
      id = el.id;
    const kitField = /^(team|opponent)_(kit|detail|accent)$/.exec(id);
    if (kitField) {
      const [, key, field] = kitField;
      if (field === "kit" && el.value) {
        const [name, main, accent] = data.kits[el.value];
        editingFixture[key] = $(key).value = name;
        editingFixture[key + "_color"] = $(key + "_color").value = main;
        editingFixture[key + "_accent"] = accent;
        setPaletteFields(key, editingFixture);
      } else if (field !== "kit") {
        const enabled = $(key + "_detail").checked;
        $(key + "_trim").hidden = !enabled;
        editingFixture[key + "_accent"] = enabled ? $(key + "_accent").value : null;
        $(key + "_kit").value = "";
      }
    } else if (id === "event") activeFixture = el.checked ? editingFixture : null;
    else if (matchFields.includes(id)) {
      if (/^(team|opponent)(_color)?$/.test(id)) $(id.split("_")[0] + "_kit").value = "";
      if (id === "event_id") el.value = el.value.toUpperCase();
      editingFixture[id] =
        el.type === "number"
          ? el.value === ""
            ? null
            : el.valueAsNumber
          : el.type === "checkbox"
            ? el.checked
            : el.value.trim();
      if (id === "phase" && el.value === "upcoming") {
        $("team_score").value = $("opponent_score").value = "";
        editingFixture.team_score = editingFixture.opponent_score = null;
      }
    }
    paintScoreboard();
  };
  $("tryLlm").onclick = async () => {
    const epoch = generation;
    $("tryLlm").disabled = true;
    $("llmResult").textContent = "Vérification…";
    try {
      const r = await api("llm/test", {});
      if (epoch !== generation) return;
      const report = {
        local: "Mode local actif. Aucun appel externe.",
        unavailable: "Fournisseur indisponible. Traitement local.",
        limited: "Limite atteinte. Traitement local.",
        fallback: "Réponse absente ou invalide. Repli local.",
        ok: "Réponse du modèle reçue.",
      };
      $("llmResult").textContent =
        report[r.status] +
        " Choix · " +
        (r.choice === "checkin" ? "enregistrement" : "café") +
        " · " +
        r.tokens +
        " jetons déclarés.";
    } catch (e) {
      if (epoch === generation) {
        $("llmResult").textContent = "Test interrompu.";
        error(e);
      }
    } finally {
      $("tryLlm").disabled = false;
    }
  };
}
const kiosks = ["B01", "B02"];
function previewJourney() {
  $("gestures").disabled = !$("vision").checked;
  $("gestureNote").textContent = $("gestures").disabled
    ? "Activation suspendue. Autorisez l’analyse vidéo dans Paramètres."
    : "Avec accord, un mouvement maintenu dans une zone valide le choix.";
  $("offer_comfort").disabled = !$("comfort").checked;
  $("couponNote").textContent = $("agent_commercial").checked
    ? "Le bon de 10 % expire au plus tard à la fin de la marge disponible. Les bons sont réservés aux vols fictifs."
    : "Bons et boutique suspendus. Activez les offres commerciales dans IA & agents.";
  const tile = $("zellige");
  const size = $("arrow_size");
  $("journey").style.setProperty(
    "--tile-opacity",
    tile.validity.valid ? tile.valueAsNumber / 100 : 0,
  );
  $("journey").style.setProperty(
    "--arrow-scale",
    size.validity.valid ? size.valueAsNumber / 100 : 1,
  );
  const directions = ["Tout droit", "À gauche", "Demi-tour", "À droite"];
  for (const kiosk of kiosks) {
    const angle = Number($("orientation" + kiosk).value);
    const icon = make("span", "↑");
    icon.setAttribute("aria-hidden", "true");
    icon.style.rotate = -angle + "deg";
    $("preview" + kiosk).replaceChildren(icon, kiosk + " · " + directions[angle / 90]);
  }
}
function loadSettings() {
  const c = data.settings,
    policy = data.llm;
  for (const key of ["team", "opponent"])
    $(key + "_kit").replaceChildren(new Option("Personnalisée", ""),
      ...Object.entries(data.kits || {}).map(([code, [name]]) => new Option(name, code)));
  fixtures = structuredClone(c.events);
  activeFixture = c.match ? structuredClone(c.match) : null;
  if (activeFixture) fixtures.unshift(activeFixture);
  editFixture(fixtures[0]);
  for (const k of flowZones) $("zone" + k).value = c.zone_labels[k];
  for (const k of services) $("agent_" + k).checked = c.agents[k];
  for (const k of kiosks) $("orientation" + k).value = c.orientation[k];
  previewJourney();
  $("llm_model").replaceChildren(
    new Option(
      policy.models.length ? "Par défaut · " + policy.models[0] : "Aucun modèle configuré",
      "",
    ),
    ...policy.models.map((m) => new Option(m, m)),
  );
  $("llm_model").value = c.llm_model || "";
  $("llm").disabled = !policy.configured && !c.llm;
  $("llm_effort").value = c.llm_effort;
  $("llm_effort").disabled = policy.api !== "responses";
  $("llm_calls_per_min").placeholder = String(policy.limit_per_min);
  $("llm_calls_per_min").value = c.llm_calls_per_min ?? "";
  $("llm_max_tokens").value = c.llm_max_tokens;
  $("llmResult").textContent = "";
  $("effortHint").textContent =
    policy.api === "responses"
      ? "L’effort dépend des capacités du modèle choisi."
      : "L’effort est disponible avec l’API Responses.";
  $("modelStatus").textContent = {
    local: "Mode local",
    ready: "Configuré",
    unavailable: "Indisponible",
  }[policy.status];
  $("modelHint").textContent = policy.configured
    ? "API " +
      (policy.api === "responses" ? "Responses" : "Chat Completions") +
      " · Les clés restent sur le serveur."
    : "Pour activer le modèle, configurez le fournisseur et les modèles autorisés sur le serveur.";
  $("limits").textContent =
    "Plafond serveur · " +
    policy.limit_per_min +
    " appels/min. Débit effectif configuré · " +
    policy.calls_per_min +
    "/min.";
}
function readSettings(cfg) {
  for (const m of fixtures) {
    const problem = fixtureError(m);
    if (problem) {
      show("campaign");
      editFixture(m);
      notice(problem);
      return false;
    }
  }
  const invalid = $("settings").querySelector("input:invalid, select:invalid");
  if (invalid) {
    show(invalid.closest("section").id);
    invalid.reportValidity();
    return false;
  }
  cfg.match = activeFixture;
  cfg.events = fixtures.filter((m) => m !== activeFixture);
  cfg.zone_labels = Object.fromEntries(flowZones.map((k) => [k, $("zone" + k).value.trim()]));
  cfg.orientation = Object.fromEntries(kiosks.map((k) => [k, Number($("orientation" + k).value)]));
  cfg.agents = Object.fromEntries(services.map((k) => [k, $("agent_" + k).checked]));
  cfg.llm_model = $("llm_model").value || null;
  cfg.llm_calls_per_min = Number($("llm_calls_per_min").value) || null;
  cfg.llm_max_tokens = Number($("llm_max_tokens").value);
  cfg.llm_effort = $("llm_effort").value;
  return true;
}
