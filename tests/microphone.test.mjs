// Simule les événements et les niveaux des paquets audio, sans jouer de son.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { microphone, utterance } from "../apps/terminal/microphone.js";
import { spokenDecision, isNoise, pauseHint } from "../apps/terminal/conversation.js";
import { closeness } from "../apps/terminal/voice-check.js";
import { noiseFilter } from "../apps/terminal/noise-processor.js";
import { transcriptionOptions, transcriptionRisk } from "../apps/terminal/realtime.js";

const live = { model: "gpt-live-transcribe", prompt: "Hall", delay: "low", language: "fr" };
const contextual = { ...live, keywords: ["NourIA", null, "", "<nom>", "A\nB", "ONCF"] };
assert.deepEqual(transcriptionOptions(contextual, "ma", false).keywords, ["NourIA", "ONCF"]);
assert.ok(!("keywords" in transcriptionOptions(contextual, "fr", true)));
for (const [language, languages] of [[null, ["fr", "en", "ar", "es"]], ["ma", ["ar", "fr"]],
  ["ar", ["ar"]], ["en", ["en"]], ["es", ["es"]], ["fr", ["fr"]]]) {
  const config = transcriptionOptions(live, language, false);
  assert.deepEqual(config.languages, languages);
  assert.ok(!("language" in config || "delay" in config));
}
for (const phrase of ["Où sont les toilettes ?", "Where are the restrooms?", "¿Los baños?",
  "أين دورات المياه؟", "فين الطواليط؟"]) assert.equal(pauseHint(phrase), "complete", phrase);
for (const phrase of ["Bonjour NourIA !", "Hello", "¡Hola!", "مَرْحَبًا", "السلام عليكم", "سلام", "عافاك"]) {
  assert.equal(pauseHint(phrase), "greeting");
  assert.notEqual(pauseHint(phrase, true), "greeting");
}
assert.equal(pauseHint("Bonjour, les toilettes ?"), "complete");
for (const phrase of ["Vol RX 101", "Je cherche la porte A03"]) assert.equal(pauseHint(phrase), "complete", phrase);
assert.equal(closeness("Je cherche la porte A03", "je cherche la porte A3."), 1);
assert.equal(closeness("Oui", ""), 0);
assert.ok(closeness("Vol RX101", "Vol Ericsson") < .7);
for (const phrase of ["Je voudrais…", "La salle de prière ou la…", "The pharmacy or…", "The pharmacy but", "Busco la…",
  "Los baños o…", "Je cherche la porte A", "Où est la porte", "Vol RX", "Vol RX 1", "Gate B", "أريد", "الصيدلية أو…", "بغيت", "La gare… non…"])
  assert.equal(pauseHint(phrase), "unfinished", phrase);

function endpoint(hint, { slow, continuing, pause, confirmation, floor = .01, frames = 44, gated = true } = {}) {
  const vad = utterance(48000, confirmation, slow, () => {}, undefined, null, null, null, gated);
  const block = (speaking) => vad(new Float32Array(960).fill(speaking ? .08 : .001), speaking ? .98 : floor);
  for (let i = 0; i < 40; i++) block(false);
  for (let i = 0; i < frames; i++) block(true);
  vad.hint(hint);
  if (pause) for (let i = 0; i < pause / 20; i++) assert.equal(block(false), undefined);
  if (continuing) for (let i = 0; i < (continuing === true ? 25 : continuing / 20); i++)
    assert.equal(block(true), undefined);
  for (let i = 1; i <= 80; i++) if (block(false)) return 20 * i;
}
// 220 ms de décalage WebRTC, puis au moins trois trames de marge.
assert.equal(endpoint("complete"), 280);
assert.equal(endpoint("complete", { frames: 16, continuing: 160 }), 280);
assert.equal(endpoint("complete", { frames: 16, continuing: 160, floor: .29 }), 640);
assert.equal(endpoint("complete", { frames: 16, continuing: 220 }), 640);
assert.equal(endpoint("complete", { continuing: true }), 400);
// Un aperçu Whisper peut annoncer la salutation avant la requête, comme GPT Live.
assert.equal(endpoint("greeting", { gated: false }), 1440);
assert.equal(endpoint("greeting", { gated: false, pause: 1280, continuing: true }), 640);
assert.equal(endpoint("greeting", { gated: false, confirmation: true, frames: 13 }), 340);
assert.equal(endpoint("complete", { gated: false }), 280);
assert.equal(endpoint("greeting"), 1440);
assert.equal(endpoint("greeting", { pause: 1280, continuing: true }), 640);
assert.equal(endpoint("complete", { floor: .29 }), 320);
assert.equal(endpoint("complete", { frames: 12 }), 320);
assert.equal(endpoint(undefined, { floor: .29 }), 480);
assert.equal(endpoint(undefined, { frames: 23 }), 640);
assert.equal(endpoint(undefined, { frames: 13, confirmation: true }), 340);
assert.equal(endpoint("complete", { pause: 260, continuing: true }), 640);
assert.equal(endpoint("unfinished", { pause: 860, continuing: true }), 640);
assert.equal(endpoint("unfinished"), 900);
assert.equal(endpoint("complete", { slow: true }), 720);
assert.equal(endpoint("unfinished", { slow: true }), 1160);

