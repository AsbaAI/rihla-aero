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

// Comparer la bouche au reste du visage entre deux images, après recalage de
// la tête au demi-pixel. Le lissage 3 × 3 efface le bruit du capteur, et le
// seuil suit le contraste : une bouche dans la pénombre bouge de peu de niveaux.
const residual = new Float32Array(N * N);
const peak = values => values.sort((a, b) => a - b)[Math.floor(values.length * .88)] || 0;
export function mouthMotion(before, after, box) {
  const [x, y, w, h] = mouthWindow(box);
  const left = Math.round(x * N), right = Math.round((x + w) * N);
  const top = Math.round(y * N), bottom = Math.min(N - 3, Math.round((y + h) * N));
  const errors = new Float32Array(49);
  let best = Infinity, column = 0, row = 0;
  for (let dy = -3; dy <= 3; dy++) {
    for (let dx = -3; dx <= 3; dx++) {
      let sum = 0, squares = 0, count = 0;
      for (let y = 10; y < Math.min(24, top); y += 2) {
        for (let x = 6; x < 34; x += 2) {
          const d = after[y * N + x] - before[(y + dy) * N + x + dx];
          sum += d;
          squares += d * d;
          count++;
        }
      }
      const variance = squares / count - (sum / count) ** 2;
      errors[(dy + 3) * 7 + dx + 3] = variance;
      const error = variance + (dx * dx + dy * dy) * .12;
      if (error < best) {
        best = error;
        column = dx;
        row = dy;
      }
    }
  }
  if (best > 22 ** 2) return false;
  // Minimum de la parabole passant par les trois erreurs voisines.
  const center = (row + 3) * 7 + column + 3;
  const refine = (value, step) => {
    if (Math.abs(value) === 3) return value;
    const a = errors[center - step], b = errors[center], c = errors[center + step], bend = a - 2 * b + c;
    return value + (bend > 1e-6 ? Math.max(-.5, Math.min(.5, .5 * (a - c) / bend)) : 0);
  };
  const dx = refine(column, 1), dy = refine(row, 7);
  let sum = 0, squares = 0, change = 0, count = 0;
  for (let y = 6; y < N - 1; y++) {
    for (let x = 3; x < N - 3; x++) {
      const u = Math.max(0, Math.min(N - 1.001, x + dx)), v = Math.max(0, Math.min(N - 1.001, y + dy));
      const i = (v | 0) * N + (u | 0), a = u % 1, b = v % 1;
      const d = after[y * N + x] - ((before[i] * (1 - a) + before[i + 1] * a) * (1 - b) +
        (before[i + N] * (1 - a) + before[i + N + 1] * a) * b);
      residual[y * N + x] = d;
      if (y < 10 || y >= top || x < 6 || x >= 34) continue;
      const value = after[y * N + x];
      sum += value;
      squares += value * value;
      change += d;
      count++;
    }
  }
  const light = change / count, contrast = Math.max(6, Math.sqrt(Math.max(0, squares / count - (sum / count) ** 2)));
  if (Math.abs(light) > 32) return false;
  const smooth = (x, y) => {
    let total = 0;
    for (let i = (y - 1) * N + x; i <= (y + 1) * N + x; i += N) total += residual[i - 1] + residual[i] + residual[i + 1];
    return Math.abs(total / 9 - light);
  };
  const mouth = [], rest = [];
  for (let y = Math.max(8, top - 9); y < bottom; y++) {
    if (y === top - 1) continue;
    for (let x = y < top ? 8 : 4; x < N - (y < top ? 8 : 4); x++)
      (y >= top && x >= left && x < right ? mouth : rest).push(smooth(x, y));
  }
  const movement = peak(mouth);
  return movement * 40 / contrast > 1.4 && movement > 1.4 * peak(rest);
}

function sameBox(frame, next) {
  return [0, 1].every(i => {
    const span = frame[i + 2], size = next[i + 2];
    const delta = next[i] - frame[i] + (size - span) / 2;
    return Math.abs(delta) <= .12 * span && Math.abs(size - span) <= .12 * span;
  });
}

// Mouvements [instant, visible] des dernières 450 ms.
export function speakingMouth(moves, now) {
  const recent = moves.filter(([at]) => now - at <= 450);
  const count = recent.filter(([, moved]) => moved).length;
  return count >= 3 && count >= .25 * recent.length;
}

// Une tête tournée, un reflet ou une image ratée ne doivent pas couper une
// phrase. Au-delà, la personne est considérée comme partie.
const GRACE = 2500;
// Rayon d'écoute : entrer à 1 m (1,10 m avec la marge de mesure), sortir à
// 1,25 m. Sans cet écart, le micro clignoterait à la limite.
const LEAVE = 1.25;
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
  // Mouvements récents de la bouche. Environ une image sur deux suffit à voir
  // parler ; une seule image isolée n'est que du bruit.
  let moves = [];
  const scene = {
    shown: 0, foreign: 0, level: 0, endless: 0, talked: false, watched: false,
    // true : il parle, false : bouche immobile, undefined : on ne sait pas.
    mouth() {
      const now = performance.now();
      if (!alone() || masked() || !moves.length || now - moves.at(-1)[0] > 260 || now - moves[0][0] < 180) return;
      return speakingMouth(moves, now);
    },
  };
  function newcomer() {
    moves = [];
    Object.assign(scene, { shown: 0, foreign: 0, level: 0, endless: 0, talked: false, watched: false });
  }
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
    newcomer();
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
        const compared = !!t.previous && now - last <= 300;
        const moved = fresh && motion(t, now);
        if (fresh && compared && alone()) {
          moves.push([now, moved]);
          if (moves.length > 40) moves.shift();
        }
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
    const inside = t => t?.close === true ||
      (data.zone === "near" && video === sensor && alone() && t?.distance <= LEAVE);
    const boxes = candidates.filter(t => inside(t) && validFrame(t.frame, data.zone === "focus"));
    if (boxes.length > 3) boxes.length = 0;
    clearTimeout(leaving);
    const remains = seen + GRACE - performance.now();
    if ((data.zone === "away" || (data.zone === "near" && !boxes.length)) && video === sensor && alone() && remains > 0) {
      leaving = setTimeout(() => observe(sensor, { zone: "away" }, personal), remains);
      return;
    }
    if (data.zone === "near" && boxes.length) seen = performance.now();
    const before = mode();
    // Se pencher ou bouger la tête ne change pas d'interlocuteur : garder le
    // son en transit et le même circuit audio.
    const follow = video === sensor && mobile === personal && alone() && !restricted && boxes.length === 1;
    const previousMask = targets.map(t => t.covered >= 2);
    if (video !== sensor || (!boxes.length && targets.length)) newcomer();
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
      // À 50 cm le visage est réduit dix fois : sans moyenne, la bouche scintille.
      ctx.imageSmoothingQuality = "high";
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
    observe, reset, aligned, mode, scene,
    // La dernière phrase entendue n'a été accompagnée d'aucun mouvement de lèvres.
    unseen: () => guarded() && scene.watched && !scene.talked,
    watch: (sensor, frame, mouth, restricted = true) => observe(sensor, {
      zone: restricted ? "focus" : "near", frame, mouth, close: true,
    }),
    guarded,
    // Faux quand la caméra ne voit personne à portée : le micro doit s'éteindre.
    present: () => !guarded() || targets.length > 0,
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
