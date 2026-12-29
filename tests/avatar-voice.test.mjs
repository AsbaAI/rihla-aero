// Les deux rendus de NourIA consomment le même niveau de réponse, jamais le micro.
import assert from "node:assert/strict";
import { mouthLevel } from "../apps/terminal/portrait.js";
import { scene } from "../apps/terminal/scene.js";

let now = 0, rms = 0, readings = 0;
globalThis.performance = { now: () => now };
const sample = () => { readings++; return rms; };
const level = mouthLevel(sample);
assert.equal(level(), 0);
for (const volume of [.04, .12]) {
  rms = volume;
  now += 16;
  const opening = level();
  assert.ok(opening > .72 && opening <= 1);
  const count = readings;
  assert.equal(level(), opening);
  assert.equal(readings, count);
  rms = 0;
  now += 48;
  assert.ok(level() < .15);
}

let timer;
const classes = new Set();
const reduce = { matches: false };
globalThis.matchMedia = () => reduce;
globalThis.document = { hidden: false, addEventListener() {} };
globalThis.setTimeout = () => 0;
globalThis.setInterval = (tick, ms) => (timer = { tick, ms });
globalThis.clearInterval = () => { timer = null; };
globalThis.Image = class {
  classList = { remove() {}, add() {}, replace() {} };
  complete = true;
  naturalWidth = 100;
  dataset = {};
  cloneNode() { return {}; }
};
const holder = { dataset: {}, querySelector: () => new Image(), append() {} };
const canvas = { getContext: () => null, addEventListener() {} };
const stage = {
  dataset: {},
  classList: {
    contains: name => classes.has(name),
    toggle: (name, on) => on ? classes.add(name) : classes.delete(name),
  },
  querySelector: key => key === "canvas" ? canvas : key === ".portrait" ? holder : null,
};
const avatar = scene(stage);
function tick(volume) {
  now += timer.ms;
  rms = volume;
  timer.tick();
  return holder.dataset.mouth;
}
for (const volume of [.12, .04]) {
  avatar.speak(true, { text: "Bonjour", level: sample });
  assert.equal(timer.ms, 16);
  assert.equal(tick(volume), "06");
  for (let i = 0; i < 4; i++) tick(0);
  assert.equal(holder.dataset.mouth, undefined);
  assert.equal(tick(volume), "06");
  avatar.speak(false);
  assert.equal(holder.dataset.mouth, undefined);
  assert.equal(timer, null);
}
avatar.speak(true, { text: "Bonjour", rate: 1 });
assert.equal(timer.ms, 40);
assert.ok(tick(0));
avatar.speak(false);
reduce.matches = true;
avatar.speak(true, { text: "Bonjour", level: sample });
assert.equal(timer, null);
assert.equal(holder.dataset.mouth, undefined);
