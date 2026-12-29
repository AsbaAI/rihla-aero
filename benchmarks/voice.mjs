// Rejouer les mêmes enveloppes d'énergie sur deux versions de la VAD.
// Les blocs sont des niveaux de test, aucun son n'est joué ou enregistré.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const file = "apps/terminal/microphone.js";
const before = process.argv[2] || "586885a";
const sources = [execFileSync("git", ["show", before + ":" + file], { encoding: "utf8" }), readFileSync(file, "utf8")];

for (const [i, source] of sources.entries()) {
  const code = source.replace('"./network.js"', JSON.stringify(pathToFileURL(resolve("apps/terminal/network.js")).href))
    .replace('"./direct.js"', JSON.stringify(pathToFileURL(resolve("apps/terminal/direct.js")).href))
    .replace('"./voice-focus.js"', JSON.stringify(pathToFileURL(resolve("apps/terminal/voice-focus.js")).href))
    .replace(/^function utterance/m, "export function utterance");
  const { utterance } = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
  for (const [label, tail, floor] of [["mot bref", 160, .01], ["suite", 500, .01], ["fond ambigu", 160, .29]]) {
    const live = utterance(48000, false, false, () => {}, undefined, null, null, null, true);
    const feed = speaking => live(new Float32Array(960).fill(speaking ? .08 : .001), speaking ? .98 : floor);
    for (let n = -40; n < 16; n++) feed(n >= 0);
    live.hint("complete");
    for (let n = 0; n < tail; n += 20) feed(true);
    let ms = 20;
    while (ms <= 1400 && !feed(false)) ms += 20;
    console.log(i ? "après" : "avant", "GPT Live ·", label, "· silence avant fermeture", ms, "ms");
  }
  // Même séquence de trames et même hypothèse de texte pour chaque version.
  for (const semantic of ["complete", "unfinished", "sans indice"]) {
    let first, end, time = 0;
    const sample = utterance(48000, false, false, () => {}, undefined, () => { first ??= time; });
    for (let i = -25; i < 115; i++) {
      const active = i >= 0 && i < 50;
      time = (i + 1) * 20;
      if (sample(new Float32Array(960).fill(active ? .08 : .001), active ? .96 : .01)) {
        end = time - 1000;
        break;
      }
      if (i === 49 && semantic !== "sans indice") sample.hint?.(semantic);
    }
    console.log(i ? "après" : "avant", semantic, "aperçu PCM", first, "ms · silence", end, "ms");
  }
  // Le serveur refuse les extraits Auto de moins d'une seconde de PCM.
  // Le pré-roll compte pour la durée reçue, mais pas pour le délai perçu.
  const auto = [];
  let ms = 0;
  const segment = utterance(48000, false, false, () => {}, undefined,
    pcm => auto.push({ ms, valid: pcm.length >= 48000 }), null, null, false, true);
  for (ms = -480; ms <= 1800; ms += 20) {
    segment(new Float32Array(960).fill(ms > 0 ? .08 : .001), ms > 0 ? .96 : .01);
  }
  console.log(i ? "après" : "avant", "Auto · premier aperçu exploitable", auto.find(a => a.valid)?.ms,
              "ms · extraits trop courts", auto.filter(a => !a.valid).length);
  for (const [name, background, confirmation, lengths, level] of [
    ["phrase", .002, false, [800], .04],
    ["oui", .002, true, [260], .04],
    ["hésitation", .002, false, [360, 240, 720], .04],
    ["fond constant", .012, false, [800], .046],
    ["ventilation forte", .032, false, [800], .095],
    ["voix faible", .004, false, [800], .014],
    ["voix très faible après silence", 0, false, [800], .0025],
  ]) {
    let t = 0, onset, offset;
    const receive = utterance(48000, confirmation, false, () => { onset = t; });
    function expose(length, rms) {
      const frame = new Float32Array(960).fill(rms);
      for (let j = 0; j < length && offset == null; j += 20) {
        t += 20;
        if (receive(frame)) offset = t;
      }
    }
    expose(1000, background);
    lengths.forEach((duration, index) => expose(duration, index % 2 ? background : level));
    const end = 1000 + lengths.reduce((a, b) => a + b);
    expose(1000, background);
    console.log(i ? "après" : "avant", name, "début", onset ? (onset - 1000) + " ms" : "absent", "fin", offset ? (offset - end) + " ms" : "absente");
  }
}
