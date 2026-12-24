/** Un flux par conversation. Aucun son n'est conservé entre deux tours. */
import { api } from "./network.js";

function pcm16(samples, rate) {
  const step = rate / 16000;
  const length = Math.min(14 * 16000, Math.floor(samples.length / step));
  const data = new DataView(new ArrayBuffer(Math.max(4800, length) * 2));
  let from = 0;
  for (let i = 0; i < length; i++) {
    const to = Math.floor((i + 1) * step);
    let sum = 0;
    for (let k = from; k < to; k++) sum += samples[k];
    const sample = Math.min(1, Math.max(-1, sum / (to - from)));
    data.setInt16(2 * i, Math.round(sample * 32767), true);
    from = to;
  }
  return new Blob([data], { type: "application/octet-stream" });
}

// Pendant la veille, seules les 320 dernières millisecondes restent en mémoire.
// Elles préservent l'attaque des mots courts, y compris « oui » et « non ».
function utterance(rate, confirmation, slow, onSpeech) {
  const before = new Float32Array(Math.ceil(0.32 * rate));
  const onset = (confirmation ? 0.055 : 0.09) * rate;
  let hesitant = false;
  let samples, offset = 0, voiced = 0, lastVoice = 0, noise = 0.003;
  return function receive(block) {
    let energy = 0;
    for (const x of block) energy += x * x;
    const rms = Math.sqrt(energy / block.length);
    const loud = rms > Math.max(confirmation ? 0.0055 : 0.008, noise * (samples ? 1.6 : 2.3));
    if (!samples) {
      if (!loud) noise += 0.08 * (rms - noise);
      for (const x of block) before[offset++ % before.length] = x;
      voiced = loud ? voiced + block.length : Math.max(0, voiced - block.length);
      if (voiced < onset) return;
      samples = new Float32Array(14 * rate);
      const head = offset % before.length;
      samples.set(before.subarray(head));
      samples.set(before.subarray(0, head), before.length - head);
      offset = lastVoice = before.length;
      onSpeech();
      return;
    }
    const part = block.subarray(0, samples.length - offset);
    samples.set(part, offset);
    offset += part.length;
    if (loud) {
      // Un second groupe de mots après une pause laisse plus de temps à la suite.
      if (offset - part.length - lastVoice >= .16 * rate) hesitant = true;
      lastVoice = offset;
    }
    const duration = (lastVoice - before.length + onset) / rate;
    const end = slow || hesitant ? .54
      : confirmation && duration < .65 ? .22 : duration < .32 ? .46 : .38;
    if (offset === samples.length || offset - lastVoice >= Math.round(end * rate))
      return samples.subarray(0, Math.min(offset, lastVoice + Math.round(0.16 * rate)));
  };
}

// L'API historique peut transmettre le son à un fournisseur tiers. Exiger
// explicitement un pack déjà installé ET le traitement local sur l'instance.
async function installedRecognizer(locale) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!locale || !Recognition?.available || !Recognition.prototype
      || !("processLocally" in Recognition.prototype)) return;
  try {
    const state = await Recognition.available({ langs: [locale], processLocally: true });
    if (state === "available") return Recognition;
  } catch {
    // Navigateur ou politique de permissions incompatible. Utiliser le PCM privé.
  }
}

function stopRecognizer(turn) {
  const engine = turn.recognizer;
  if (!engine) return;
  turn.recognizer = null;
  engine.onresult = engine.onerror = engine.onend = null;
  try {
    engine.abort();
  } catch {
    // Certains moteurs lèvent InvalidStateError si l'écoute est déjà terminée.
  }
}

