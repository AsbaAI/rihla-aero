// Tests de temporisation sans caméra, modèle ou réseau.
import assert from "node:assert/strict";
import { createSynchrony, AUDIO_DELAY } from "../apps/terminal/speaker-sync.js";
import { createVoiceFocus, mouthMotion, validFrame } from "../apps/terminal/voice-focus.js";
import { utterance } from "../apps/terminal/microphone.js";

// Tolérer les deux sens du décalage sans perdre le début d'un « oui ».
for (const skew of [-120, 0, 120]) {
  const sync = createSynchrony();
  let opened = Infinity, end;
  for (let ms = 0; ms < 1200; ms += 20) {
    end = sync.sample(ms, ms >= 300 && ms < 480 ? .02 : 0, ms === 300 + skew);
    if (end > ms) opened = Math.min(ms, opened);
  }
  assert.ok(opened >= 320 && opened <= 300 + AUDIO_DELAY * 1000, String(skew));
  assert.ok(end >= 460 + AUDIO_DELAY * 1000 && end <= 720);
}

// Un sourire, un son isolé, une annonce tardive ou une ventilation stable
// pendant un mouvement ne suffisent pas, même après une longue veille.
for (const [kind, level] of [
  ["silent", () => 0],
  ["pop", ms => ms === 400 ? .3 : 0],
  ["late", ms => ms >= 740 ? .05 : 0],
  ["early", ms => ms <= 120 ? .05 : 0],
  ["fan", () => .04],
  ["noise", ms => ms % 60 === 0 ? .0007 : .0003],
  ["no motion", ms => ms % 60 === 0 ? .07 : .025],
]) {
  const sync = createSynchrony();
  for (let ms = 0; ms < 1500; ms += 20)
    assert.ok(sync.sample(ms, level(ms), kind !== "no motion" && ms === 400) <= ms, kind);
}

const one = createSynchrony();
let until;
for (let t = 0; t < 2000; t += 20) {
  until = one.sample(t, t % 40 ? .013 : .03, t === 20);
  if (t === 460) assert.ok(until > t, "voyelle prolongée");
  if (t > 700) assert.ok(until <= t, "l'audio seul ne prolonge pas à l'infini");
}
one.reset();
assert.ok(one.sample(0, .04, true) <= 0);
assert.ok(one.sample(0, .04, true) <= 0);  // deux graphes, une mesure
assert.ok(one.sample(20, .06, false) > 20);
assert.ok(one.sample(200, .07, true) <= 200);  // horloge bloquée
assert.ok(one.sample(220, .04, false) > 220);
assert.ok(one.sample(240, NaN, true) <= 240);
one.sample(260, .03, true);
one.reset();
assert.ok(one.sample(280, .04, false) <= 280);
for (const startup of [0, 2000]) {
  one.reset();
  for (let t = startup; t < startup + 300; t += 20)
    assert.ok(one.sample(t, .04, t === startup + 80) <= t, "ventilation dès la reprise");
}

assert.equal(validFrame([.2, .4, .2, .2], false), true);
assert.equal(validFrame([.2, .4, .2, .2]), false);
const still = new Uint8Array(1600).fill(135);
const speaking = still.slice();
for (let y = 20; y < 24; y++) speaking.fill(30, y * 40 + 14, y * 40 + 26);
assert.ok(!mouthMotion(still, speaking));  // hors du rectangle par défaut
assert.ok(mouthMotion(still, speaking, [.25, .475, .5, .25]));
assert.ok(!mouthMotion(still, speaking, [0, .4, 2, NaN]));

// L'aide visuelle s'applique à la détection d'une voix faible en solo,
// jamais aux confirmations, aux interruptions ou au bruit seul.
function weak(aligned, confirm = false, overlap = false, voice = .00125) {
  let starts = 0;
  const receive = utterance(48000, confirm, false, () => starts++, () => overlap,
    null, null, () => aligned);
  for (let i = 0; i < 50; i++) receive(new Float32Array(960));
  for (let i = 0; i < 12; i++) receive(new Float32Array(960).fill(voice));
  return starts;
}
assert.equal(weak(false), 0);
assert.equal(weak(true), 1);
assert.equal(weak(true, true, false, .001), 0);
assert.equal(weak(true, false, true, .014), 0);
assert.equal(weak(true, false, false, 0), 0);

