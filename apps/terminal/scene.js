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
  let avatar,
    pose = "idle",
    speaking = false,
    gestureEnd;
  function act(next, holdMs = 3000) {
    clearTimeout(gestureEnd);
    pose = next;
    stage.dataset.pose = next;
    avatar?.setState(next);
    if (next === "wave" || ["left", "right", "cheer", "clap", "present", "heart"].includes(next)) {
      gestureEnd = setTimeout(() => act("idle"), next === "wave" ? 2250 : holdMs);
    }
  }
  function speak(value) {
    speaking = value;
    avatar?.setSpeaking(value);
    stage.classList.toggle("speaking", value);
  }
  function fallback() {
    avatar?.dispose();
    avatar = null;
    stage.dataset.render = "svg";
  }
  async function load() {
    try {
      if (
        !canvas.getContext("webgl2", { antialias: true, alpha: true, powerPreference: "low-power" })
      )
        return fallback();
      const { createAvatar } = await import("./avatar3d.js");
      avatar = createAvatar(canvas);
      avatar.setState(pose);
      avatar.setSpeaking(speaking);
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
  load();
  return { act, speak };
}
