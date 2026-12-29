// Rejoue le VAD réel de la borne (utterance) sur le corpus, avec et sans RNNoise.
import { readFileSync } from "node:fs";
import { utterance } from "../../apps/terminal/microphone.js";
import { noiseFilter } from "../../apps/terminal/noise-processor.js";
const R = 48000, BLOCK = 960;
const wasm = await WebAssembly.compile(readFileSync(new URL("../../apps/terminal/vendor/audio/rnnoise.wasm", import.meta.url)));
const meta = JSON.parse(readFileSync(new URL("out/meta.json", import.meta.url)));
const mode = process.argv[2] || "neural";   // neural | energy
const gated = process.argv[3] === "gated";
const rows = [];
for (const m of meta) {
  const buf = readFileSync(new URL("out/" + m.name + ".f32", import.meta.url));
  const x = new Float32Array(buf.buffer, buf.byteOffset, buf.length / 4);
  const filter = mode === "neural" ? noiseFilter(wasm, R) : null;
  let onset = null, end = null, t = 0, captured = 0;
  const memory = { value: 0, at: -Infinity };
  if (process.argv[4] === "warm") { const w = utterance(R, false, false, () => {}, () => false, undefined, undefined, undefined, gated, false, memory); const f2 = mode === "neural" ? noiseFilter(wasm, R) : null; const o = new Float32Array(128), bb = new Float32Array(BLOCK); let ff = 0; for (let i = 0; i + 128 <= 1.8 * R; i += 128) { const inp = x.subarray(i, i + 128); if (f2) f2.process(inp, o); else o.set(inp); for (const v of o) { bb[ff++] = v; if (ff === BLOCK) { ff = 0; w(bb.slice(), f2 ? f2.probability() : undefined); } } } f2?.close(); }
  const detect = utterance(R, false, false, () => { if (onset === null) onset = t; }, () => false, undefined, undefined, undefined, gated, false, memory);
  const block = new Float32Array(BLOCK); let fill = 0;
  const out = new Float32Array(128);
  for (let i = 0; i + 128 <= x.length && end === null; i += 128) {
    const inp = x.subarray(i, i + 128);
    if (filter) filter.process(inp, out); else out.set(inp);
    for (const v of out) {
      block[fill++] = v;
      if (fill === BLOCK) {
        fill = 0; t = (i + 128) / R;
        const r = detect(block.slice(), filter ? filter.probability() : undefined);
        if (r) { end = t; captured = r.length / R; break; }
      }
    }
  }
  if (end === null && onset !== null) { end = Infinity; }
  filter?.close();
  rows.push({ ...m, onset, endAt: end, captured });
}
console.log(JSON.stringify(rows));
