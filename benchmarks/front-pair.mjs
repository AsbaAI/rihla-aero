// Mélange hors ligne de trois extraits de parole existants, sans réseau.
// Les décalages simulés supposent deux canaux synchrones sans réverbération.
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { FrontPair } from "../apps/terminal/front-pair.js";

const rate = 48000;
function read(name) {
  const path = fileURLToPath(new URL("../apps/terminal/voice/" + name + ".mp3", import.meta.url));
  const bytes = execFileSync("ffmpeg", ["-v", "error", "-i", path, "-t", "6", "-ac", "1",
    "-ar", String(rate), "-f", "f32le", "-"], { maxBuffer: rate * 4 * 7 });
  const pcm = new Float32Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length));
  const rms = Math.sqrt(pcm.reduce((sum, v) => sum + v * v, 0) / pcm.length);
  return pcm.map(v => .04 * v / rms);
}

const target = read("coffee-fr"), a = read("greet-en"), b = read("original/early-fr");
const n = Math.min(a.length, b.length, target.length) - 20;
const time = n / rate;
console.log("Durée commune (s)", time.toFixed(2));
for (const delta of [0, 4, 8, 12]) {
  const pair = new FrontPair(rate);
  const left = new Float32Array(n), right = new Float32Array(n), result = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    left[i] = target[i] + a[i] + b[i + delta];
    right[i] = target[i] + a[i + delta] + b[i];
  }
  for (let i = 0; i < n; i += 128)
    pair.filter(left.subarray(i, i+128), right.subarray(i, i+128), result.subarray(i, i+128));
  let single = 0, mono = 0, filtered = 0;
  for (let i = pair.delay; i < n; i++) {
    const j = i - pair.delay;
    single += (left[j] - target[j]) ** 2;
    mono += ((left[j] + right[j]) / 2 - target[j]) ** 2;
    filtered += (result[i] - target[j]) ** 2;
  }
  const reduction = reference => Number((10 * Math.log10(reference / filtered)).toFixed(2));
  console.log({ delta, reductionVsLeftDb: reduction(single), reductionVsMixDb: reduction(mono) });
}
