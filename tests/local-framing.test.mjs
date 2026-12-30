import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { localFraming } from "../apps/terminal/local-framing.js";
import { validFrame } from "../apps/terminal/voice-focus.js";
import { detector, SIDE } from "../apps/terminal/yunet.js";

const size = 224;
const pixels = new Uint8ClampedArray(size * size * 4);
const face = (width = 56, cx = 112, y = 70, h = width * 1.25) => [
  cx - width / 2, y, width, h,
  cx - .24 * width, y + .38 * h, cx + .24 * width, y + .38 * h,
  cx, y + .59 * h, cx - .17 * width, y + .75 * h, cx + .17 * width, y + .75 * h, .94,
];
const observe = (...faces) => localFraming(faces, pixels, size);
const center = face();
for (const scene of [[], [face(29)], [face(60, 33)], [face(90, 112, 145)], [center, [1, 2]],
  [center, [...center.slice(0, -1), NaN]], [[...center.slice(0, -1), .81]]])
  assert.deepEqual(observe(...scene), { zone: "away" });
assert.deepEqual(localFraming([center], pixels, size, NaN), { zone: "away" });
assert.deepEqual(localFraming([center], new Uint8ClampedArray(), size), { zone: "away" });
assert.equal(observe(face(30)).zone, "near");
assert.equal(observe(face(40)).close, false);
assert.equal(observe(face(41)).close, true);
assert.equal(localFraming([face(41)], pixels, size, .25).close, false);
assert.deepEqual(observe(center), {
  zone: "near", frame: [.375, .3125, .25, .3125], mouth: [.275, .625, .45, .25],
  close: true, distance: .8, covered: false,
});
assert.deepEqual(observe(center, face(17)), observe(center));
assert.equal(observe(face(120, 112, 0)).close, true);
// Un téléphone tenu près du visage voit les yeux et la bouche, avec
// parfois le front hors de l'image. Le rectangle renvoyé reste utilisable.
for (const close of [face(178, 112, -46), face(232, 112, -86, 290)]) {
  const found = observe(close);
  assert.equal(found.zone, "near");
  assert.ok(found.close && validFrame(found.frame, false));
  assert.equal(found.frame[1], 0);
  assert.ok(found.mouth);
  const [offset, height] = [found.frame[1], found.frame[3]];
  assert.ok(Math.abs((offset + (found.mouth[1] + .125) * height) * size - close[11]) < .03 * size);
}
assert.equal(observe(face(205, 112, -115)).zone, "away"); // Yeux hors cadre.
const profile = face(65, 160);
profile[8] += 18;
assert.equal(observe(profile).zone, "away");
const focus = observe(face(53, 26), center, face(51, 196));
assert.equal(focus.zone, "focus");
assert.equal(focus.candidates.length, 1);
assert.deepEqual(focus.frame, focus.candidates[0].frame);
const left = face(46, 83), right = face(52, 141);
const group = observe(left, right, profile, face(39, 67));
assert.deepEqual(group, observe(face(39, 67), profile, right, left));
assert.equal(group.zone, "group");
assert.equal(group.candidates.length, 2);
assert.ok(group.candidates[0].frame[0] < group.candidates[1].frame[0]);
assert.equal(observe(...[62, 93, 124, 155].map(x => face(41, x))).candidates.length, 3);
assert.deepEqual(observe(face(37, 83), face(35, 141)), { zone: "group", candidates: [] });

function paint(left, top, right, bottom, rgb) {
  for (let y = top; y < bottom; y++) for (let x = left; x < right; x++)
    pixels.set([...rgb, 255], (size * y + x) * 4);
}
const maskFace = face(98, 112, 50, 124);
const clear = () => paint(0, 0, size, size, [190, 142, 96]);
clear();
assert.equal(observe(maskFace).covered, false);
for (const [leftEdge, start, end, color] of [
  [63, 85, 104, [15, 15, 15]], // Lunettes.
  [63, 136, 174, [15, 15, 15]], // Barbe.
  [63, 111, 174, [95, 71, 48]], // Ombre.
  [112, 111, 174, [240, 240, 240]], // Objet sur une seule joue.
]) {
  clear();
  paint(leftEdge, start, 161, end, color);
  assert.equal(observe(maskFace).covered, false);
}
for (const color of [[230, 230, 230], [20, 20, 20], [90, 175, 205]]) {
  clear();
  paint(63, 111, 161, 174, color);
  for (const fold of [126, 138, 150]) paint(74, fold, 150, fold + 2, color.map(c => c * .85));
  assert.equal(observe(maskFace).covered, true);
  assert.deepEqual(observe(maskFace, face(42, 160)).candidates.map(c => c.covered), [true, false]);
  assert.equal(localFraming([maskFace], pixels, size, .5).covered, false);
}
clear();
assert.equal(observe(maskFace).covered, false);
if (process.argv.includes("--fixtures")) {
  const weights = readFileSync(new URL("../apps/terminal/vendor/vision/yunet-2023mar.bin", import.meta.url));
  const detect = detector(new Float32Array(weights.buffer, weights.byteOffset, weights.byteLength / 4));
  const frames = readFileSync(0), stride = SIDE * SIDE * 4;
  assert.equal(frames.length, stride * 2);
  for (const i of [0, 1]) {
    const image = frames.subarray(stride * i, stride * (i + 1));
    const result = localFraming(detect(image), image, SIDE);
    assert.ok(result.zone === "near" && result.close && validFrame(result.frame, false));
    assert.equal(result.covered, !!i);
  }
}
console.log("Cadrage local · distance, front coupé, groupes, bouche et occultation vérifiés");
