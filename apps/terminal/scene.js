import { mouthLevel, welcomePortrait } from "./portrait.js";
import * as live from "./portrait-live.js";

// La caméra navigateur reste réservée aux commandes explicites. Le réveil
// ne reçoit que l'état stabilisé de la source choisie par l'exploitant.
export function watchPresence(kiosk, arrive, depart, onComfort, onJersey) {
  if (!window.EventSource) return;
  let stream,
    leaving,
    hinted = false,
    occupied = false;
  function close() {
    clearTimeout(leaving);
    leaving = null;
    stream?.close();
    stream = null;
    hinted = false;
    occupied = false;
  }
  function connect() {
    if (stream || document.hidden) return;
    stream = new EventSource("/v2/presence?kiosk=" + kiosk);
    stream.onmessage = ({ data }) => {
      const signal = JSON.parse(data);
      if (signal.kiosk !== kiosk || document.hidden) return;
      if (signal.state === "absent" && occupied) {
        // Une courte perte de suivi ne doit pas effacer le trajet.
        leaving ??= setTimeout(() => {
          leaving = null;
          occupied = false;
          hinted = false;
          depart();
        }, 2600);
      } else if (signal.state === "present") {
        clearTimeout(leaving);
        leaving = null;
        if (!occupied) {
          occupied = true;
          arrive();
        }
        if (signal.jersey_hint) onJersey?.(signal.jersey_hint);
        if (signal.comfort_hint === true && !hinted) {
          hinted = true;
          onComfort?.();
        }
      }
    };
    // EventSource se reconnecte seul. Seule une absence déjà confirmée
    // peut fermer une session, jamais un défaut de réseau ou de caméra.
  }
  document.addEventListener("visibilitychange", () => (document.hidden ? close() : connect()));
  window.addEventListener("pagehide", close);
  window.addEventListener("pageshow", connect);
  connect();
}

export function scene(stage) {
  const canvas = stage.querySelector("canvas");
  // Le dessin 3D (530 Ko) ne remplace que des photos absentes : ne le charger
  // que dans ce cas. Attendre un tour, pour que toute la scène soit déclarée.
  const portrait = welcomePortrait(stage, live, () => queueMicrotask(load));
  let avatar,
    pose = "idle",
    zone = null,
    waved = false,
    speaking = false,
    mouth = null,
    preparingSvg = false,
    gestureEnd;
  // L'image de secours reste visible pendant le chargement. N'importer les
  // articulations du dessin local que si l'approche doit fonctionner sans WebGL.
  async function prepareSvg() {
    const img = stage.querySelector("img.fallback");
    if (!img || preparingSvg || !zone || stage.dataset.render !== "svg") return;
    preparingSvg = true;
    try {
      const response = await fetch("/tour/avatar.svg", { mode: "same-origin" });
      if (!response.ok) return;
      const svg = new DOMParser().parseFromString(await response.text(), "image/svg+xml").documentElement;
      if (svg.localName !== "svg" || !svg.querySelector(".bob .wave")) return;
      svg.classList.add("fallback");
      img.replaceWith(document.importNode(svg, true));
    } catch {
      // L'image statique reste disponible même si le réseau a été interrompu.
    } finally {
      preparingSvg = false;
    }
  }
  function act(next, holdMs = 3000) {
    clearTimeout(gestureEnd);
    pose = next;
    stage.dataset.pose = next;
    portrait.update();
    avatar?.setState(next);
    if (next === "wave" || ["left", "right", "cheer", "clap", "present", "point", "heart"].includes(next)) {
      gestureEnd = setTimeout(() => act("idle"), next === "wave" ? 2250 : holdMs);
    }
  }
  // Le suivi pilote la posture de fond. Un geste de guidage, la réflexion
  // ou l'écoute restent prioritaires sur le salut à distance.
  // Renvoie la durée du lever, pour dire bonjour une fois debout.
  function approach(next = null) {
    if (zone === next) return portrait.standing();
    zone = next;
    if (zone) stage.dataset.approach = zone;
    else delete stage.dataset.approach;
    if (pose !== "wave") portrait.update();
    avatar?.setApproach(zone);
    prepareSvg();
    if (!zone || zone === "away") waved = false;
    if (zone === "far" && !waved && (pose === "idle" || pose === "wave")) {
      waved = true;
      act("wave");
    } else {
      if (zone === "near") waved = true;
      if (pose === "wave") act("idle");
    }
    return portrait.standing();
  }
  function speak(value, info) {
    speaking = value;
    mouth = value && typeof info?.level === "function" ? mouthLevel(info.level) : null;
    avatar?.setSpeaking(value, mouth);
    stage.classList.toggle("speaking", value);
    portrait.speak(value && info ? { ...info, mouth } : null);
  }
  function fallback() {
    avatar?.dispose();
    avatar = null;
    stage.dataset.render = "svg";
    prepareSvg();
  }
  async function load() {
    try {
      if (
        !canvas.getContext("webgl2", { antialias: true, alpha: true, powerPreference: "low-power" })
      )
        return fallback();
      const { createAvatar } = await import("./avatar3d.js");
      avatar = createAvatar(canvas);
      avatar.setApproach(zone);
      avatar.setState(pose);
      avatar.setSpeaking(speaking, mouth);
      stage.dataset.render = "webgl";
    } catch {
      fallback();
    }
  }
  canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    fallback();
  });
  canvas.addEventListener("webglcontextrestored", load);
  return { act, speak, approach, boundary: portrait.boundary };
}
