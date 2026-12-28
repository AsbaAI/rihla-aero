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

export function createVoiceFocus(onChange) {
  let video, frame, mouth, ctx, previous, interval, expires = 0, time = -1, last = 0;
  let group = false, revision = 0;
  const sync = createSynchrony();
  const listeners = new Set();
  const meters = new Set();
  function notify() {
    for (const update of listeners) update();
  }
  function discard() {
    previous = null;
    expires = 0;
    time = -1;
    revision++;
    sync.reset();
    notify();
  }
  function reset() {
    if (!frame) return;
    clearInterval(interval);
    interval = frame = video = ctx = mouth = null;
    group = false;
    discard();
    onChange?.();
  }
  function motion(now) {
    // L'horloge vidéo peut avancer entre deux images réelles.
    if (video.currentTime === time || (previous && now - last < 40)) return false;
    time = video.currentTime;
    const w = video.videoWidth, h = video.videoHeight;
    const edge = Math.floor(Math.max(w, h) / 2);
    const [x, y, width, height] = frame;
    ctx.drawImage(video, (w - edge) / 2 + x * edge, (h - edge) / 2 + y * edge,
      width * edge, height * edge, 0, 0, N, N);
    const data = ctx.getImageData(0, 0, N, N).data;
    const gray = new Uint8Array(N * N);
    for (let i = 0; i < gray.length; i++) gray[i] = data[i * 4 + 1];
    const moved = previous && now - last <= 300 && mouthMotion(previous, gray, mouth);
    last = now;
    previous = gray;
    return moved;
  }
  function sample() {
    const now = performance.now();
    if (document.hidden || video.readyState < 2 || (time !== -1 && now - last > 300)) {
      if (time !== -1) discard();
      return;
    }
    try {
      // WebRTC et le moniteur PCM partagent la même décision. Lire un seul
      // analyseur avant le gain, même si les deux graphes sont connectés.
      const read = meters.values().next().value;
      const moved = motion(now);
      const deadline = sync.sample(now, read(), moved);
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
    if (interval || !frame || !meters.size) return;
    interval = setInterval(sample, 20);
    // Attendre un vrai bloc du microphone avant la première mesure sonore.
    // L'image initiale sert uniquement de référence pour le mouvement.
    if (!document.hidden && video.readyState >= 2) {
      try {
        motion(performance.now());
      } catch {
        discard();
      } finally {
        ctx?.clearRect(0, 0, N, N);
      }
    }
  }
  function watch(sensor, next, region, restricted = true) {
    const box = mouthWindow(region);
    if (frame) {
      // Un léger mouvement de la tête ne doit pas vider les 160 ms de son
      // en transit. Comparer les centres et les dimensions du visage.
      const close = [0, 1].every(i => {
        const span = frame[i + 2], size = next[i + 2];
        const delta = next[i] - frame[i] + (size - span) / 2;
        return Math.abs(delta) <= .12 * span && Math.abs(size - span) <= .12 * span;
      });
      if (video === sensor && group === restricted && close) {
        if (next.some((v, i) => Math.abs(v - frame[i]) > frame[2] * .04)) {
          // Deux prises de vue dans des repères différents ne permettent
          // pas de constater un mouvement de bouche.
          frame = next;
          previous = null;
        }
        mouth = box;
        return;
      }
    } else {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = N;
      ctx = canvas.getContext("2d", { willReadFrequently: true, alpha: false });
    }
    group = restricted;
    frame = next;
    mouth = box;
    video = sensor;
    discard();
    start();
    onChange?.();
  }
  const aligned = () => performance.now() < expires;
  return {
    watch, reset, aligned, active: () => group,
    permits: () => !group || aligned(),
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
      if (!focus.active()) {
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
