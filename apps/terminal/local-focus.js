import { createVoiceFocus } from "./voice-focus.js";
import { SIDE } from "./yunet.js";

const FRESH = 2500;

// L'aperçu personnel reste local. Une seule image en vol, jamais de file
// d'attente et aucun envoi de secours vers le serveur en cas de panne.
export function createLocalFocus() {
  const focus = createVoiceFocus();
  let terminate;
  function stop(transfer) {
    terminate?.();
    terminate = null;
    if (transfer) focus.observe(transfer, { zone: "paused" }, true);
    else focus.reset();
  }
  function start(video) {
    stop(video);
    const block = () => focus.observe(video, { zone: "away" }, true);
    block();
    let worker, timer, expire, timeout, last = -1, sent = 0;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = SIDE;
    const ctx = canvas.getContext("2d", { alpha: false, willReadFrequently: true });
    function release() {
      clearTimeout(timer);
      clearTimeout(expire);
      clearTimeout(timeout);
      worker?.terminate();
      canvas.width = 0;
    }
    terminate = release;
    function fail() {
      if (terminate !== release) return;
      release();
      terminate = null;
      focus.observe(video, { zone: "unavailable" }, true);
    }
    function sample() {
      if (terminate !== release) return;
      const w = video.videoWidth, h = video.videoHeight, edge = Math.min(w, h);
      if (document.hidden || video.paused || video.readyState < 2 || last === video.currentTime || edge < 32) {
        timer = setTimeout(sample, 120);
        return;
      }
      last = video.currentTime;
      try {
        sent = performance.now();
        ctx.drawImage(video, (w - edge) / 2, (h - edge) / 2, edge, edge, 0, 0, SIDE, SIDE);
        const rgba = ctx.getImageData(0, 0, SIDE, SIDE).data;
        ctx.clearRect(0, 0, SIDE, SIDE);
        // Même référence que la vignette du mode mains libres (demi-côté long).
        const reference = Math.max(.08, Math.min(.50, .20 * Math.max(w, h) / (2 * edge)));
        worker.postMessage({ rgba, reference }, [rgba.buffer]);
        timeout = setTimeout(fail, 4000);
      } catch {
        fail();
      }
    }
    try {
      worker = new Worker(new URL("./framing-worker.js", import.meta.url), { type: "module" });
      timeout = setTimeout(fail, 10000);
      worker.onerror = worker.onmessageerror = fail;
      worker.onmessage = ({ data }) => {
        if (terminate !== release) return;
        clearTimeout(timeout);
        if (data.error) return fail();
        if (data.ready) return sample();
        const age = performance.now() - sent;
        clearTimeout(expire);
        // Un appareil lent met parfois plus d'une seconde par image.
        if (age < FRESH && !document.hidden && !video.paused) {
          focus.observe(video, data, true);
          expire = setTimeout(block, FRESH - age);
        } else block();
        // Voir arriver quelqu'un plus vite que suivre une personne déjà là.
        timer = setTimeout(sample, Math.max(60, (focus.present() ? 450 : 220) - age));
      };
    } catch {
      fail();
    }
  }
  return { start, stop, focus };
}
