// Le passager parle devant une télévision. Compare l'écoute avec et sans la caméra.
// node tv.mjs            usage : [part des images où la bouche est vue bouger, .5 par défaut]
import { readFileSync } from "node:fs";
import { utterance } from "../../apps/terminal/microphone.js";
import { noiseFilter } from "../../apps/terminal/noise-processor.js";
import { speakingMouth } from "../../apps/terminal/voice-focus.js";
const R = 48000, BLOCK = 960, DELAY = .16;
const wasm = await WebAssembly.compile(readFileSync(new URL("../../apps/terminal/vendor/audio/rnnoise.wasm", import.meta.url)));
const meta = JSON.parse(readFileSync(new URL("out/tv.json", import.meta.url)));
const seenRate = Number(process.argv[2] ?? .5), verbose = process.argv.includes("-v");
let seed = 5;
const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

function play(m, camera) {
  const raw = readFileSync(new URL("out/" + m.name + ".f32", import.meta.url));
  const x = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
  const filter = noiseFilter(wasm, R);
  const moves = [];
  let now = 0;
  const scene = camera ? { shown: 0, foreign: 0, level: 0, endless: 0, talked: false, watched: false,
    mouth: () => now < .2 ? undefined : speakingMouth(moves, now * 1000) } : undefined;
  const turns = [];
  let detect, idle = 0, open = null, frame = 0, crops = 0;
  const listen = () => { detect = utterance(R, m.phrase === "oui", false, () => { open = t; }, () => false, undefined,
    undefined, undefined, true, false, scene, () => { open = t; crops++; }); };
  let t = 0;
  listen();
  const block = new Float32Array(BLOCK), out = new Float32Array(128);
  let fill = 0;
  for (let i = 0; i + 128 <= x.length; i += 128) {
    filter.process(x.subarray(i, i + 128), out);
    for (const v of out) {
      block[fill++] = v;
      if (fill < BLOCK) continue;
      fill = 0;
      t = (i + 128) / R;
      now = t + DELAY; // Le son traverse un tampon de 160 ms, pas l'image.
      if (now >= frame) {
        frame += .05;
        const level = m.envelope[Math.floor((now + .08 - m.start) * 50)] || 0;
        moves.push([now * 1000, random() < (level > .03 ? seenRate : .01)]);
        if (moves.length > 40) moves.shift();
      }
      if (idle > 0) { idle -= .02; if (idle <= 0) listen(); continue; }
      const samples = detect(block.slice(), filter.probability());
      if (samples) {
        turns.push({ from: t - samples.length / R - 0, to: t, length: samples.length / R, open,
          ignored: !!detect.background, unseen: !!scene?.watched && !scene.talked });
        idle = detect.background ? .05 : 1.2;
      }
    }
  }
  filter.close();
  return { turns, crops };
}
const rows = {};
for (const camera of [false, true]) for (const m of meta) {
  const { turns } = play(m, camera);
  const mine = turns.filter(u => u.open - .5 < m.end && u.to > m.start + .1);
  // La phrase est bonne si un seul tour la contient, avec peu de télé autour.
  const good = mine.find(u => u.open - .35 <= m.start + .12 && u.to >= m.end - .05 && u.open >= m.start - 1.0 && u.to <= m.end + 1.4 && !u.ignored);
  const false_ = turns.filter(u => u !== good && !u.ignored && !(camera && u.unseen)).length;
  const key = (camera ? "avec lèvres" : "sans      ") + " | " + (m.snr === null ? "sans télé" : "télé -" + m.snr + " dB");
  const row = rows[key] ??= { ok: 0, n: 0, parasites: 0, late: [] };
  row.n++; row.ok += !!good; row.parasites += false_;
  if (good) row.late.push(good.to - m.end);
  if (verbose && !good) console.log(key, m.phrase, m.start.toFixed(1) + "–" + m.end.toFixed(1), turns.map(u => `${u.open?.toFixed(2)}→${u.to.toFixed(2)}${u.ignored ? "x" : u.unseen ? "?" : ""}`).join("  "));
}
for (const [key, r] of Object.entries(rows)) console.log(key.padEnd(30), `${r.ok}/${r.n} phrases isolées`, `· ${r.parasites} tours parasites`, r.late.length ? `· fin +${(r.late.reduce((a, b) => a + b) / r.late.length).toFixed(2)} s` : "");
