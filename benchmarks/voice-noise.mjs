// Détection de parole, sans réseau. Aucun fichier audio n'est créé.
// En option, indiquer un fond mono PCM f32le à 48 kHz d'au moins 16 secondes.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { utterance } from "../apps/terminal/microphone.js";
import { noiseFilter } from "../apps/terminal/noise-processor.js";

const rate = 48000;
const wasm = new WebAssembly.Module(readFileSync(new URL("../apps/terminal/vendor/audio/rnnoise.wasm", import.meta.url)));
const float = bytes => new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4);
const rms = samples => Math.sqrt(samples.reduce((total, x) => total + x * x, 0) / samples.length);
function background() {
  if (process.argv[2]) return float(readFileSync(process.argv[2]));
  let seed = 43, low = 0;
  return Float32Array.from({ length: 16 * rate }, (_, i) => {
    const random = (seed = seed * 16807 % 2147483647) / 2147483647 - .5;
    low = .98 * low + .02 * random;
    return low * (1 + .4 * Math.sin(8 * i / rate)) + .02 * Math.sin(2 * Math.PI * 80 * i / rate);
  });
}
const bed = background();
const volume = rms(bed);
if (bed.length < 16 * rate || !Number.isFinite(volume) || !volume) throw Error("Fond PCM invalide");
const ambient = bed.map(x => .035 * x / volume);

function detect(samples, filtered) {
  const filter = filtered ? noiseFilter(wasm, rate) : null;
  let start = null, offset = 0;
  const receive = utterance(rate, false, false, () => { start = offset / rate; });
  const output = new Float32Array(960);
  for (; offset + 960 <= samples.length; offset += 960) {
    const input = samples.subarray(offset, offset + 960);
    filter?.process(input, output);
    if (receive(filter ? output : input, filter?.probability())) break;
  }
  filter?.close();
  return start;
}

const conditions = [false, true];
console.log("Fond", process.argv[2] ? "PCM fourni" : "synthétique", "· RMS 0,035 · sans / avec RNNoise");
const windows = Array.from({ length: 12 }, (_, i) => ambient.subarray(i * rate, (i + 5) * rate));
console.log("Déclenchements sans voix sur 12 fenêtres qui se chevauchent",
  conditions.map(filtered => windows.filter(samples => detect(samples, filtered) !== null).length));

for (const language of ["fr", "ma", "ar", "es", "en"]) {
  const hits = [0, 0];
  for (const name of ["greet", "scan"]) {
    const path = fileURLToPath(new URL(`../apps/terminal/voice/${name}-${language}.mp3`, import.meta.url));
    const clip = float(execFileSync("ffmpeg", ["-v", "error", "-i", path, "-ac", "1",
      "-ar", String(rate), "-f", "f32le", "-"], { maxBuffer: 4_000_000 }));
    const mix = ambient.slice(0, 3 * rate + clip.length);
    const gain = .083 / rms(clip);
    for (let i = 0; i < clip.length; i++) mix[i + rate] += clip[i] * gain;
    for (const [index, filtered] of conditions.entries()) {
      const start = detect(mix, filtered);
      if (start !== null && start >= 1 && start <= 1.55) hits[index]++;
    }
  }
  console.log(language, "· départs dans les 550 premières ms sur 2 enregistrements", hits);
}
