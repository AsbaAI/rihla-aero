import assert from "node:assert/strict";
import { createSignCommands } from "../apps/terminal/sign-commands.js";

// Repères synthétiques au format MediaPipe, déjà classés par le détecteur.
function hand(gesture, side = "Right", score = .95) {
  const points = [];
  function add(x, y) {
    points.push({ x: side === "Left" ? 1 - x : x, y, z: 0 });
  }
  add(.5, .67);
  const thumbY = gesture === "Thumb_Up" ? -.06 : gesture === "Thumb_Down" ? .06 : 0;
  for (let i = 0; i < 4; i++) add(.43 - i * .025, .59 + i * thumbY);
  for (let finger = 0; finger < 4; finger++) {
    const straight = gesture === "Open_Palm" || (gesture === "Victory" && finger < 2) ||
      (gesture === "Pointing_Up" && finger === 0);
    for (let i = 0; i < 4; i++) add(.41 + finger * .06, .48 + i * (straight ? -.055 : .03));
  }
  return { points, side, gesture, score };
}

for (const name of ["Open_Palm", "Victory", "Pointing_Up", "Closed_Fist", "Thumb_Up", "Thumb_Down"]) {
  for (const side of ["Left", "Right"]) {
    const decoder = createSignCommands();
    const input = hand(name, side);
    let progress = -1;
    for (let ms = 0; ms < 650; ms += 80) {
      input.points.forEach(p => { p.x += .002; });
      const state = decoder.sample([input], ms);
      assert.equal(state.command, name);
      assert.equal(state.status, "holding");
      assert.ok(!state.accepted && state.progress > progress && state.progress < 1);
      progress = state.progress;
    }
    assert.deepEqual(decoder.sample([input], 650), {command: name, status: "accepted", progress: 1, accepted: true});
    for (const [ms, hands] of [[720, [input]], [850, []], [1020, [input]], [1200, [hand("None")]],
      [1500, [hand("Victory")]], [1600, []], [2300, []], [2500, []]]) {
      assert.deepEqual(decoder.sample(hands, ms), {command: null, status: "release", progress: 0, accepted: false});
    }
    assert.equal(decoder.sample([], 2550).status, "empty");
    for (let ms = 2600; ms < 3300; ms += 100) decoder.sample([input], ms);
    assert.equal(decoder.sample([input], 3300).accepted, true);
    decoder.reset();
    assert.equal(decoder.sample([input], 0).status, "holding");
  }
}

const palm = hand("Open_Palm");
const invalid = (gesture, change) => {
  const input = hand(gesture);
  change(input.points);
  return input;
};
for (const input of [
  null, {}, hand("None"), hand("ILoveYou"), hand("Victory", "other"),
  ...[.74, Infinity, NaN, 1.1, "1"].map(score => hand("Victory", "Left", score)),
  invalid("Pointing_Up", p => p.pop()),
  invalid("Pointing_Up", p => { p[8].y = .72; }),
  invalid("Thumb_Down", p => { p[4].y = .33; }),
  invalid("Thumb_Up", p => { p[4].y = .89; }),
  invalid("Victory", p => { p[12] = p[8]; }),
  invalid("Open_Palm", p => { p[5].z = NaN; }),
  invalid("Open_Palm", p => { p[8].x = -.1; }),
  invalid("Open_Palm", p => { delete p[18]; }),
  invalid("Closed_Fist", p => p.fill(p[0])),
]) {
  const decoder = createSignCommands();
  for (let ms = 0; ms < 1100; ms += 120)
    assert.deepEqual(decoder.sample([input], ms), {command: null, status: "uncertain", progress: 0, accepted: false});
}

// Une deuxième main, même peu sûre, interrompt le choix.
for (const [hands, status] of [
  [[], "empty"], [null, "uncertain"], [[palm, hand("Victory", "Left")], "multiple"],
  [[palm, hand("None")], "multiple"], [[hand("Open_Palm", "Left")], "uncertain"],
  [[hand("Open_Palm", "Right", .64)], "uncertain"], [[hand("Thumb_Up")], "holding"],
  [[invalid("Open_Palm", p => p.forEach(v => { v.x += .2; }))], "uncertain"],
  [[invalid("Open_Palm", p => p.forEach(v => { v.x *= .55; v.y *= .55; }))], "uncertain"],
]) {
  const decoder = createSignCommands();
  for (let ms = 0; ms <= 600; ms += 100) decoder.sample([palm], ms);
  assert.equal(decoder.sample(hands, 700).status, status);
  assert.equal(decoder.sample([palm], 800).progress, 0);
}

const d = createSignCommands();
const reusable = hand("Open_Palm");
for (let ms = 0; ms < 1100; ms += 100) {
  reusable.points.forEach(p => { p.x += .025; });
  assert.ok(!d.sample([reusable], ms).accepted, "balayage lent");
}
d.reset();
for (const ms of [0, 250, 500, 750]) assert.ok(!d.sample([palm], ms).accepted, "quatre images");
assert.ok(d.sample([palm], 900).accepted);
d.reset();
for (const ms of [0, 80, 160, 240, 320, 900, 920, 920, 940, 930, NaN, 1800])
  assert.ok(!d.sample([palm], ms).accepted, "horodatage interrompu");
d.reset();
for (let ms = 0; ms < 650; ms += 100)
  d.sample([hand("Victory", "Right", ms === 0 ? .75 : .65)], ms);
assert.ok(d.sample([hand("Victory", "Right", .65)], 700).accepted, "faible fluctuation du score");
for (const name of ["Thumb_Up", "Thumb_Down"]) {
  d.reset();
  assert.equal(d.sample([hand(name, "Right", .66)], 0).status, "uncertain");
  assert.equal(d.sample([hand(name, "Right", .69)], 50).status, "holding");
  for (let ms = 100; ms < 700; ms += 100) d.sample([hand(name, "Right", .63)], ms);
  assert.ok(d.sample([hand(name, "Right", .69)], 700).accepted);
}
console.log("NOURIA · six raccourcis, deux mains, ambiguïtés et réarmement vérifiés");