// Un premier mot, même faible, ne doit pas servir à calibrer le bruit ambiant.
for (const amplitude of [.004, .06]) {
  let start = null, ms = 0, captured;
  const vad = utterance(48000, false, false, () => { start = ms; });
  for (ms = 20; ms <= 1800 && !captured; ms += 20) {
    const speaking = ms <= 320;
    captured = vad(new Float32Array(960).fill(speaking ? amplitude : 0), speaking ? .95 : .01);
  }
  assert.ok(start !== null && start <= 120);
  assert.ok(captured && captured.filter(x => x > 0).length === 48000 * .32);
}

const base = { model: "gpt-4o-transcribe", prompt: "Voix au premier plan", language: "fr" };
assert.equal(transcriptionOptions(base, null, false).language, undefined);
for (const lang of ["fr", "ma", "ar", "es", "en"]) {
  const settings = transcriptionOptions(base, lang, true);
  assert.equal(settings.language, lang === "ma" ? "ar" : lang);
  assert.match(settings.prompt, /corriger/);
  assert.doesNotMatch(settings.prompt, /transcri|devine/i);
}
assert.notEqual(transcriptionOptions(base, "ma").prompt, transcriptionOptions(base, "ar").prompt);
assert.equal(base.language, "fr");
assert.equal(transcriptionRisk(undefined), "unknown");
assert.equal(transcriptionRisk([{ token: " ", logprob: -5 }]), "unknown");
assert.equal(transcriptionRisk([{ token: "نعم", logprob: -.09 }, { token: "!", logprob: -6 }]), "clear");
assert.equal(transcriptionRisk([{ token: "oui", logprob: -.65 }]), "check");
assert.equal(transcriptionRisk([{ token: "oui", logprob: -2 }]), "poor");
const strong = Array(16).fill({ token: "mot", logprob: -.01 });
assert.equal(transcriptionRisk([...strong, { token: "pas", logprob: -2.25 }]), "check");
assert.equal(transcriptionRisk([...strong, { token: "no", logprob: -4.5 }]), "poor");

const wasm = new WebAssembly.Module(readFileSync(new URL("../apps/terminal/vendor/audio/rnnoise.wasm", import.meta.url)));
for (const rate of [44100, 48000]) {
  const filter = noiseFilter(wasm, rate);
  let seed = 17, energy = 0, residue = 0;
  const out = new Float32Array(128);
  for (let n = 0; n < 420; n++) {
    const input = Float32Array.from(out, () => ((seed = seed * 16807 % 2147483647) / 2147483647 - .5) * .04);
    filter.process(input, out);
    if (n < 150) continue;
    energy += input.reduce((sum, x) => sum + x * x, 0);
    residue += out.reduce((sum, x) => sum + x * x, 0);
  }
  assert.ok(residue < energy && residue > 0);
  assert.ok(filter.probability() < .36);
  filter.close();

  // Un bruit fort ne doit pas masquer la voix faible qui lui succède.
  let starts = 0, result;
  const detect = utterance(rate, false, false, () => starts++);
  const send = (count, rms, p) => {
    for (let i = 0; i < count && !result; i++) result = detect(new Float32Array(rate / 50).fill(rms), p);
  };
  send(55, .04, .04);
  assert.equal(starts, 0);
  send(20, .001, .9);
  assert.equal(starts, 1);
  send(26, .02, .08);
  assert.equal(result, undefined, "laisser le temps de finir une demande brève");
  send(14, .002, .9);
  send(40, .03, .05);
  assert.ok(result?.length);
}

