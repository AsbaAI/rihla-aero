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
    .replace(/^function utterance/m, "export function utterance");
  const { utterance } = await import("data:text/javascript;base64," + Buffer.from(code).toString("base64"));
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