export function microphone(session, lang, progress, result, fail) {
  let context, worklet, stream, turn;
  let closed = false;

  // Peut être appelé pendant le geste d'activation sur iOS. N'ouvre aucun capteur.
  function prime() {
    if (closed) return;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      context ??= new Audio();
      worklet ??= context.audioWorklet?.addModule("/voice-processor.js").then(
        () => true,
        () => false,
      );
      return context.resume().then(() => true, () => false);
    } catch {
      return false;
    }
  }
  function pause() {
    if (!turn) return;
    const old = turn;
    turn = null;
    old.controller.abort();
    old.mute();
    clearTimeout(old.finalTimer);
    stopRecognizer(old);
  }
  function abort() {
    closed = true;
    pause();
    stream?.getTracks().forEach((track) => track.stop());
    stream = null;
    context?.close().catch(() => {});
    context = null;
  }

  async function start({ confirmation, handsFree, slow, onSpeech, onInterim, locale } = {}) {
    if (closed) return;
    pause();
    let node, source, track, watchdog, silence, sessionReady;
    let speaking = false, sending = false;
    const current = { controller: new AbortController(), mute };
    turn = current;
    function mute() {
      clearTimeout(watchdog);
      clearTimeout(silence);
      if (context) context.onstatechange = null;
      if (track) {
        track.onended = track.onmute = null;
        track.enabled = false;
      }
      node?.disconnect();
      source?.disconnect();
      if (node?.port) {
        // Un contexte est réutilisé pendant plusieurs tours. Mettre aussi
        // fin au processeur de ce tour sur le fil de traitement audio.
        node.port.onmessage = null;
        node.port.postMessage?.("stop");
        node.port.close?.();
      } else if (node) node.onaudioprocess = null;
      node = source = null;
    }
    function finish(text, error = "noSpeech", preview) {
      if (turn !== current) return;
      pause();
      if (text) result(text, preview);
      else fail(error);
    }
    const unavailable = () => finish("", "voiceUnavailable");
    function speechStarted() {
      if (speaking) return;
      speaking = true;
      clearTimeout(silence);
      onSpeech?.();
      // Préparer Whisper pendant la phrase, sans envoyer de son en cours de
      // capture. Une session refusée peut être retentée à la fin du tour.
      if (turn === current) sessionReady = session().catch(() => null);
    }

    try {
      const localEngine = onInterim && installedRecognizer(locale);
      const resumed = prime();
      if (!resumed) return unavailable();
      if (!stream || stream.getAudioTracks()[0]?.readyState !== "live") {
        progress("micPermission");
        const media = await navigator.mediaDevices.getUserMedia({
          audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
          video: false,
        });
        if (turn !== current) return media.getTracks().forEach((t) => t.stop());
        stream = media;
      }
      track = stream.getAudioTracks()[0];
      track.onended = unavailable;
      watchdog = setTimeout(unavailable, 9000);
      track.enabled = false;
      const [running, loaded] = await Promise.all([resumed, worklet]);
      if (turn !== current) return;
      if (!running || track.readyState !== "live") return unavailable();
      const rate = context.sampleRate;
      if (rate < 16000) return unavailable();
      let voiced = false;
      const detect = utterance(rate, confirmation, slow, () => {
        voiced = true;
        speechStarted();
      });
      let ready = false;
      let send;
      // Le moteur local peut échouer ou s'arrêter de lui-même. Le tampon PCM
      // du même tour prend alors le relais sans redemander la question.
      async function transcribe(samples) {
        if (turn !== current || sending) return;
        sending = true;
        clearTimeout(current.finalTimer);
        stopRecognizer(current);
        try {
          const data = pcm16(samples, rate);
          const id = (await sessionReady) || (turn === current && await session());
          if (turn !== current) return;
          // Les confirmations se décident sur le terminal. Pour une demande,
          // grouper l’interprétation sans effet de bord et la transcription.
          const path = "transcribe?lang=" + lang + (confirmation ? "" : "&preview=1");
          const out = await api(path, data, id, current.controller.signal);
          finish(out.text?.trim(), "noSpeech", out.preview);
        } catch (error) {
          finish("", error.status === 429 ? "voiceBusy" : "voiceUnavailable");
        }
      }
      function nativeFailed() {
        stopRecognizer(current);
        if (speaking && !voiced) finish("");
        else send?.();
      }
      function local(Recognition) {
        if (!Recognition || turn !== current || speaking || send) return;
        try {
          const engine = new Recognition();
          engine.processLocally = true;
          if (engine.processLocally !== true) return;
          engine.lang = locale;
          engine.interimResults = true;
          engine.continuous = false;
          engine.onerror = engine.onend = nativeFailed;
          engine.onresult = (event) => {
            if (turn !== current || sending || engine !== current.recognizer) return;
            const match = event.results[event.resultIndex];
            const text = match?.[0]?.transcript?.trim();
            if (!text) return;
            speechStarted();
            if (turn !== current) return;
            if (match.isFinal) finish(text);
            else onInterim(text);
          };
          current.recognizer = engine;
          engine.start(track);
        } catch {
          nativeFailed();
        }
      }
      function receive(input) {
        if (turn !== current || send) return;
        if (track.muted || context.state !== "running" || !input.length) return;
        clearTimeout(watchdog);
        watchdog = setTimeout(unavailable, 1500);
        if (!ready) {
          ready = true;
          track.onmute = unavailable;
          context.onstatechange = () => {
            if (turn === current && context.state !== "running") unavailable();
          };
          progress("listening");
          if (turn !== current) return;
          if (!handsFree) silence = setTimeout(() => finish(""), 7000);
          if (localEngine) localEngine.then(local);
        }
        const samples = detect(input);
        if (!samples || turn !== current) return;
        send = () => transcribe(samples);
        mute();
        progress("transcribing");
        if (turn !== current) return;
        if (!current.recognizer) return send();
        current.finalTimer = setTimeout(send, confirmation ? 150 : 220);
        try {
          current.recognizer.stop();
        } catch {
          send();
        }
      }

      source = context.createMediaStreamSource(stream);
      if (loaded) {
        node = new AudioWorkletNode(context, "rihla-voice");
        node.port.onmessage = (event) => receive(event.data);
      } else {
        node = context.createScriptProcessor(1024, 1, 1);
        node.onaudioprocess = (event) => receive(event.inputBuffer.getChannelData(0));
      }
      track.enabled = true;
      source.connect(node).connect(context.destination);
    } catch {
      unavailable();
    }
  }
  return { prime, start, pause, abort };
}