for (const yes of ["Oui, c’est bien !", "oui c'est bon", "Oui, c’est bien ça", "¡Sí!", "أجل", "واخا", "Yes, please"]) {
  assert.equal(spokenDecision(yes), "yes", yes);
}
for (const no of ["Non, c’est pas ça.", "non merci", "لا", "No, gracias"]) {
  assert.equal(spokenDecision(no), "no", no);
}
assert.equal(spokenDecision("Non, la salle de prière"), "other");
assert.equal(spokenDecision("Arrête."), "stop");

// Trames de 20 ms. Un signal faible après du silence doit être
// détecté, et le niveau exposé à la borne doit suivre la vraie entrée.
for (const background of [false, true]) {
  let starts = 0, result;
  const levels = [];
  const listen = utterance(48000, false, false, () => starts++, undefined, undefined, n => levels.push(n));
  function feed(count, amplitude) {
    for (let i = 0; i < count && !result; i++)
      result = listen(new Float32Array(960).fill(amplitude * (i % 2 ? 1 : .88)));
  }
  feed(50, 0);
  assert.equal(starts, 0);
  assert.ok(levels.length && levels.every(n => n === 0));
  feed(25, background ? .055 : .0025);
  assert.equal(starts, 1);
  assert.ok(levels.at(-1) > 0);
  assert.equal(result, undefined);
  feed(background ? 60 : 23, background ? .014 : 0);
  assert.ok(result?.length, "fin de parole sans attendre dix secondes");
  assert.equal(starts, 1);
}

// Fond stable à 0,008 RMS. Les deux phrases modulées sont sous le seuil
// historique sur une partie des syllabes. Le souffle et le choc restent muets.
for (const [expected, confirmation, signal] of [
  [true, false, [.009,.011,.015,.012,.014,.010,.016,.016,.014,.010,.016,.011,.010,.013,.011,.016,.015,.014,.010]],
  [true, true, [.012,.016,.017,.012,.014,.010,.011]],
  [false, false, Array(55).fill(.01)],
  [false, false, [.02,.019,.008,.008]],
]) {
  let starts = 0, end;
  const vad = utterance(48000, confirmation, false, () => starts++);
  for (const amplitude of [...Array(35).fill(.008), ...signal, ...Array(52).fill(.008)]) {
    end = vad(new Float32Array(960).fill(amplitude));
    if (end) break;
  }
  assert.equal(starts, Number(expected));
  assert.equal(!!end, expected);
}
for (const text of ["[bruit de fond]", "ضجيج", "(ruido de fondo)", "airport noise",
  "Última llamada para el vuelo RX102", "Merci, merci, merci !", "شكرا على المشاهدة",
  "Dernier appel pour Dakar", "Last boarding call for RX103", "يرجى من الركاب التوجه إلى البوابة",
  "Sous-titres réalisés par la communauté", "Gracias por ver este vídeo."])
  assert.ok(isNoise(text));
for (const text of ["Où sont les toilettes ?", "non", "no, la farmacia", "ضجيج عند البوابة",
  "When is the last call for my flight?", "J'ai entendu le dernier appel pour Dakar", "Help help help"])
  assert.ok(!isNoise(text));

