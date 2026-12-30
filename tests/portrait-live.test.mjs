import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import test from "node:test";
import { RISE, RISE_MS, route } from "../apps/terminal/portrait-live.js";

const poses = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "17", "18", "19", "20"];
const file = name => new URL(`../apps/terminal/portrait/${name}.webp`, import.meta.url);

test("Chaque enchaînement est continu et ses images existent", () => {
  for (const from of poses) for (const to of poses) {
    const steps = route(from, to);
    if (from === to) {
      assert.deepEqual(steps, []);
      continue;
    }
    let at = from;
    for (const { frames, ms } of steps) {
      assert.equal(frames[0], at, `${from} → ${to}`);
      assert.ok(ms > 0 && ms <= 600);
      for (const frame of frames) assert.ok(existsSync(file(frame)), frame);
      at = frames.at(-1);
    }
    assert.equal(at, to);
  }
});

test("Le lever dure assez pour être vu, sans retarder l’accueil", () => {
  assert.ok(RISE_MS > 900 && RISE_MS < 1600);
  let at = "17";
  for (const [pose, ms] of RISE) {
    assert.equal(route(at, pose).reduce((sum, step) => sum + step.ms, 0), ms);
    at = pose;
  }
});
