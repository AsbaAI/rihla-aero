import { detector, SIDE } from "./yunet.js";
import { localFraming } from "./local-framing.js";

async function load() {
  const response = await fetch(new URL("./vendor/vision/yunet-2023mar.bin", import.meta.url));
  if (!response.ok) throw Error("MODEL");
  const buffer = await response.arrayBuffer();
  if (buffer.byteLength !== 212416) throw Error("MODEL_SIZE");
  const detect = detector(new Float32Array(buffer));
  self.onmessage = ({ data: { rgba, reference } }) => {
    try {
      self.postMessage(localFraming(detect(rgba), rgba, SIDE, reference));
    } finally {
      rgba.fill(0);
    }
  };
  self.postMessage({ ready: true });
}
load().catch(() => self.postMessage({ error: true }));