const tick = () => new Promise((resolve) => setImmediate(resolve));
const packets = [];
const events = [];
const tracks = [];
let node;
let listen;
let sessions = 0;
let expectedConfirmation = false;
const preview = { intent: "toilet", poi: "poi.wc" };
let fetchResult = async () => ({ text: "oui", preview: expectedConfirmation ? undefined : preview });
globalThis.fetch = async (url, { body, signal }) => {
  assert.equal(url, "/v2/transcribe?lang=fr" + (expectedConfirmation ? "" : "&preview=1"));
  assert.equal(tracks.at(-1).enabled, false);
  packets.push({ body, signal });
  return { ok: true, json: fetchResult };
};
Object.defineProperty(globalThis, "navigator", {
  value: { mediaDevices: { getUserMedia: () => listen() } },
});
function media() {
  const track = {
    enabled: true,
    readyState: "live",
    stop() { this.readyState = "ended"; },
  };
  tracks.push(track);
  return { getTracks: () => [track], getAudioTracks: () => [track] };
}
listen = media;
class AudioNode {
  connect(other) { return other; }
  disconnect() {}
}
globalThis.window = {
  AudioContext: class {
    sampleRate = 48000;
    state = "running";
    audioWorklet = { addModule: async () => {} };
    createMediaStreamSource() { return new AudioNode(); }
    async resume() {}
    async close() { this.state = "closed"; }
  },
};
globalThis.AudioWorkletNode = class extends AudioNode {
  port = {};
  constructor() { super(); node = this; }
};
const record = (value) => events.push(value);
const received = [];
const mic = () => microphone(async () => {
  sessions++;
  return "demo";
}, "fr", record, (text, answer) => {
  received.push([text, answer]);
  record(text);
}, record);
const options = {
  locale: "fr-FR", handsFree: true, onInterim: record, onSpeech: () => record("heard"),
};
function input(milliseconds, level = 0) {
  const data = new Float32Array(960).fill(level);
  for (let t = 0; t < milliseconds; t += 20) node.port.onmessage?.({ data });
}
const active = mic();
await active.prime();
assert.equal(tracks.length, 0);
await active.start(options);
input(18000);
input(20, 0.02);
input(1000);
assert.deepEqual(events, ["micPermission", "listening"]);
assert.equal(packets.length, 0);
assert.equal(sessions, 0);
input(110, 0.04);
assert.equal(sessions, 1);  // Chargement pendant la phrase, sans envoi de PCM.
assert.equal(packets.length, 0);
input(410);
assert.equal(events.at(-1), "heard");
input(180);
await tick();
assert.deepEqual(events.splice(0), ["micPermission", "listening", "heard", "transcribing", "oui"]);
assert.equal(packets.length, 1);
assert.equal(sessions, 1);
assert.deepEqual(received.shift(), ["oui", preview]);
assert.ok(packets[0].body.size < 32000); // 19 secondes de veille exclues
assert.ok(packets[0].body.size >= 9600);
assert.ok(new Int16Array(await packets[0].body.arrayBuffer()).some((x) => x > 0));
assert.equal(tracks[0].enabled, false);

expectedConfirmation = true;
await active.start({ ...options, confirmation: true });
assert.equal(tracks.length, 1);
input(2000);
input(60, 0.025);
assert.deepEqual(events.splice(0), ["listening", "heard"]);
input(180);
assert.equal(packets.length, 1);
input(20);
await tick();
assert.deepEqual(events.splice(0), ["transcribing", "oui"]);
assert.equal(packets.length, 2);
assert.deepEqual(received.shift(), ["oui", undefined]);
expectedConfirmation = false;
fetchResult = () => new Promise((resolve) => { fetchResult = resolve; });
await active.start(options);
input(300, .005);
input(15000, 0.03);
await tick();
assert.equal(packets.at(-1).body.size, 320000);
active.pause();
assert.equal(packets.at(-1).signal.aborted, true);
fetchResult({ text: "late" });
await tick();
assert.deepEqual(events.splice(0), ["listening", "heard", "transcribing"]);

