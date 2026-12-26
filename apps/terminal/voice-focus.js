// Champ commun au cadrage YuNet et à la caméra locale, sans empreinte faciale.
// La région d'intérêt est relative au carré central envoyé par proximity.js.
export function validFrame(frame) {
  if (!Array.isArray(frame) || frame.length !== 4 || !frame.every(Number.isFinite)) return false;
  const [x, y, w, h] = frame;
  return x >= 0 && y >= 0 && w >= .05 && h >= .035 && x + w <= 1.001 && y + h <= 1.001 &&
    Math.abs(x + w / 2 - .5) <= .115;
}

const N = 40, HOLD = 460;

// Comparer le mouvement du bas du visage à celui des joues. Retirer le
// changement global de lumière et compenser un petit déplacement de la tête.
// Cet indice d'activité ne lit pas les lèvres et ne reconnaît pas la personne.
export function mouthMotion(before, after) {
  const difference = (x, y, offset) => after[y * N + x] - before[y * N + x + offset];
  let best = Infinity, shift, light;
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const offset = dx + N * dy;
      let sum = 0, squares = 0;
      for (let y = 12; y < 24; y += 2) {
        for (let x = 6; x < 34; x += 2) {
          const d = difference(x, y, offset);
          sum += d;
          squares += d * d;
        }
      }
      const error = squares / 84 - (sum / 84) ** 2 + (dx * dx + dy * dy) * .2;
      if (error < best) {
        best = error;
        shift = offset;
        light = sum / 84;
      }
    }
  }
  if (best > 18 ** 2 || Math.abs(light) > 32) return false;
  let mouth = 0, edges = 0;
  for (let y = 25; y < 36; y++) {
    for (let x = 4; x < 36; x++) {
      const d = Math.abs(difference(x, y, shift) - light);
      if (x >= 11 && x < 29) mouth += d;
      else edges += d;
    }
  }
  const movement = mouth / (18 * 11);
  return movement > 5 && movement > 2.5 + 1.5 * Math.max(Math.sqrt(best), edges / (14 * 11));
}

export function createVoiceFocus(onChange) {
  let video, frame, ctx, previous, interval, expires = 0, time = -1, last = 0;
  const listeners = new Set();
  function notify() {
    for (const update of listeners) update();
  }
  function discard() {
    previous = null;
    expires = 0;
    notify();
  }
  function reset() {
    if (!frame) return;
    clearInterval(interval);
    frame = video = ctx = null;
    time = -1;
    discard();
    onChange?.();
  }
  function sample() {
    const now = performance.now();
    if (!video || document.hidden || video.readyState < 2 || video.currentTime === time) {
      if (now - last > 360 && previous) discard();
      return;
    }
    time = video.currentTime;
    const w = video.videoWidth, h = video.videoHeight;
    const edge = Math.floor(Math.max(w, h) / 2);
    const [x, y, width, height] = frame;
    try {
      ctx.drawImage(video, (w - edge) / 2 + x * edge, (h - edge) / 2 + y * edge,
        width * edge, height * edge, 0, 0, N, N);
      const data = ctx.getImageData(0, 0, N, N).data;
      const gray = new Uint8Array(N * N);
      for (let i = 0; i < gray.length; i++) gray[i] = data[i * 4 + 1];
      if (previous && now - last <= 360 && mouthMotion(previous, gray)) {
        expires = now + HOLD;
        notify();
      }
      last = now;
      previous = gray;
    } catch {
      discard();
    } finally {
      ctx?.clearRect(0, 0, N, N);
    }
  }
  function watch(sensor, next) {
    if (frame) {
      // Comparer les deux images dans un même repère, jamais deux recadrages.
      if (next.some((v, i) => Math.abs(v - frame[i]) > frame[2] * .07)) {
        frame = next;
        discard();
      }
      return;
    }
    frame = next;
    video = sensor;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = N;
    ctx = canvas.getContext("2d", { willReadFrequently: true, alpha: false });
    discard();
    interval = setInterval(sample, 80);
    onChange?.();
    sample();
  }
  return {
    watch, reset, active: () => !!frame,
    permits: () => !frame || performance.now() < expires,
    subscribe(update) {
      listeners.add(update);
      update();
      return () => listeners.delete(update);
    },
    remaining: () => Math.max(0, expires - performance.now()) / 1000,
  };
}

// Même barrière audio avant le VAD local et le départ WebRTC. En groupe,
// le court retard récupère le début du mot visible une image plus tard.
// La fermeture est planifiée sur l'horloge audio même si l'interface se fige.
export function connectFocus(context, source, target, focus) {
  if (!focus) {
    source.connect(target);
    return () => source.disconnect();
  }
  let delay, gate, restricted;
  function disconnect() {
    source.disconnect();
    delay?.disconnect();
    gate?.disconnect();
    delay = gate = null;
  }
  function update() {
    if (restricted !== focus.active()) {
      disconnect();
      restricted = focus.active();
      if (!restricted) {
        source.connect(target);
        return;
      }
      delay = context.createDelay(.25);
      delay.delayTime.value = .16;
      gate = context.createGain();
      gate.gain.value = 0;
      source.connect(delay).connect(gate).connect(target);
    }
    if (!restricted) return;
    const now = context.currentTime, time = focus.remaining();
    gate.gain.cancelScheduledValues(now);
    gate.gain.setValueAtTime(time > 0 ? 1 : 0, now);
    if (time > 0) gate.gain.setValueAtTime(0, now + time);
  }
  const unsubscribe = focus.subscribe(update);
  return () => {
    unsubscribe();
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
