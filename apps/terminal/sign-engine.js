// Une seule analyse à la fois. La caméra reste la propriété du panneau de
// signes, y compris si un téléchargement ou une autorisation est interrompu.
export function createSignEngine(video, { onReady, onFrame, onError }) {
  const request = new AbortController();
  const { signal } = request;
  let thread, model, canvas, timer, watchdog, delivered, last = -1;
  function stop() {
    if (signal.aborted) return;
    request.abort();
    clearTimeout(watchdog);
    clearTimeout(timer);
    thread?.terminate();
    if (canvas) canvas.width = 0;
    model?.close();
    model = thread = canvas = null;
  }
  function fail(reason) {
    if (signal.aborted) return;
    stop();
    onError(reason);
  }
  function guard(ms, reason) {
    clearTimeout(watchdog);
    watchdog = setTimeout(() => fail(reason), ms);
  }
  function available() {
    const track = video.srcObject?.getVideoTracks?.()[0];
    return !document.hidden && !video.paused && video.readyState >= 2 &&
      video.videoWidth && video.videoHeight && !track?.muted && track?.readyState !== "ended";
  }
  function result(hands, timestamp) {
    if (signal.aborted) return;
    const elapsed = performance.now() - timestamp;
    // Un calcul en retard ne constitue jamais une validation.
    if (available() && elapsed <= 350) {
      delivered = timestamp;
      onFrame(hands, timestamp);
    } else if (timestamp - delivered > 4500) {
      return fail("inference");
    }
    if (signal.aborted) return;
    guard(4500, "camera");
    timer = setTimeout(sample, Math.max(thread ? 1 : 12, (thread ? 66 : 80) - elapsed));
  }
  async function sample() {
    if (signal.aborted) return;
    // L'horloge du flux peut avancer même si l'image ne change plus.
    const frame = video.getVideoPlaybackQuality?.().totalVideoFrames || video.currentTime;
    if (!available() || last === frame) {
      timer = setTimeout(sample, 20);
      return;
    }
    const timestamp = performance.now();
    last = frame;
    guard(4000, "inference");
    // Réduire les transferts de textures en conservant le format et sans
    // appliquer le miroir CSS de l'aperçu. Le modèle donne des points normalisés.
    const scale = Math.min(1, 480 / Math.max(video.videoWidth, video.videoHeight));
    const width = Math.round(video.videoWidth * scale);
    const height = Math.round(video.videoHeight * scale);
    if (thread) {
      let image;
      try {
        image = await createImageBitmap(video, { resizeWidth: width, resizeHeight: height, resizeQuality: "low" });
        if (signal.aborted) return image.close();
        thread.postMessage({ image, timestamp }, [image]);
      } catch {
        image?.close();
        fail("camera");
      }
    } else {
      let hands;
      try {
        canvas ??= document.createElement("canvas");
        if (canvas.width !== width) canvas.width = width;
        if (canvas.height !== height) canvas.height = height;
        canvas.getContext("2d").drawImage(video, 0, 0, width, height);
        hands = model.recognize(canvas, timestamp);
      } catch {
        return fail("inference");
      }
      result(hands, timestamp);
    }
  }
  function ready() {
    if (signal.aborted) return;
    guard(6000, "camera");
    delivered = performance.now();
    onReady?.();
    sample();
  }
  // WebKit sur certaines plateformes n’expose WebGL2 que sur la page.
  async function local() {
    if (signal.aborted) return;
    thread?.terminate();
    thread = null;
    guard(45000, "assets");
    try {
      const { openModel } = await import("./sign-worker.js");
      const loaded = await openModel(signal);
      if (signal.aborted) return loaded.close();
      model = loaded;
    } catch (error) {
      return fail(["webgl", "assets"].includes(error.message) ? error.message : "model");
    }
    ready();
  }
  function begin() {
    if (signal.aborted) return;
    if (typeof DecompressionStream !== "function" || typeof WebAssembly === "undefined")
      return fail("unsupported");
    if (typeof createImageBitmap !== "function" || typeof OffscreenCanvas === "undefined") return local();
    try {
      guard(45000, "assets");
      const instance = new Worker(new URL("./sign-worker.js", import.meta.url), { type: "module" });
      thread = instance;
      instance.onerror = instance.onmessageerror = event => {
        if (instance !== thread) return;
        event.preventDefault();
        if (delivered === undefined) local();
        else fail("worker");
      };
      instance.onmessage = ({ data }) => {
        if (instance !== thread || signal.aborted) return;
        if (data.ready) ready();
        else if (data.error === "webgl") local();
        else if (data.error) fail(data.error);
        else result(data.hands, data.timestamp);
      };
    } catch {
      local();
    }
  }
  queueMicrotask(begin);
  return stop;
}