let native;
class Local {
  static async available(opts) {
    assert.deepEqual(opts, { langs: ["fr-FR"], processLocally: true });
    return "available";
  }
  get processLocally() { return this.local; }
  set processLocally(x) { this.local = x; }
  start(track) {
    assert.equal(this.processLocally, true);
    assert.equal(track, tracks.at(-1));
    native = this;
  }
  abort() { throw Error("already closed"); }
}
window.SpeechRecognition = Local;
await active.start(options);
input(20);
await tick();
function deliver(transcript, isFinal) {
  const match = Object.assign([{ transcript }], { isFinal });
  native.onresult({ results: [match], resultIndex: 0 });
}
input(120, 0.04);
deliver("Où est", false);
deliver("Où est la porte ?", true);
assert.deepEqual(events.splice(0), ["listening", "heard", "Où est", "Où est la porte ?"]);
assert.equal(packets.length, 3);
assert.deepEqual(received.at(-1), ["Où est la porte ?", undefined]);
assert.equal(tracks[0].enabled, false);

fetchResult = async () => ({ text: "non" });
await active.start(options);
input(20);
await tick();
input(180, 0.04);
native.onerror();
input(620);
await tick();
assert.deepEqual(events.splice(0), ["listening", "heard", "transcribing", "non"]);
assert.equal(packets.length, 4);
native = null;
window.SpeechRecognition = class extends Local { static async available() { return "downloadable"; } };
await active.start(options);
input(200, .002);
input(140, 0.04);
await tick();
assert.equal(native, null);
tracks[0].onmute();
assert.deepEqual(events.splice(0), ["listening", "heard", "voiceUnavailable"]);
assert.equal(tracks[0].enabled, false);
active.abort();
assert.equal(tracks[0].readyState, "ended");

// Le moteur de secours ne coupe pas une hésitation ou un débit lent.
delete window.SpeechRecognition;
const adaptive = mic();
for (const [slow, pause, end, confirmation, length] of [
  [false, 0, 320, false, 800],
  [false, 0, 460, false, 160],
  [false, 240, 560, false, 800],
  [true, 0, 720, false, 800],
  [true, 0, 720, true, 300],
  [false, 0, 320, true, 1000], // « Non, plutôt la salle de prière. »
]) {
  expectedConfirmation = confirmation;
  await adaptive.start({ ...options, slow, confirmation });
  const count = packets.length;
  input(240, .002);
  if (pause) {
    input(350, 0.04);
    input(pause);
  }
  input(length, 0.04);
  input(end - 20);
  await tick();
  assert.equal(events.at(-1), "heard");
  assert.equal(packets.length, count);
  input(20);
  await tick();
  assert.equal(packets.length, count + 1);
  assert.equal(events.at(-1), "non");
  events.length = 0;
}
adaptive.abort();
expectedConfirmation = false;

// Si l’utilisateur s’éloigne pendant le préchargement, ne rien transmettre.
let ready;
const count = packets.length;
const paused = microphone(() => new Promise(resolve => { ready = resolve; }), "fr", record, record, record);
await paused.start(options);
input(300, .002);
input(800, .05);
input(400);
paused.abort();
ready("demo");
await tick();
assert.equal(packets.length, count);
assert.equal(tracks.at(-1).readyState, "ended");
events.length = 0;

const delayed = mic();
let grant;
listen = () => new Promise((resolve) => { grant = resolve; });
const waiting = delayed.start(options);
delayed.abort();
grant(media());
await waiting;
assert.equal(tracks.at(-1).readyState, "ended");
assert.deepEqual(events.splice(0), ["micPermission"]);

// Un fond continu ne doit pas déclencher le micro. Le pic isolé en cours
// d'annonce est ignoré et une vraie interruption prend le tour.
let onset = 0;
const feed = (handler, count, level) => {
  let output;
  const frame = new Float32Array(960).fill(level);
  for (let i = 0; i < count; i++) output = handler(frame);
  return output;
};
const noisy = utterance(48000, false, false, () => onset++);
feed(noisy, 50, .012);
assert.equal(onset, 0);
feed(noisy, 40, .046);
assert.equal(onset, 1);
assert.ok(feed(noisy, 31, .012));
const overlap = utterance(48000, false, false, () => onset++, () => true);
feed(overlap, 15, .009);
feed(overlap, 3, .05);
feed(overlap, 10, .009);
assert.equal(onset, 1);
feed(overlap, 8, .05);
assert.equal(onset, 2);

