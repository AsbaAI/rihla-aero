import assert from "node:assert/strict";
import test from "node:test";
import { utterance } from "../apps/terminal/microphone.js";
import { speakingMouth } from "../apps/terminal/voice-focus.js";

const RATE = 16000, STEP = .02;
// `level` et `lips` décrivent la scène à chaque instant. La voix est supposée détectée.
function play(seconds, level, lips, { watch = true, scene } = {}) {
  let now = 0, opened = null, restarts = 0;
  scene ??= { shown: 0, foreign: 0, level: 0, endless: 0 };
  scene.mouth = () => watch ? lips(now) : undefined;
  const detect = utterance(RATE, false, false, () => { opened = now; }, () => false, undefined, undefined, undefined,
    true, false, scene, () => { opened = now; restarts++; });
  for (; now < seconds; now += STEP) {
    const rms = level(now);
    const samples = detect(new Float32Array(RATE * STEP).fill(rms), rms > .001 ? .95 : .02);
    if (samples) return { opened, end: now, length: samples.length / RATE, restarts, background: !!detect.background, scene };
  }
  return { opened, end: null, restarts, scene };
}
const between = (from, to) => now => now >= from && now < to;

test("Le passager parle par-dessus la télévision : sa phrase est isolée", () => {
  const mine = between(3, 4.4);
  const r = play(9, now => mine(now) ? .03 : .02, mine);
  assert.ok(r.opened >= 3 && r.opened < 3.2, "la télévision est retirée du début");
  assert.ok(r.end > 4.4 && r.end < 5.6, "la télévision ne prolonge pas la phrase");
  assert.ok(r.scene.talked && !r.background);
});

test("Une voix proche et forte suffit si les lèvres se voient mal", () => {
  const mine = between(3, 4.4);
  const r = play(9, now => mine(now) ? .09 : .015, () => false);
  assert.ok(r.opened >= 3 && r.opened < 3.2 && r.end < 5.6 && r.scene.talked);
});

test("La télévision seule est repérée, puis n'ouvre plus de phrase", () => {
  const scene = { shown: 0, foreign: 0, level: 0, endless: 0 };
  for (let i = 1; i <= 2; i++) {
    const r = play(9, () => .02, () => false, { scene });
    assert.ok(r.background && scene.endless === i);
  }
  assert.equal(play(6, () => .02, () => false, { scene }).opened, null);
});

test("Sans télévision, rien ne change, lèvres visibles, invisibles ou inconnues", () => {
  const mine = between(1, 2.6), voice = now => mine(now) ? .03 : 0;
  const plain = play(5, voice, () => false, { watch: false });
  for (const lips of [mine, () => false]) {
    const r = play(5, voice, lips);
    assert.deepEqual([r.opened, r.end, r.length], [plain.opened, plain.end, plain.length]);
    // Deuxième demande de la même personne, dont la voix est connue bouche « immobile ».
    const again = play(5, voice, () => false, { scene: r.scene });
    assert.deepEqual([again.opened, again.end], [plain.opened, plain.end]);
  }
});

test("Deux images isolées ne sont pas une parole", () => {
  const moves = flags => flags.map((moved, i) => [i * 45, moved]);
  assert.ok(!speakingMouth(moves([0, 0, 1, 0, 0, 0, 1, 0, 0, 0]), 405));
  assert.ok(speakingMouth(moves([0, 1, 1, 0, 1, 0, 1, 0, 1, 0]), 405));
});
