import { AUDIO_DELAY, createSynchrony } from "./speaker-sync.js";

// Champ commun au cadrage YuNet et à la caméra locale, sans empreinte faciale.
export function validFrame(frame, group = true) {
  if (!Array.isArray(frame) || frame.length !== 4 || !frame.every(Number.isFinite)) return false;
  const [x, y, w, h] = frame;
  return x >= 0 && y >= 0 && w >= .05 && h >= .035 && x + w <= 1.001 && y + h <= 1.001 &&
    Math.abs(x + w / 2 - .5) <= (group ? .115 : .235);
}

const N = 40, DEFAULT_MOUTH = [.275, .625, .45, .275];
function mouthWindow(box) {
  if (!Array.isArray(box) || box.length !== 4 || !box.every(Number.isFinite)) return DEFAULT_MOUTH;
  const [x, y, w, h] = box;
  return x >= .05 && x + w <= .951 && y >= .47 && y + h <= .98 &&
    w >= .4 && w <= .6 && h === .25 ? box : DEFAULT_MOUTH;
}

// Compenser les petits déplacements de la tête et les variations de lumière
// avant de comparer le mouvement des lèvres à celui des joues.
export function mouthMotion(before, after, box) {
  const [x, y, w, h] = mouthWindow(box);
  const left = Math.round(x * N), right = Math.round((x + w) * N);
  const top = Math.round(y * N), bottom = Math.min(N - 2, Math.round((y + h) * N));
  const difference = (x, y, offset) => after[y * N + x] - before[y * N + x + offset];
  let best = Infinity, shift, light;
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const offset = dx + N * dy;
      let sum = 0, squares = 0, count = 0;
      for (let y = 10; y < Math.min(24, top); y += 2) {
        for (let x = 6; x < 34; x += 2) {
          const d = difference(x, y, offset);
          sum += d;
          squares += d * d;
          count++;
        }
      }
      const error = squares / count - (sum / count) ** 2 + (dx * dx + dy * dy) * .2;
      if (error < best) {
        best = error;
        shift = offset;
        light = sum / count;
      }
    }
  }
  if (best > 18 ** 2 || Math.abs(light) > 32) return false;
  let mouth = 0, edges = 0;
  for (let y = top; y < bottom; y++) {
    for (let x = 2; x < N - 2; x++) {
      const d = Math.abs(difference(x, y, shift) - light);
      if (x >= left && x < right) mouth += d;
      else edges += d;
    }
  }
  const movement = mouth / ((right - left) * (bottom - top));
  const sides = edges / ((N - 4 - right + left) * (bottom - top));
  return movement > 5 && movement > 2.5 + 1.5 * Math.max(Math.sqrt(best), sides);
}

function sameBox(frame, next) {
  return [0, 1].every(i => {
    const span = frame[i + 2], size = next[i + 2];
    const delta = next[i] - frame[i] + (size - span) / 2;
    return Math.abs(delta) <= .12 * span && Math.abs(size - span) <= .12 * span;
  });
}

// Une tête tournée, un reflet ou une image ratée ne doivent pas couper une
// phrase. Au-delà, la personne est considérée comme partie.
const GRACE = 2500;
// Un téléphone chargé peut figer l'aperçu un instant pendant la parole.
const FROZEN = 1200;