// Le bruit de fond peut aussi apparaître après un silence numérique.
let triggered = 0;
const hallway = utterance(48000, false, false, () => triggered++);
feed(hallway, 50, 0);
for (let n = 0; n < 36; n++) feed(hallway, 1, n % 2 ? .007 : .006);
assert.equal(triggered, 0);
feed(hallway, 15, .045);
assert.equal(triggered, 1);

// Une ventilation déjà forte au démarrage ne doit pas devenir le locuteur.
for (const rms of [.025, .045]) {
  const strong = utterance(48000, false, false, () => onset++);
  feed(strong, 120, rms);
  assert.equal(onset, 2);
}
const { completeRequest } = await import("../apps/terminal/conversation.js");
for (const phrase of ["mon toilette", "Les toilettes ?", "où sont les toilettes s’il vous plaît"]) {
  assert.ok(completeRequest(phrase, preview));
}
for (const phrase of ["non, pas les toilettes", "la pharmacie puis les toilettes", "les toilettes et", "sans les toilettes"]) {
  assert.equal(completeRequest(phrase, preview), false, phrase);
}
for (const flags of [{ assist: "lost_child" }, { choices: ["poi.wc", "poi.prayer"] }, { accessible: true }]) {
  assert.equal(completeRequest("les toilettes", { ...preview, ...flags }), false);
}
for (const phrase of ["euh non", "non, c’est pas ça", "oui enfin non", "attendez"]) {
  assert.equal(spokenDecision(phrase), "no", phrase);
}

// Une destination unique reconnue par le serveur, y compris hors du plan.
// Un numéro tronqué, un refus ou un choix multiple exigent la phrase finale.
for (const [phrase, intent, poi] of [
  ["Où puis-je trouver les toilettes ?", "toilet", "poi.wc"],
  ["Comment puis-je rejoindre l'enregistrement ?", "checkin", "node.checkin"],
  ["Where is baggage claim?", "baggage_claim"],
  ["Où récupérer mes bagages ?", "baggage_claim"],
  ["Ma correspondance", "transfer"],
  ["¿Dónde están los taxis?", "transport"],
  ["أين المصلى؟", "prayer", "poi.prayer"],
  ["فين كاينة الطواليط عفاك", "toilet", "poi.wc"],
  ["la porte A 03", "gate_only", "gate.A03"],
]) assert.ok(completeRequest(phrase, { intent, poi }), phrase);
assert.ok(completeRequest("Vol RX 101", { intent: "identified", flight_code: "RX101" }));
for (const [phrase, answer] of [
  ["RX10", { intent: "identified", flight_code: "RX101" }],
  ["la porte A01", { intent: "gate_only", poi: "gate.A03" }],
  ["la porte A", { intent: "gate_only", poi: "gate.A03" }],
  ["les toilettes ou la pharmacie", { intent: "pharmacy", poi: "poi.help" }],
  ["no quiero un taxi", { intent: "transport" }],
  ["I want a taxi and a bus", { intent: "transport" }],
  ["Les toilettes", { ...preview, departure_options: ["RX101"] }],
  ["La pharmacie", { intent: "pharmacy" }],
  ["Oui", preview],
]) assert.equal(completeRequest(phrase, answer), false, phrase);

let elapsed = 0;
const previews = [];
const speech = utterance(48000, false, false, () => {}, undefined, () => previews.push(elapsed));
feed(speech, 15, 0);
for (elapsed = 20; elapsed <= 8000; elapsed += 20) feed(speech, 1, .045);
assert.equal(previews.length, 4);
assert.ok(previews[0] < 1000 && previews[1] < 2300 && previews.at(-1) < 7200);