// Aucun flux ni minuteur indépendant du tour de parole. Les deux sorties
// partagent leur analyse. Toute nouvelle cible abandonne le tampon précédent.
let tick, now = 0, audio = 0, image = still, reads = 0;
const video = { videoWidth: 800, videoHeight: 600, currentTime: 0, readyState: 4 };
const frame = [.4, .4, .2, .2];
const ctx = { drawImage() {}, clearRect() {}, getImageData() {
  const data = new Uint8Array(6400);
  image.forEach((value, i) => { data[4*i+1] = value; });
  return { data };
} };
const save = [globalThis.setInterval, globalThis.clearInterval, globalThis.performance, globalThis.document];
try {
  globalThis.setInterval = fn => { assert.ok(!tick); tick = fn; return 1; };
  globalThis.clearInterval = () => { tick = undefined; };
  globalThis.performance = { now: () => now };
  globalThis.document = { hidden: false, createElement: () => ({ getContext: () => ctx }) };
  const focus = createVoiceFocus();
  focus.watch(video, frame);  // ancien contrat sans fenêtre de bouche
  assert.equal(tick, undefined);
  assert.equal(focus.permits(), false);
  const detach = focus.attach(() => { reads++; return audio; });
  const other = focus.attach(() => { throw Error("double mesure"); });
  now = 10;
  tick();
  audio = .04;
  image = still.slice();
  for (let y = 27; y < 33; y++) image.fill(15, y * 40 + 12, y * 40 + 28);
  for (now = 20; now <= 60; now += 20) {
    video.currentTime = now / 1000;
    tick();
  }
  assert.equal(reads, 4);
  assert.ok(focus.permits());
  const stamp = focus.revision();
  focus.watch(video, [.4, .418, .2, .2]); // léger hochement
  assert.equal(focus.revision(), stamp);
  assert.ok(focus.permits());
  focus.watch(video, [.35, .4, .2, .2]); // recadrage majeur
  assert.notEqual(focus.revision(), stamp);
  assert.ok(!focus.permits());
  other();
  assert.ok(tick);
  detach();
  assert.equal(tick, undefined);
  focus.watch(video, frame, null, false);
  assert.ok(!focus.active() && !focus.permits() && !focus.aligned());
  const release = focus.attach(() => audio);
  const step = (advance = true) => {
    now += 50;
    if (advance) video.currentTime = now / 1000;
    audio = audio === .04 ? .012 : .04;
    tick();
  };
  for (let i = 0; i < 20; i++) step();
  assert.ok(focus.permits() && !focus.aligned(), "Seul et visible, écouté même sans mouvement de lèvres");
  const mask = {zone:"near", frame, covered:true, close:true};
  focus.observe(video, mask);
  step();
  assert.ok(focus.permits() && !focus.active(), "Masque isolé");
  focus.observe(video, mask);
  step();
  assert.ok(focus.permits() && focus.active());
  for (let i = 0; i < 12; i++) step(false);
  assert.ok(focus.permits(), "Aperçu figé un instant pendant une phrase");
  for (let i = 0; i < 16; i++) step(false);
  assert.ok(!focus.permits(), "Image figée");
  step();
  assert.ok(focus.permits());
  focus.observe(video, {...mask, covered:false});
  assert.ok(focus.permits(), "Masque retiré");
  focus.observe(video, {...mask, covered:false, close:false, distance:1.2});
  step();
  assert.ok(focus.permits() && focus.present(), "Un pas de recul ne coupe pas la conversation");
  // Une tête tournée ne coupe pas la phrase, un départ si.
  const circuit = focus.revision();
  focus.observe(video, {zone:"away"});
  for (let i = 0; i < 20; i++) step();
  assert.ok(focus.permits() && focus.revision() === circuit, "Visage perdu une seconde");
  focus.observe(video, {zone:"near", frame:[.3,.35,.2,.2], close:true});
  step();
  assert.ok(focus.permits() && focus.revision() === circuit, "Tête déplacée sans couper le son");
  now += 2600;
  focus.observe(video, {zone:"away"});
  assert.ok(!focus.permits() && focus.mode() === "wait" && !focus.present(), "Personne partie");
  focus.observe(video, {...mask, covered:false, close:false, distance:1.2});
  assert.ok(!focus.present(), "À plus d’un mètre, une nouvelle personne n’ouvre pas le micro");
  focus.observe(video, {...mask, covered:false, distance:.3});
  assert.ok(focus.present(), "Tout près de l’écran");
  now += 2600;
  focus.observe(video, {...mask, covered:false, close:false, distance:1.5});
  assert.ok(!focus.present(), "Éloignée au-delà de 1,25 m");
  const group = {zone:"group", candidates:[
    {frame:[.24,.4,.2,.2],close:true}, {frame:[.56,.4,.2,.2],close:true}
  ]};
  focus.observe(video, group);
  step();
  image = still;
  step();
  step();
  assert.ok(!focus.permits(), "Deux mouvements simultanés");
  group.candidates[1].covered = true;
  focus.observe(video, group);
  focus.observe(video, group);
  step();
  assert.ok(focus.permits());
  focus.observe(video, {zone:"away"});
  assert.ok(!focus.permits());
  focus.observe(video, {zone:"paused"});
  assert.ok(!focus.permits() && focus.mode() === "paused", "Caméra transférée");
  focus.observe(video, {zone:"unavailable"});
  assert.ok(focus.permits() && focus.active() && focus.mode() === "unavailable", "Échec du filtre");
  release();
  focus.reset();
  assert.ok(focus.permits() && !focus.guarded(), "Mode audio sans caméra");
} finally {
  [globalThis.setInterval, globalThis.clearInterval, globalThis.performance, globalThis.document] = save;
}
console.log("NOURIA Voice Focus Standard · synchronisation, repli et arrêt vérifiés");