export function createVoiceFocus(onChange) {
  let video, ctx, interval, expires = 0, time = -1, last = 0, revision = 0;
  let stalled = -1;
  let targets = [], group = false, mobile = false, waiting = "wait";
  let lips = 0, seen = -Infinity, leaving;
  // Une personne seule face à l'écran est écoutée. Ses lèvres peuvent être
  // peu visibles (barbe, contre-jour, distance) : elles aident le détecteur
  // de parole sans jamais bloquer le son. Elles ne départagent qu'un groupe.
  const alone = () => !group && targets.length === 1;
  const listeners = new Set(), meters = new Set();
  const masked = () => targets.some(t => t.covered >= 2);
  const mode = () => !video ? "off" : !targets.length ? waiting : masked() ? "mask" : group ? "group" : "solo";
  function notify() {
    for (const update of listeners) update();
  }
  function discard() {
    for (const t of targets) {
      t.previous = null;
      t.sync.reset();
    }
    expires = lips = 0;
    time = -1;
    revision++;
    notify();
  }
  function reset() {
    if (!video) return;
    clearTimeout(leaving);
    seen = -Infinity;
    clearInterval(interval);
    interval = video = ctx = null;
    targets = [];
    group = false;
    waiting = "wait";
    discard();
    onChange?.();
  }
  function motion(t, now) {
    const w = video.videoWidth, h = video.videoHeight;
    const edge = mobile ? Math.min(w, h) : Math.floor(Math.max(w, h) / 2);
    const [x, y, width, height] = t.frame;
    ctx.drawImage(video, (w - edge) / 2 + x * edge, (h - edge) / 2 + y * edge,
      width * edge, height * edge, 0, 0, N, N);
    const data = ctx.getImageData(0, 0, N, N).data;
    const gray = new Uint8Array(N * N);
    for (let i = 0; i < gray.length; i++) gray[i] = data[i * 4 + 1];
    const moved = t.previous && now - last <= 300 && mouthMotion(t.previous, gray, t.mouth);
    t.previous = gray;
    return moved;
  }
  function sample(prime = false) {
    const now = performance.now();
    const track = video.srcObject?.getVideoTracks?.()[0];
    if (document.hidden || video.readyState < 2 || video.paused || track?.muted || track?.readyState === "ended" ||
        (time !== -1 && now - last > (alone() ? FROZEN : 300))) {
      stalled = video.currentTime;
      if (time !== -1) discard();
      return;
    }
    try {
      if (video.currentTime === stalled) return;
      stalled = -1;
      const fresh = time !== video.currentTime && (time === -1 || now - last >= 40);
      // Une caméra figée ne peut pas rouvrir le micro après expiration.
      if (time === -1 && !fresh) return;
      const rms = prime ? NaN : meters.values().next().value();
      let count = 0, deadline = 0;
      for (const t of targets) {
        if (t.covered >= 2) continue;
        const moved = fresh && motion(t, now);
        const until = t.sync.sample(now, rms, moved);
        if (until > now) {
          count++;
          deadline = until;
        }
      }
      if (fresh) {
        last = now;
        time = video.currentTime;
      }
      // Deux bouches actives sont ambiguës. Un masque stable ne prouve
      // aucune activité : si les lèvres manquent, laisser le VAD décider.
      if (count > 1) deadline = 0;
      lips = deadline;
      if (alone()) deadline = last + FROZEN;
      else if (!count && masked()) deadline = last + 300;
      if (deadline !== expires) {
        expires = deadline;
        notify();
      }
    } catch {
      discard();
    } finally {
      ctx?.clearRect(0, 0, N, N);
    }
  }
  function start() {
    if (interval || !targets.length || !meters.size) return;
    interval = setInterval(sample, 20);
    sample(true);
  }
  function observe(sensor, data, personal = false) {
    const restricted = data.zone === "focus" || data.zone === "group";
    const candidates = data.zone === "group" ? (Array.isArray(data.candidates) ? data.candidates : []) :
      data.zone === "near" || data.zone === "focus" ? [data] : [];
    // Seule, une personne est écoutée dès la distance d'accueil (1,5 m).
    const boxes = candidates.filter(t => (t?.close === true || data.zone === "near") &&
      validFrame(t.frame, data.zone === "focus"));
    if (boxes.length > 3) boxes.length = 0;
    clearTimeout(leaving);
    const remains = seen + GRACE - performance.now();
    if (data.zone === "away" && video === sensor && alone() && remains > 0) {
      leaving = setTimeout(() => observe(sensor, data, personal), remains);
      return;
    }
    if (data.zone === "near" && boxes.length) seen = performance.now();
    const before = mode();
    // Se pencher ou bouger la tête ne change pas d'interlocuteur : garder le
    // son en transit et le même circuit audio.
    const follow = video === sensor && mobile === personal && alone() && !restricted && boxes.length === 1;
    const previousMask = targets.map(t => t.covered >= 2);
    waiting = ["paused", "unavailable"].includes(data.zone) ? data.zone : "wait";
    const stable = video === sensor && group === restricted && mobile === personal &&
      boxes.length === targets.length && boxes.every((b, i) => sameBox(targets[i].frame, b.frame));
    group = restricted;
    mobile = personal;
    if (video !== sensor) stalled = -1;
    video = sensor;
    targets = boxes.map((b, i) => {
      const t = stable ? targets[i] : { frame: b.frame, sync: createSynchrony(), covered: 0 };
      // Un recadrage ne constitue pas un mouvement de lèvres.
      if (b.frame.some((v, j) => Math.abs(v - t.frame[j]) > t.frame[2] * .04)) {
        t.frame = b.frame;
        t.previous = null;
      }
      t.mouth = mouthWindow(b.mouth);
      t.covered = b.covered === true ? Math.min(2, t.covered + 1) : 0;
      return t;
    });
    if (follow || (stable && mode() === before &&
        targets.every((t, i) => previousMask[i] === (t.covered >= 2)))) {
      if (mode() !== before) {
        notify();
        onChange?.();
      }
      return;
    }
    if (targets.length && !ctx) {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = N;
      ctx = canvas.getContext("2d", { willReadFrequently: true, alpha: false });
    }
    clearInterval(interval);
    interval = null;
    discard();
    start();
    onChange?.();
  }
  const aligned = () => performance.now() < lips;
  const open = () => performance.now() < expires;
  // Un détecteur en panne ne doit pas rendre la borne sourde. Sans lui, la
  // proposition exige une confirmation explicite (voir active).
  const guarded = () => !!video && !(waiting === "unavailable" && !targets.length);
  return {
    observe, reset, aligned, mode,
    watch: (sensor, frame, mouth, restricted = true) => observe(sensor, {
      zone: restricted ? "focus" : "near", frame, mouth, close: true,
    }),
    guarded,
    // La validation par silence reste réservée à l'interlocuteur seul et visible.
    active: () => group || masked() || (!!video && !targets.length),
    permits: () => !guarded() || open(),
    revision: () => revision,
    attach(read) {
      meters.add(read);
      start();
      return () => {
        if (!meters.delete(read) || meters.size) return;
        clearInterval(interval);
        interval = null;
        discard();
      };
    },
    subscribe(update) {
      listeners.add(update);
      update();
      return () => listeners.delete(update);
    },
    remaining: () => Math.max(0, expires - performance.now()) / 1000,
  };
}