// Une demande Auto très courte part directement en transcription finale.
// Une phrase plus longue envoie le premier extrait dès 1 s de PCM disponible.
for (const rate of [44100, 48000]) {
  for (const duration of [480, 1800]) {
    const clips = [];
    const detect = utterance(rate, false, false, () => {}, undefined,
      samples => clips.push(samples.length), null, null, false, true);
    const packet = new Float32Array(rate / 50);
    for (let t = -500; t < duration; t += 20) {
      assert.equal(detect(packet.fill(t < 0 ? 0 : .045)), undefined);
    }
    if (duration < 500) assert.deepEqual(clips, []);
    else {
      assert.equal(clips.length, 2);
      assert.equal(clips[0], rate);
      assert.ok(clips[1] > clips[0]);
    }
    let tail;
    for (let i = 0; i < 40 && !tail; i++) tail = detect(packet.fill(0));
    assert.ok(tail?.length >= duration / 1000 * rate);
  }
}

// L'indice visuel n'est pas une détection de parole à lui seul.
const { mouthMotion, validFrame, loadPair } = await import("../apps/terminal/voice-focus.js");
const { FrontPair } = await import("../apps/terminal/front-pair.js");
const { captureOptions } = await import("../apps/terminal/direct.js");
assert.ok(validFrame([.4, .4, .2, .2]));
for (const frame of [null, [.1, .3, .2, .2], [.4, .9, .2, .2], [.4, .4, NaN, .2]])
  assert.ok(!validFrame(frame));
const face = Uint8Array.from({length:1600}, (_, i) => 45 + i % 91);
const shifted = face.map((_, i) => face[i-1] + 10);
assert.ok(!mouthMotion(face, shifted));
assert.ok(!mouthMotion(face, face.map(x => x + 20)));
for (let y = 28; y < 32; y++) shifted.fill(15, 40*y + 12, 40*y + 28);
assert.ok(mouthMotion(face, shifted));
assert.equal(captureOptions(false).channelCount, 1);
assert.equal(captureOptions(true).channelCount.ideal, 2);
const mono = {getAudioTracks: () => [{getSettings: () => ({channelCount:1})}]};
assert.equal(await loadPair({audioWorklet:{}}, mono, true), false);

// Banc reproductible, deux canaux à 48 kHz. La source centrale est en
// phase, le bruit latéral arrive huit échantillons plus tard à droite.
const rate = 48000;
let seed = 7;
const noise = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - .5;
const side = Float32Array.from({length: 2 * rate + 8}, noise);
const front = Float32Array.from({length: 2 * rate}, () => .10 * noise());
const left = front.map((x, i) => x + .22 * side[i]);
const right = front.map((x, i) => x + .22 * side[i + 8]);
const output = new Float32Array(front.length);
const pair = new FrontPair(rate);
for (let i = 0; i < output.length; i += 128)
  pair.filter(left.subarray(i, i+128), right.subarray(i, i+128), output.subarray(i, i+128));
let original = 0, residual = 0, projection = 0, reference = 0;
for (let i = rate; i < output.length; i++) {
  const j = i - pair.delay;
  residual += (output[i] - front[j]) ** 2;
  original += (left[j] - front[j]) ** 2;
  projection += output[i] * front[j];
  reference += front[j] ** 2;
}
const reduction = 10 * Math.log10(original / residual);
assert.ok(reduction > 6 && Math.abs(projection / reference - 1) < .05);
console.log("Banc stéréo synthétique, réduction du résidu face au canal gauche (dB)", reduction.toFixed(2));

// Un murmure de fond (écho de l'avatar, foule) ne doit jamais rendre sourd
// aux tours suivants : une voix normale ou douce reste entendue.
for (const [murmur, voice] of [[.009, .010], [.0005, .006]]) {
  let start = null, ms = 0, captured;
  const vad = utterance(48000, false, false, () => { start = ms; });
  for (ms = 20; ms <= 5000 && !captured; ms += 20) {
    const before = ms <= 1500, speaking = !before && ms <= 2700;
    captured = vad(new Float32Array(960).fill(before ? murmur : speaking ? voice : .0005),
      before ? .55 : speaking ? .92 : .02);
  }
  assert.ok(start !== null && captured, `voix ${voice} après un murmure ${murmur}`);
}
