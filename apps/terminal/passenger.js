// L'affichage simplifié peut être prévisualisé en laboratoire. Seul le
// serveur décide si la présentation et les reprises sont autorisées.
export const origins = { B01: "node.b01", B02: "node.checkin", B03: "node.hallB" };
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
export const kiosk = params.get("kiosk") ?? "B01";
if (params.getAll("kiosk").length > 1 || !Object.hasOwn(origins, kiosk)) {
  document.body.textContent = "Guidage indisponible sur cette borne. Adressez-vous au personnel.";
  throw new Error("Unknown kiosk");
}
const preview = params.get("view") === "passenger";
export const kioskUrl = id => "/?kiosk=" + id + (preview ? "&view=passenger" : "");
export const simplified = () => document.body.dataset.ui === "passenger";

const toggles = ["languageMenu", "moreActions", "departures", "schedule"];
function expand(id, open) {
  $(id).setAttribute("aria-expanded", String(open));
  if (id === "departures" && open) $("flightBoard").focus();
  if (id === "moreActions" && !open) expand("departures", false);
}
export function closePanels() {
  for (const id of toggles) expand(id, false);
}
for (const id of toggles) {
  $(id).onclick = () => expand(id, $(id).getAttribute("aria-expanded") !== "true");
}
document.addEventListener("click", e => {
  if (!e.target.closest("#languageMenu")) expand("languageMenu", false);
});
document.addEventListener("keydown", e => {
  if (e.key !== "Escape" || $("modal").open) return;
  const current = [...toggles].reverse().find(id => $(id).getAttribute("aria-expanded") === "true");
  if (current) {
    expand(current, false);
    $(current).focus();
  }
});
export function renderProfile(state, lang, t) {
  const clean = state.passenger_mode || preview;
  const lab = state.profile === "lab";
  const showDemo = state.profile === "presentation" || lab;
  document.body.dataset.ui = clean ? "passenger" : "lab";
  document.body.dataset.profile = state.profile;
  $("locationBar").hidden = $("prompt").hidden = $("moreActions").hidden =
    $("languageMenu").hidden = $("schedule").hidden = $("departures").hidden = !clean;
  $("languageMenu").textContent = document.querySelector('[data-lang="' + lang + '"]').textContent;
  $("kioskLocation").textContent = kiosk + " · " + t(origins[kiosk]);
  $("pilotNotice").textContent = t(state.source === "fids" ? "fids" : "pilotNotice");
  $("feedNotice").hidden = state.source !== "unavailable" || !!state.alert;
  $("feedNotice").textContent = $("feedNotice").hidden ? "" : t("flightsOffline");
  $("demo").hidden = clean;
  $("showcase").hidden = !showDemo || !!state.alert;
  $("switchView").hidden = !lab;
  $("switchView").href = "/?kiosk=" + kiosk + (clean ? "" : "&view=passenger");
  $("switchView").textContent = t(clean ? "labView" : "passengerView");
  $("other").hidden = $("kioskLinks").hidden = !!state.fixed_kiosk || !showDemo;
  $("kioskLinks").setAttribute("aria-label", t("kiosk"));
  if (!$("kioskLinks").hidden && !$("kioskLinks").children.length) {
    for (const id of Object.keys(origins)) {
      const link = document.createElement("a");
      link.textContent = id;
      link.href = kioskUrl(id);
      if (id === kiosk) link.setAttribute("aria-current", "page");
      $("kioskLinks").append(link);
    }
  }
}
