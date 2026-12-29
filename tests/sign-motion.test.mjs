import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { recognizeSign } from "../apps/terminal/sign-motion.js";

// Les coordonnées d'exemple sont des paires normalisées. La caméra
// fournit des objets MediaPipe dans les proportions de sa propre image.
function capture(sign, { aspect = 1, mirror = false, shift = 0 } = {}) {
  // En portrait, cadrer les deux mains sans modifier leurs proportions.
  const xs = sign.frames.flat(2).filter(Boolean).map(p => p[0]);
  const center = aspect < 1 ? (Math.min(...xs) + Math.max(...xs)) / 2 : .5;
  return sign.frames.map((row, i) => row.filter(Boolean).map((hand, j) => ({
    side: j ? "Left" : "Right",
    points: hand.map(([x, y]) => ({
      x: .5 + (mirror ? -1 : 1) * (x - center) * .75 * sign.width / sign.height / aspect,
      y: y * .75 + shift + Math.sin(i) * .001,
      z: 0,
    })),
  })).reverse());
}

function trajectory(id, direction, pair = false) {
  const frames = Array.from({ length: 20 }, (_, i) => {
    const height = .55 + direction * (10 - i) * .022;
    const hand = (x, y) => [[x, y + .09], ...Array.from({ length: 20 }, (_, j) =>
      [x - .06 + .03 * Math.floor(j / 4), y - .025 * (j % 4)])];
    return [hand(.43, height), pair ? hand(.66, .64) : null];
  });
  return { id, width: 460, height: 460, frames };
}
const up = trajectory("up", 1);
const pair = trajectory("pair", 1, true);
const library = { version: 1, signs: [up, pair] };
const input = capture(up);
const candidates = (...signs) => ({ version: 1, signs });
assert.equal(recognizeSign(input, library).id, "up");
assert.equal(recognizeSign(input, candidates(up, up)).id, "up");
assert.equal(recognizeSign(input, candidates(up, trajectory("other", .98))), null, "ambiguïté");
assert.equal(recognizeSign(input.toReversed(), library), null, "trajet inversé");
assert.equal(recognizeSign(input, candidates(pair)), null, "seconde main manquante");
assert.equal(recognizeSign(capture(pair, { mirror: true }), library).id, "pair");
const occluded = capture(pair).map((hands, i) => i % 5 === 0 ? [hands[1]] : hands);
assert.equal(recognizeSign(occluded, library)?.id, "pair", "occlusion brève");
const resting = { points: input[0][0].points.map(({ x, y, z }) => ({ x, y: y + .36, z })) };
assert.equal(recognizeSign(input.map(([active]) => [resting, active]), library)?.id, "up", "main au repos");
assert.equal(recognizeSign(input.map((_, i) => input[i % 2 ? 19 : 0]), library), null, "suivi erratique");
assert.equal(recognizeSign(input.flatMap((f, i) => i > 5 && i < 13 ? [f, f] : [f]), library).id, "up");
assert.equal(recognizeSign([[], ...input.slice(0, 7), [], ...input.slice(7), []], library).id, "up");
for (const invalid of [
  null, [], Array(241).fill([]), input.slice(0, 6), Array(30).fill(input[2]),
  [...input.slice(0, 7), [], [], [], [], ...input.slice(7)],
  input.map(f => [...f, ...f, ...f]), input.map(() => [{ points: [] }]),
  input.map(() => [{ points: Array(21).fill({ x:.5, y:.5 }) }]),
  input.map(f => [{ points: f[0].points.map(p => ({ ...p, x: NaN })) }]),
]) assert.equal(recognizeSign(invalid, library), null);
for (const bad of [null, {}, { ...library, version: 2 }, candidates({ ...up, width: 0 }),
  candidates({ ...up, id: "" }), candidates(...Array(101).fill(up)), candidates(null)])
  assert.equal(recognizeSign(input, bad), null);
for (const aspect of [NaN, 0, Infinity, -1]) assert.equal(recognizeSign(input, library, aspect), null);

// Autocontrôle des variantes distribuées. La même trajectoire rejouée
// avec une autre cadence ne mesure pas la précision sur de nouveaux usagers.
const vocabularies = {
  mosl: ["wc", "coffee", "train", "prayer", "elevator", "help"],
  lsf: ["wc", "coffee", "train", "elevator", "advice"],
  asl: ["wc", "coffee", "train", "help"],
};
for (const [code, words] of Object.entries(vocabularies)) {
  const bundled = JSON.parse(readFileSync(new URL("../apps/terminal/vendor/signs/" + code + ".json", import.meta.url)));
  assert.equal(bundled.version, 1);
  assert.equal(bundled.language ?? "mosl", code);
  assert.deepEqual(new Set(bundled.signs.map(s => s.id)), new Set(words));
  for (const sign of bundled.signs) {
    for (const [aspect, mirror] of [[1, false], [16 / 9, true], [9 / 16, true]]) {
      const frames = capture(sign, { aspect, mirror, shift: .12 });
      const observed = mirror ? frames.filter((_, i) => i % 5 !== 1) : frames;
      const hit = recognizeSign(observed, bundled, aspect);
      assert.equal(hit?.id, sign.id, code + " " + sign.id + (mirror ? " miroir" : ""));
      assert.ok(hit.distance >= 0 && hit.margin > 0);
      assert.equal(recognizeSign(Array(20).fill(frames[Math.floor(frames.length / 2)]), bundled, aspect), null);
    }
  }
  console.log(code, "· DTW, miroir, rythme, refus et", bundled.signs.length, "variantes contrôlées");
}
