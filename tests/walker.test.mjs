import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { filmCues } from "../apps/tour/tour.js";
import { walkingPose } from "../apps/terminal/walker.js";

// Le catalogue est passé par test_walker.py. Contrôler chaque image, même les
// transitions de tronçon et l’arrêt sur le dernier photogramme.
const routes = JSON.parse(readFileSync(0, "utf8"));
assert.equal(routes.length, 48);
for (const steps of routes) {
  const total = (12 + 5 * (steps.length - 1)) * 24;
  const starts = [];
  let last;
  const sync = filmCues(steps, (i, turn, playing, shot) => {
    assert.equal(shot.leg, steps[i].turn);
    if (starts[i] === undefined) starts[i] = turn;
    const pose = walkingPose(shot);
    assert.ok(pose.x > .15 && pose.x < .85);
    assert.ok(pose.foot - pose.height > .45 && pose.foot + .04 * pose.height <= 1);
    const view = Math.floor(pose.tile / 20);
    assert.ok({left: [4, 5, 6], right: [1, 2, 3], straight: [0], arrival: [7]}[turn].includes(view));
    if (turn !== "arrival") {
      assert.equal(pose.tile % 20, shot.frame % 20);
      assert.equal(walkingPose(shot, true).tile % 20, 0);
    }
    if (last && last.i === i && last.turn === turn) {
      if (turn === "left") assert.ok(pose.x <= last.x);
      if (turn === "right") assert.ok(pose.x >= last.x);
    }
    last = { ...pose, turn, i };
  });
  for (let frame = 0; frame < total; ++frame) {
    sync(frame / 24, true);
    assert.equal(last.turn === "arrival", frame >= total - 48);
  }
  assert.deepEqual(starts, steps.map(step => step.turn));
  sync(total / 24, false);
  assert.equal(last.tile, 159);
  sync(0, false);
  assert.equal(last.turn, steps[0].turn);
}