// L'analyse précède la porte audio. Le VAD et la piste WebRTC reçoivent
// des zéros si la cible est incertaine, sans interrompre leur horloge.
export function connectFocus(context, source, target, focus) {
  if (!focus) {
    source.connect(target);
    return () => source.disconnect();
  }
  const meter = context.createAnalyser();
  meter.fftSize = context.sampleRate > 64000 ? 2048 : context.sampleRate > 32000 ? 1024 : 512;
  const buffer = new Float32Array(meter.fftSize);
  source.connect(meter);
  let stamp = context.currentTime;
  const detach = focus.attach(() => {
    if (context.state !== "running" || context.currentTime === stamp) return NaN;
    stamp = context.currentTime;
    meter.getFloatTimeDomainData(buffer);
    let sum = 0;
    for (const x of buffer) sum += x * x;
    buffer.fill(0);
    return Math.sqrt(sum / buffer.length);
  });
  let delay, gate, revision;
  function disconnect() {
    meter.disconnect();
    delay?.disconnect();
    gate?.disconnect();
    delay = gate = null;
  }
  function update() {
    if (revision !== focus.revision()) {
      revision = focus.revision();
      disconnect();
      if (!focus.guarded()) {
        meter.connect(target);
        return;
      }
      delay = context.createDelay(.25);
      delay.delayTime.value = AUDIO_DELAY;
      gate = context.createGain();
      gate.gain.value = 0;
      meter.connect(delay).connect(gate).connect(target);
    }
    if (!gate) return;
    const now = context.currentTime, time = focus.remaining();
    gate.gain.cancelScheduledValues(now);
    gate.gain.setValueAtTime(time > 0 ? 1 : 0, now);
    if (time > 0) gate.gain.setValueAtTime(0, now + time);
  }
  const unsubscribe = focus.subscribe(update);
  return () => {
    unsubscribe();
    detach();
    source.disconnect();
    disconnect();
  };
}

// Opt-in réservé aux bornes calibrées. Ne jamais supposer que les deux
// canaux d’un téléphone représentent deux capsules gauche et droite.
const modules = new WeakMap();
export function loadPair(context, stream, paired) {
  if (!paired || !context.audioWorklet || stream.getAudioTracks()[0].getSettings?.().channelCount !== 2)
    return false;
  if (!modules.has(context)) modules.set(context, context.audioWorklet.addModule("/front-pair.js")
    .then(() => true, () => false));
  return modules.get(context);
}

export function frontInput(context, stream, enabled) {
  const raw = context.createMediaStreamSource(stream);
  if (!enabled) return raw;
  const node = new AudioWorkletNode(context, "nouria-front", { outputChannelCount: [1] });
  raw.connect(node);
  return {
    connect: target => node.connect(target),
    disconnect() {
      raw.disconnect();
      node.disconnect();
      node.port.postMessage("stop");
      node.port.close();
    },
  };
}
