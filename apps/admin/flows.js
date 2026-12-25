"use strict";
// Les mesures restent agrégées par minute. Un trou de capture n'est jamais
// converti en une minute au cours de laquelle personne n'est passé.
const kiosks = ["B01", "B02", "B03"];
const flowZones = [...kiosks, "CENTRAL"];
const moroccoTime = new Intl.DateTimeFormat("fr-FR", {
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Africa/Casablanca",
});
const minuteText = (minute) => moroccoTime.format(minute * 60000);
let inspectedMinute;
function summarize(samples) {
  const present = samples.filter(Boolean);
  if (!present.length) return {};
  return {
    entries: present.reduce((sum, s) => sum + s.entries, 0),
    exits: present.reduce((sum, s) => sum + s.exits, 0),
    peak: Math.max(...present.map((s) => s.peak)),
  };
}
function zoneName(key) {
  return (key === "CENTRAL" ? "" : key + " · ") + data.settings.zone_labels[key];
}
function selectedZones() {
  return $("zone").value === "all" ? flowZones : [$("zone").value];
}
function seriesFor(key) {
  return data.zones[key].series.slice(-Number($("period").value));
}
function flowTable(origin) {
  const rows = $("zoneRows");
  for (const key of flowZones) {
    const sensor = data.zones[key],
      list = seriesFor(key);
    let row = document.getElementById("row-" + key);
    if (!row) {
      row = make("tr");
      row.id = "row-" + key;
      for (let i = 0; i < 7; i++) row.append(make("td"));
      const button = make("button");
      button.className = "text";
      button.onclick = () => {
        $("zone").value = $("zone").value === key ? "all" : key;
        inspectedMinute = null;
        renderFlows();
      };
      row.cells[0].append(button);
      rows.append(row);
    }
    const selected = key === $("zone").value;
    row.classList.toggle("selected", selected);
    const button = row.cells[0].firstChild;
    button.textContent = zoneName(key);
    button.setAttribute("aria-pressed", selected);
    const stats = summarize(list.map((s) => s[origin]));
    const observed = sensor.kind === origin && sensor.count != null && $("stale").hidden;
    const alert = observed && key === "CENTRAL" && sensor.busy;
    const status = captions[sensor.status] || sensor.status;
    row.cells[1].textContent =
      (sensor.source ? (captions[sensor.source] || sensor.source) + " · " : "") +
      (alert ? "Affluence élevée" : status);
    row.cells[1].className = alert ? "hot" : "";
    row.cells[2].textContent = observed ? sensor.count : "—";
    row.cells[3].textContent = stats.entries ?? "—";
    row.cells[4].textContent = stats.exits ?? "—";
    row.cells[5].textContent = stats.peak ?? "—";
    row.cells[6].textContent = key === "CENTRAL" ? "—" : list.reduce((n, s) => n + s.sessions, 0);
  }
}
function renderFlows() {
  if (!data || tab !== "activity") return;
  const origin = $("origin").value;
  for (const [i, key] of flowZones.entries()) {
    if (!$("zone").options[i + 1]) $("zone").add(new Option(zoneName(key), key));
    else if ($("zone").options[i + 1].text !== zoneName(key))
      $("zone").options[i + 1].text = zoneName(key);
  }
  const keys = selectedZones();
  const series = keys.map(seriesFor);
  const grouped = series[0].map(({ minute }, i) => {
    const entries = series.map((s) => s[i][origin]).filter(Boolean);
    return { minute, count: entries.length, ...summarize(entries) };
  });
  const totals = summarize(grouped.filter((x) => x.count));
  const observed = grouped.filter((g) => g.count).length;
  const peak = observed ? Math.max(...grouped.map((x) => (x.entries || 0) + (x.exits || 0))) : null;
  $("typeLabel").textContent =
    $("origin").selectedOptions[0].text + " · " + grouped.length + " min";
  $("flowKpis").replaceChildren();
  for (const [key, value, desc] of [
    ["Entrées", totals.entries, "Franchissements"],
    ["Sorties", totals.exits, "Franchissements"],
    ["Pic de passage", peak, "Passages par minute"],
    ["Pic de présence", totals.peak, "Objets dans une zone"],
  ]) {
    const cell = make("div");
    cell.append(make("span", key), make("b", value ?? "—"), make("p", desc));
    $("flowKpis").append(cell);
  }
  flowTable(origin);
  $("coverage").textContent =
    observed +
    " min observée" +
    (observed === 1 ? "" : "s") +
    " sur " +
    grouped.length +
    " · Heure de Casablanca";
  for (const id of ["plot", "axis", "inspect"]) $(id).hidden = !observed;
  $("emptyFlow").hidden = !!observed;
  if (!observed) {
    $("emptyTitle").textContent = "Aucune mesure sur cette période";
    $("emptyText").textContent =
      origin === "clip"
        ? "Lancez une vidéo d’essai dans Caméras pour mesurer les passages."
        : "Sélectionnez une zone équipée ou connectez une caméra USB ou IP.";
    return;
  }
  const maximum = Math.max(1, ...grouped.flatMap((g) => [g.entries || 0, g.exits || 0]));
  const peakBar = 4 * Math.ceil(maximum / 4);
  $("scale").replaceChildren(...[4, 3, 2, 1, 0].map((n) => make("span", (n * peakBar) / 4)));
  const slider = $("cursor");
  slider.max = grouped.length - 1;
  const current = grouped.findIndex((g) => g.minute === inspectedMinute);
  slider.value = current < 0 ? grouped.length - 1 : current;
  const marks = grouped.map((g, i) => {
    const mark = make("div");
    if (g.count) {
      for (const key of ["entries", "exits"]) {
        const bar = make("span");
        bar.style.height = (100 * g[key]) / peakBar + "%";
        mark.append(bar);
      }
    } else mark.classList.add("gap");
    mark.title =
      minuteText(g.minute) +
      (g.count ? " · Entrées " + g.entries + " · Sorties " + g.exits : " · Sans mesure");
    mark.onclick = () => {
      slider.value = i;
      slider.oninput();
    };
    return mark;
  });
  $("chart").replaceChildren(...marks);
  $("axis").replaceChildren(
    ...[0, Math.floor(grouped.length / 2), grouped.length - 1].map((i) =>
      make("span", minuteText(grouped[i].minute)),
    ),
  );
  function readMinute() {
    const i = Number(slider.value),
      g = grouped[i];
    for (const [n, col] of marks.entries()) col.classList.toggle("focus", i === n);
    const msg =
      marks[i].title +
      (g.count
        ? " · " +
          g.count +
          "/" +
          keys.length +
          (keys.length === 1 ? " zone observée" : " zones observées")
        : "");
    $("bucket").textContent = msg;
    slider.setAttribute("aria-valuetext", msg);
  }
  slider.oninput = () => {
    inspectedMinute = slider.value === slider.max ? null : grouped[slider.value].minute;
    readMinute();
  };
  readMinute();
}
function downloadCsv(filename, lines) {
  const a = make("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" }));
  a.download = filename + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function exportFlows() {
  const origin = $("origin").value;
  const csv = ["minute_utc,zone,source,entries,exits,peak,frames,busy_frames,sessions_all_sources"];
  for (const key of selectedZones()) {
    for (const item of seriesFor(key)) {
      const s = item[origin];
      csv.push(
        [
          new Date(item.minute * 60000).toISOString(),
          key,
          origin,
          s?.entries,
          s?.exits,
          s?.peak,
          s?.frames,
          s?.busy_frames,
          key === "CENTRAL" ? "" : item.sessions,
        ].join(","),
      );
    }
  }
  downloadCsv(["NourIA", $("zone").value, origin, $("period").value + "min"].join("-"), csv);
}
