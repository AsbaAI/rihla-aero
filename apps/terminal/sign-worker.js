// Exécuté dans le Worker dédié. Sur les navigateurs dépourvus de WebGL dans
// un Worker, le même moteur peut être chargé localement par sign-engine.js.
const worker = typeof document === "undefined";
const root = new URL("./vendor/signs/", import.meta.url);

async function asset(name, length, signal) {
  const response = await fetch(new URL(name, root), { signal, mode: "same-origin" });
  if (!response.ok) throw Error("assets");
  let bytes = new Uint8Array(await response.arrayBuffer());
  // Un serveur intermédiaire peut avoir déjà appliqué Content-Encoding.
  if (bytes[0] === 31 && bytes[1] === 139) {
    const decoded = new Response(bytes).body.pipeThrough(new DecompressionStream("gzip"));
    bytes = new Uint8Array(await new Response(decoded).arrayBuffer());
  }
  if (bytes.length !== length) throw Error("assets");
  return bytes;
}

async function createModel(canvas, signal) {
  const [{ GestureRecognizer }, loader, wasmBinary, modelAssetBuffer] = await Promise.all([
    import("./vendor/signs/vision.js"),
    import("./vendor/signs/loader.js"),
    asset("vision.wasm.gz", 11153641, signal),
    asset("gesture.task.gz", 8373440, signal),
  ]).catch(() => { throw Error("assets"); });
  if (signal.aborted) throw Error("closed");
  // L'interface Emscripten passe par deux variables globales. La création
  // des graphes est sérialisée et les références sont restaurées ensuite.
  const globals = ["Module", "ModuleFactory"].map(k => [k, self[k]]);
  try {
    self.Module = { wasmBinary };
    self.ModuleFactory = loader.default;
    const fileset = { wasmLoaderPath: "", wasmBinaryPath: new URL("vision.wasm.gz", root).href };
    return await GestureRecognizer.createFromOptions(fileset, {
      baseOptions: { modelAssetBuffer, delegate: "CPU" },
      canvas, runningMode: "VIDEO", numHands: 2,
      minHandDetectionConfidence: .55, minHandPresenceConfidence: .55,
      minTrackingConfidence: .5,
    });
  } finally {
    for (const [key, value] of globals) {
      if (value === undefined) delete self[key];
      else self[key] = value;
    }
  }
}

let loading;
export async function openModel(signal) {
  // MediaPipe a besoin d'une texture WebGL même avec son délégué CPU.
  let canvas;
  try {
    canvas = worker ? new OffscreenCanvas(2, 2) : document.createElement("canvas");
    if (!canvas.getContext("webgl2")) throw Error();
  } catch {
    throw Error("webgl");
  }
  while (loading) await loading.catch(() => {});
  if (signal.aborted) throw Error("closed");
  try {
    loading = createModel(canvas, signal);
    const model = await loading;
    return {
      recognize(image, ms) {
        const { landmarks, handedness, gestures } = model.recognizeForVideo(image, ms);
        return landmarks.map((points, i) => {
          const label = gestures[i]?.[0];
          return {
            points: points.map(({ x, y, z }) => ({ x, y, z })),
            side: handedness[i]?.[0]?.categoryName,
            gesture: label?.categoryName || "None",
            score: label?.score ?? 0,
          };
        });
      },
      close: () => model.close(),
    };
  } finally {
    loading = undefined;
  }
}

if (worker) {
  openModel(new AbortController().signal).then(model => {
    self.onmessage = ({ data: { image, timestamp } }) => {
      try {
        self.postMessage({ hands: model.recognize(image, timestamp), timestamp });
      } catch {
        self.postMessage({ error: "inference" });
      } finally {
        image.close();
      }
    };
    self.postMessage({ ready: true });
  }).catch(error => {
    self.postMessage({ error: ["webgl", "assets"].includes(error.message) ? error.message : "model" });
  });
}
