/** Un flux par conversation. Aucun son n'est conservé entre deux tours. */
import { audioOptions } from "./direct.js";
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
export function utterance(rate, confirmation, slow, onSpeech, overlapping = () => false, partial) {
  const before = new Float32Array(Math.ceil(0.32 * rate));
  let onset = 0, elapsed = 0, nextPreview = 2.2 * rate;
  let hesitant = false;
  let samples, offset = 0, voiced = 0, lastVoice = 0, noise = 0.003;
  return function receive(block) {
    let energy = 0;
    for (const x of block) energy += x * x;
    const rms = Math.sqrt(energy / block.length);
    const barge = !samples && overlapping();
    elapsed += block.length;
    // Apprendre un fond stable sans incorporer les syllabes ni les pics.
    const threshold = barge ? Math.max(.021, noise * 3) :
      Math.max(confirmation ? .0055 : .007, noise * (samples ? 1.55 : 2.05));
    const loud = rms > threshold;
    if (!samples) {
      onset = (barge ? .14 : confirmation ? .05 : .07) * rate;
      if (!loud || (elapsed < .12 * rate && rms < .019)) {
        const alpha = elapsed < .12 * rate ? .32 : rms < noise ? .12 : .045;
        noise = Math.max(.0015, noise + alpha * (rms - noise));
      }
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
    if (partial && loud && !confirmation && duration < 7.2 && duration >= nextPreview / rate) {
      nextPreview += rate * 2.4;
      partial(samples.subarray(0, offset));
    }
    const end = slow || hesitant ? .56
      : confirmation && duration < .65 ? .20 : duration < .32 ? .46 : .32;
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

export function microphone(session, lang, progress, result, fail, device) {
  let { context, stream } = device || {};
  let worklet, turn;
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
    old.partial?.abort();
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

  async function start({ confirmation, handsFree, slow, onSpeech, onInterim, locale, duringReply, streamText = false, language = lang } = {}) {
    if (closed) return;
    pause();
    let node, source, filter, track, watchdog, silence, sessionReady;
    let speaking = false, sending = false;
    const current = { controller: new AbortController(), mute };
    turn = current;
    function mute() {
      clearTimeout(watchdog);
      clearTimeout(silence);
      if (context) context.onstatechange = null;
      if (track) {
        track.onended = track.onmute = null;
        if (!device?.continuous) track.enabled = false;
      }
      node?.disconnect();
      filter?.disconnect();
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
      // Préparer la session avant le premier aperçu. En cas d’échec,
      // retenter une fois à la fin de la prise de parole.
      if (turn === current) sessionReady = session().catch(() => null);
    }

    try {
      const localEngine = onInterim && installedRecognizer(locale);
      const resumed = prime();
      if (!resumed) return unavailable();
      if (!stream || stream.getAudioTracks()[0]?.readyState !== "live") {
        progress("micPermission");
        const media = await navigator.mediaDevices.getUserMedia({
          audio: audioOptions,
          video: false,
        });
        if (turn !== current) return media.getTracks().forEach((t) => t.stop());
        stream = media;
      }
      track = stream.getAudioTracks()[0];
      track.onended = unavailable;
      watchdog = setTimeout(unavailable, 9000);
      if (!device?.continuous) track.enabled = false;
      const [running, loaded] = await Promise.all([resumed, worklet]);
      if (turn !== current) return;
      if (!running || track.readyState !== "live") return unavailable();
      const rate = context.sampleRate;
      if (rate < 16000) return unavailable();
      // Les aperçus Whisper restent provisoires et ne lancent jamais une action.
      async function interim(samples) {
        if (!streamText || !onInterim || current.recognizer || current.partial || sending) return;
        const pending = new AbortController();
        current.partial = pending;
        try {
          const id = await sessionReady;
          if (!id || pending.signal.aborted) return;
          const data = pcm16(samples, rate);
          const out = await api("transcribe?lang=" + language + "&partial=1", data, id, pending.signal);
          if (!pending.signal.aborted && turn === current && !sending && out.text) onInterim(out.text);
        } catch {
          // Une saturation de la borne ne doit pas interrompre la question.
        } finally {
          current.partial = null;
        }
      }
      let voiced = false, overlap = false;
      const detect = utterance(rate, confirmation, slow, () => {
        voiced = true;
        speechStarted();
      }, () => overlap, interim);
      let ready = false, announced = false;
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
          const path = "transcribe?lang=" + language + (confirmation ? "" : "&preview=1");
          const out = await api(path, data, id, current.controller.signal);
          finish(out.text?.trim(), "noSpeech", out.preview);
        } catch (error) {
          const transient = !error.status || [429, 502, 503, 504].includes(error.status);
          finish("", transient && device?.continuous ? "voiceBusy" :
            error.status === 410 ? "expired" : "voiceUnavailable");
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
          // Un changement de sortie audio peut brièvement masquer la piste.
          // Le watchdog détecte une vraie perte de paquets.
          track.onmute = device?.continuous ? null : unavailable;
          context.onstatechange = () => {
            if (turn === current && context.state !== "running") {
              if (device?.continuous && context.state !== "closed") context.resume().catch(() => {});
              else unavailable();
            }
          };
        }
        if (!announced && !speaking) {
          overlap = !!duringReply?.();
          if (!overlap) {
            announced = true;
            progress("listening");
            if (turn !== current) return;
            if (!handsFree && !device?.continuous) silence = setTimeout(() => finish(""), 7000);
            if (localEngine) localEngine.then(local);
          } else if (track.getSettings?.().echoCancellation === false) return;
        }
        const samples = detect(input);
        if (!samples || turn !== current) return;
        current.partial?.abort();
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
      // Atténuer les vibrations continues et le souffle de ventilation.
      filter = context.createBiquadFilter?.();
      if (filter) {
        filter.type = "highpass";
        filter.frequency.value = 90;
        source.connect(filter);
      }
      (filter || source).connect(node).connect(context.destination);
    } catch {
      unavailable();
    }
  }
  return { prime, start, pause, abort };
}
