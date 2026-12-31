/** Un flux par conversation. Aucun son n'est conservé entre deux tours. */
import { connectFocus, frontInput, loadPair } from "./voice-focus.js";
import { captureOptions } from "./direct.js";
import { api } from "./network.js";

export const LISTEN_MS = 10000;
// Retard de la piste envoyée : il garde l'attaque des mots, le temps que la
// voix soit confirmée. En fin de phrase, ce reste doit partir avant la clôture.
export const SEND_DELAY = .22;

// Une seule compilation par contexte. Une perte réseau au démarrage ne
// doit pas bloquer le micro ni forcer un second accès au périphérique.
const filters = new WeakMap();
function prepareNoiseFilter(context) {
  if (!context.audioWorklet || !context.createBiquadFilter || !window.WebAssembly ||
      ![44100, 48000].includes(context.sampleRate)) return;
  if (!filters.has(context)) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3500);
    filters.set(context, fetch("/vendor/audio/rnnoise.wasm", {
      signal: controller.signal, credentials: "same-origin", redirect: "error",
    }).then(async response => {
      if (response.ok) return WebAssembly.compile(await response.arrayBuffer());
    }).catch(() => undefined).finally(() => clearTimeout(timer)));
  }
  return filters.get(context);
}

function pcm16(samples, rate) {
  const step = rate / 16000;
  const length = Math.min(10 * 16000, Math.floor(samples.length / step));
  const data = new DataView(new ArrayBuffer(Math.max(4800, length) * 2));
  // Après détection seulement, relever une voix faible avant quantification.
  // Le gain est borné et identique sur toute la phrase, pauses comprises.
  let peak = 0;
  for (const value of samples) peak = Math.max(peak, Math.abs(value));
  const gain = peak > 0 && peak < .12 ? Math.min(24, .18 / peak) : 1;
  let from = 0;
  for (let i = 0; i < length; i++) {
    const to = Math.floor((i + 1) * step);
    let sum = 0;
    for (let k = from; k < to; k++) sum += samples[k];
    const sample = Math.min(1, Math.max(-1, gain * sum / (to - from)));
    data.setInt16(2 * i, Math.round(sample * 32767), true);
    from = to;
  }
  return new Blob([data], { type: "application/octet-stream" });
}

// Pendant la veille, seules les 320 dernières millisecondes restent en mémoire.
// Elles préservent l'attaque des mots courts, y compris « oui » et « non ».
export function utterance(rate, confirmation, slow, onSpeech, overlapping = () => false, partial, level, aligned, gated = false, automatic = false, scene, onRestart) {
  const before = new Float32Array(Math.ceil(0.32 * rate));
  // Le premier aperçu sert aux demandes courtes. Espacer ensuite les
  // reprises pour laisser le décodeur libre pour la phrase finale.
  const previews = [.54, 1.32, 3.12, 6.12];
  let onset = 0, elapsed = 0, nextPreview = 0;
  // Un fond qui augmente pendant la question ne doit pas prolonger la
  // capture jusqu'à la limite. Analyser les niveaux des dernières 520 ms.
  const levels = [];
  // Une voix faible se distingue aussi par les variations entre syllabes.
  // Ce second critère ne s’applique ni à une interruption ni au silence numérique.
  const recent = [];
  let ambient = 0;
  let levelSamples = 0, loudest = 0;
  let peak = 0, floor = 0, consecutive = 0;
  let hesitant = false, hint, hintAt;
  let samples, offset = 0, voiced = 0, lastVoice = 0, noise = 0.003;
  function tail() {
    if (!samples) return;
    // Lèvres vues puis perdues : c'était sa propre voix, pas le fond.
    if (spoke > .3) scene.foreign = Math.max(0, scene.foreign - Math.min(added, 1.2));
    added = 0;
    return samples.subarray(0, Math.min(offset, lastVoice + Math.round(0.16 * rate)));
  }
  let positive = 0, quiet = 0;
  // Une télévision parle sans que les lèvres du passager bougent. `scene`
  // garde d'un tour à l'autre ce que la caméra a appris de cette personne.
  let watched = 0, still = 0, talkedAt = -Infinity, clock = 0, alien = 0, close = 0;
  // Fond déjà entendu avant cette phrase, et part ajoutée depuis son début.
  let prior = 0, added = 0, spoke = 0;
  const background = () => samples ? prior > .9 || alien > 2 : scene.foreign > .9;
  if (scene) scene.talked = scene.watched = false;
  function restart() {
    // Le passager prend la parole par-dessus la télé : oublier ce qui précède.
    const head = samples.slice(Math.max(0, offset - before.length), offset);
    samples.fill(0);
    samples.set(head, before.length - head.length);
    offset = lastVoice = before.length;
    positive = quiet = nextPreview = consecutive = added = 0;
    prior = scene.foreign;
    hesitant = false;
    hint = hintAt = undefined;
    levels.length = 0;
    onRestart?.();
  }
  function receive(block, probability) {
    let energy = 0;
    for (const x of block) energy += x * x;
    const rms = Math.sqrt(energy / block.length);
    // Le vu-mètre mesure les paquets réels, sans minuterie d’animation.
    if (level) {
      loudest = Math.max(loudest, rms);
      levelSamples += block.length;
      if (levelSamples >= .08 * rate) {
        level(loudest);
        levelSamples = loudest = 0;
      }
    }
    const barge = !samples && overlapping();
    elapsed += block.length;
    // Apprendre un fond stable sans incorporer les syllabes ni les pics.
    // Bruit mesuré sur les trames récentes, y compris quand l'ambiance monte.
    // Le niveau de la voix décroît progressivement pendant les pauses.
    const span = block.length / rate;
    if (samples) peak = Math.max(peak * Math.exp(-span / 1.25), rms);
    // Un micro à gain élevé démarre parfois en pleine ventilation.
    // Amorcer le bruit de fond, en conservant la première syllabe en mémoire.
    if (elapsed === block.length && rms > .005) floor = noise = rms;
    const threshold = barge ? Math.max(.016, noise * 2.6) :
      Math.max(confirmation ? .0011 : .0014, samples
        ? Math.max(noise * 1.52, ambient, peak * .105) : noise * 1.78);
    // Une voix faible, seule et synchrone a besoin d'un peu moins de marge
    // sur le fond. Ne jamais abaisser le seuil d'interruption ou de validation.
    const assisted = !samples && !barge && !confirmation && aligned?.();
    const neural = Number.isFinite(probability);
    const speech = neural && probability > (samples ? .36 : assisted ? .48 : .60);
    let loud = neural ? speech && rms > (barge ? .011 : .00055) :
      rms > threshold * (assisted ? .8 : 1);
    const mouth = scene?.mouth();
    let blocked = false;
    clock += span;
    if (mouth) talkedAt = clock;
    if (typeof mouth === "boolean") {
      watched += span;
      if (!mouth) still += span;
      scene.watched = watched > .3 && still > .8 * watched;
      if (loud && !barge) {
        // Nettement plus forte que la télé : une voix toute proche du micro.
        close = background() && rms > 2.2 * scene.level ? Math.min(.12, close + span) : Math.max(0, close - span / 2);
        const near = close >= .06;
        if (mouth || near) {
          if (mouth) {
            scene.shown = Math.min(3, scene.shown + span);
            spoke += span;
          } else talkedAt = clock;
          if (samples && alien > .7 && background()) restart();
          scene.talked = true;
          alien = 0;
        } else if (clock - talkedAt > .3) {
          // Niveau des voix entendues bouche fermée, suivi par ses crêtes.
          alien += span;
          added += span;
          scene.foreign = Math.min(6, scene.foreign + span);
          scene.level = scene.level ? scene.level + (rms > scene.level ? .12 : .01) *
            (Math.min(rms, 1.5 * scene.level) - scene.level) : rms;
        }
      } else if (!loud) scene.foreign *= Math.exp(-span / 9);
      // Ses lèvres se voient d'habitude (ou la voix de fond ne s'arrête jamais) :
      // une voix bouche fermée, pas plus forte que le fond, n'est pas la sienne.
      const other = !mouth && clock - talkedAt > .3 && background() && rms < 1.8 * scene.level;
      if (other && (scene.shown > .4 || scene.endless >= 2 || (samples && scene.talked))) {
        blocked = true;
        loud = false;
      }
    }
    if (!samples) {
      // Couper la borne bouche fermée demande une voix nettement plus longue.
      onset = (barge ? (mouth === false ? (scene.endless ? 1.2 : .36) : .14) : confirmation ? .05 : .07) * rate;
      let modulated = false;
      if (!neural && !barge && elapsed > .22 * rate && noise >= .002) {
        recent.push(rms);
        const length = Math.ceil((confirmation ? .12 : .20) / span);
        if (recent.length > length) recent.shift();
        if (recent.length === length) {
          const ordered = [...recent].sort((a, b) => a - b);
          const base = Math.max(.002, ordered[Math.floor(length * .2)]);
          const peaks = recent.filter(value => value > base * 1.4);
          const top = ordered[length - 1];
          // Plusieurs crêtes distinctes et un creux. Un seul choc ou un
          // saut vers un fond stable ne doit pas suffire.
          modulated = peaks.length >= (confirmation ? 3 : 4) &&
            top >= base * 1.68 && top > Math.min(...peaks) * 1.09 && rms > base * 1.22;
          if (modulated) noise = Math.min(noise, base);
        }
      } else recent.length = 0;
      if (!loud || (elapsed <= .14 * rate && (rms < .019 || floor))) {
        const alpha = elapsed <= .14 * rate ? .5 : rms < noise ? .09 :
          rms > noise * 1.18 && noise >= .002 ? .035 : .16;
        noise = Math.max(.0004, noise + alpha * (rms - noise));
        if (rms > .002 && rms < .019) floor = noise;
      }
      for (const x of block) before[offset++ % before.length] = x;
      voiced = loud ? voiced + block.length : Math.max(0, voiced - block.length);
      // Le gain de certains téléphones fait apparaître brusquement le
      // bruit du hall après un silence numérique. Observer alors 140 ms
      // en gardant toute l'attaque de la voix dans le tampon de prélecture.
      if (!neural && !confirmation && !barge && noise < .002 && rms > .004 && rms < .019) {
        levels.push(rms);
        const frames = Math.max(3, Math.round(.14 / span));
        if (levels.length < frames) return;
        // Le premier bloc peut ne contenir que quelques échantillons du fond.
        const low = Math.min(...levels.slice(1)), high = Math.max(...levels);
        levels.length = 0;
        if (high < low * 1.8) {
          noise = low;
          voiced = 0;
          return;
        }
      } else levels.length = 0;
      if (blocked || (voiced < onset && !modulated)) return;
      positive = voiced;
      peak = rms;
      if (scene) prior = scene.foreign - added;
      alien = added = 0;
      samples = new Float32Array(10 * rate);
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
    // Un choc de valise isolé ne prolonge pas la dictée. En milieu bruyant,
    // n'apprendre que les faibles niveaux, sans faire monter le seuil sur une voyelle.
    if (!loud && rms > noise && noise > .003)
      noise += Math.min(.075, span * 2.5) * (Math.min(rms, noise * 1.4) - noise);
    // Un niveau modulé par la parole a des creux et des crêtes. Sur
    // un fond régulier, remonter le seuil sans apprendre une voyelle isolée.
    const size = Math.max(6, Math.round(.52 / span));
    levels.push(rms);
    while (levels.length > size) levels.shift();
    if (levels.length === size && rms > noise * 1.2) {
      const low = Math.min(...levels), high = Math.max(...levels);
      if (low > noise && high < low * 2.15 && high > low * 1.01) {
        const mean = levels.reduce((sum, x) => sum + x, 0) / size;
        ambient = mean * 1.64;
      }
    }
    if (rms < ambient / 3) ambient *= .8;
    consecutive = loud ? consecutive + block.length : 0;
    if (loud) positive += block.length;
    if (consecutive >= .035 * rate || loud && rms >= threshold * 1.4) {
      // Un second groupe de mots après une pause laisse plus de temps à la suite.
      if (offset - consecutive - lastVoice >= .16 * rate) hesitant = true;
      lastVoice = offset;
    }
    const duration = (lastVoice - before.length + onset) / rate;
    // Whisper ignore les aperçus Auto sous 1 s de PCM, prélecture comprise.
    // Décaler le premier envoi jusqu'au premier bloc utilisable, sans attendre
    // le deuxième créneau et sans imposer cette limite à la phrase finale.
    if (partial && loud && !confirmation && (!automatic || offset >= rate) &&
        nextPreview < previews.length && duration >= previews[nextPreview]) {
      nextPreview++;
      partial(samples.subarray(0, offset));
    }
    // Raccourcir la pause seulement si le son revient durablement au fond
    // mesuré. Les trames ambiguës, les corrections et les débits lents gardent
    // leur délai. Une attaque trop courte pour être classée peut encore suivre.
    const clear = neural ? probability < .20 : rms <= Math.max(.0014, noise * 1.32);
    quiet = clear && !loud ? quiet + block.length : 0;
    const settled = !confirmation && !hesitant && !slow && quiet >= .16 * rate && positive >= .32 * rate;
    // GPT peut fournir le mot pendant sa dernière syllabe. N'élargir la
    // marge que sur une fin nette, hors hésitation ou réponse oui/non.
    const tailWindow = gated && settled && hint === "complete" ? .20 : .12;
    const freshHint = lastVoice - hintAt < tailWindow * rate ? hint : null;
    // Une détection sémantique règle la pause, jamais la durée de parole.
    // Le flux WebRTC décalé de 220 ms doit avoir livré la dernière syllabe.
    // Une salutation seule peut précéder une vraie demande après une
    // respiration. Un nouveau mot ou la reprise de la voix annule ce délai.
    // Le salut seul laisse le temps de formuler la demande, que l'indice vienne
    // de la voix temps réel ou d'un aperçu Whisper.
    const end = !confirmation && freshHint === "greeting" ? 1.44 :
      freshHint === "unfinished" ? (slow ? 1.16 : .90) :
      freshHint === "complete" && !slow && !hesitant ? (settled ? .28 : .32) :
      gated && confirmation && duration < .65 && !slow ? .34 :
      settled && positive >= .60 * rate && (neural || gated || noise > .005) ? .40 :
      gated && !neural && !slow && !hesitant ? .52 :
      slow ? .72 : neural ? (confirmation && duration < .65 ? .34 :
      positive < .60 * rate || hesitant ? .64 : .48) : confirmation && duration < .65 ? .20 :
      noise > .005 ? .50 : hesitant ? .56 : duration < .32 ? .46 :
      // Une petite pause entre le salut et la demande n'est pas une fin de tour.
      !confirmation && duration > .85 ? .40 : .32;
    // Cinq secondes de voix sans un mouvement de lèvres : c'est le fond sonore.
    if (scene?.watched && !scene.talked && offset > 5 * rate && scene.foreign > 3) {
      scene.endless++;
      receive.background = true;
      return tail();
    }
    if (offset === samples.length || (!loud && offset - lastVoice >= Math.round(end * rate)))
      return tail();
  }
  // Un aperçu calculé sur une ancienne syllabe ne doit pas couper une
  // nouvelle proposition arrivée pendant la requête HTTP.
  receive.hint = value => {
    hint = value;
    hintAt = lastVoice;
  };
  receive.lastVoice = () => lastVoice;
  receive.finish = tail;
  return receive;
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
  let worklet, turn, acquisition;
  let closed = false;

  // Peut être appelé pendant le geste d'activation sur iOS. N'ouvre aucun capteur.
  function prime() {
    if (closed) return;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      context ??= new Audio();
      prepareNoiseFilter(context);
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
    clearTimeout(old.limit);
    stopRecognizer(old);
  }
  function abort() {
    closed = true;
    pause();
    if (!device?.shared) {
      stream?.getTracks().forEach((track) => track.stop());
      context?.close().catch(() => {});
    }
    stream = null;
    context = null;
  }

  async function start({ confirmation, handsFree, focus, onDiscard, paired, slow, onSpeech, onInterim, locale, duringReply, onLevel,
                         streamText = false, language = lang, languageMode, monitor, transmit, onEvidence, gated, onFilter, onRestart } = {}) {
    if (closed) return;
    pause();
    let node, source, filter, lowpass, delay, disconnectFocus, track, watchdog, sessionReady;
    let speaking = false, sending = false, unwatch;
    const current = { controller: new AbortController(), mute };
    turn = current;
    function mute() {
      clearTimeout(watchdog);
      clearTimeout(current.limit);
      if (context) context.onstatechange = null;
      unwatch?.();
      if (track) {
        track.onended = track.onmute = null;
        if (!device?.continuous) track.enabled = false;
      }
      disconnectFocus?.();
      node?.disconnect();
      // Les derniers mots sont encore dans cette ligne : la laisser se vider.
      if (delay) setTimeout(line => line.disconnect(), SEND_DELAY * 1000 + 120, delay);
      delay = null;
      filter?.disconnect();
      lowpass?.disconnect();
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
    function finish(text, error = "noSpeech", preview, uncertain = false) {
      if (turn !== current) return;
      pause();
      if (text) result(text, preview, { uncertain });
      else fail(error);
    }
    const unavailable = () => finish("", "voiceUnavailable");
    function speechStarted() {
      if (speaking) return;
      speaking = true;
      if (!current.limit) current.limit = setTimeout(() => current.finish(), LISTEN_MS);
      onSpeech?.();
      // Préparer la session avant le premier aperçu. En cas d’échec,
      // retenter une fois à la fin de la prise de parole.
      if (turn === current) sessionReady = session().catch(() => null);
    }

    try {
      // Un moteur local monolingue biaiserait la première phrase.
      const localEngine = languageMode !== "auto" && !monitor && !focus && onInterim && installedRecognizer(locale);
      const mode = languageMode ? "&language_mode=" + languageMode : "";
      const resumed = prime();
      if (!resumed) return unavailable();
      if (!stream || stream.getAudioTracks()[0]?.readyState !== "live") {
        if (device?.shared) return unavailable();
        progress("micPermission");
        acquisition ??= Promise.resolve(navigator.mediaDevices.getUserMedia({ audio: captureOptions(paired), video: false }))
          .finally(() => { acquisition = null; });
        const media = await acquisition;
        if (turn !== current) {
          if (!turn) media.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = media;
      }
      track = stream.getAudioTracks()[0];
      track.onended = unavailable;
      watchdog = setTimeout(unavailable, 9000);
      if (!device?.continuous) track.enabled = false;
      const [running, loaded, stereo] = await Promise.all([resumed, worklet, loadPair(context, stream, paired)]);
      if (turn !== current) return;
      if (!running || track.readyState !== "live") return unavailable();
      const rate = context.sampleRate;
      if (rate < 16000) return unavailable();
      const filterReady = loaded && prepareNoiseFilter(context);
      const module = filterReady && await Promise.race([filterReady, new Promise(done => setTimeout(done, 300))]);
      if (turn !== current) return;
      // Une nouvelle syllabe invalide un ancien extrait, y compris pendant
      // le trajet réseau de la requête de prévisualisation.
      function marker() {
        const end = detect.lastVoice();
        return () => turn === current && detect.lastVoice() - end < rate * .12;
      }
      let previous = "";
      async function interim(samples) {
        if (!streamText || !onInterim || current.recognizer || current.partial || sending) return;
        if (typeof streamText === "function" && !streamText()) return;
        const pending = new AbortController();
        const fresh = marker();
        current.partial = pending;
        try {
          const id = await sessionReady;
          if (!id || pending.signal.aborted) return;
          const data = pcm16(samples, rate);
          const out = await api("transcribe?lang=" + language + "&partial=1" + mode, data, id, pending.signal);
          if (pending.signal.aborted || turn !== current || sending) return;
          const words = out.text?.trim().toLowerCase().replace(/[.?!؟،,]+$/u, "");
          const repeated = !!words && words === previous;
          previous = words;
          // Un extrait PCM ne contient pas la fin d'une éventuelle correction.
          // Il peut accélérer la clôture, jamais valider la destination à lui seul.
          if (words) onInterim(out.text, { current: fresh, repeated, secondary: true });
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
      }, () => overlap, interim, onLevel, () => !focus?.active() && focus?.aligned(), gated, languageMode === "auto",
      focus?.scene, () => {
        current.partial?.abort();
        previous = "";
        clearTimeout(current.limit);
        current.limit = setTimeout(() => current.finish(), LISTEN_MS);
        onRestart?.();
      });
      current.hint = detect.hint;
      current.marker = marker;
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
          const path = "transcribe?lang=" + language + (confirmation ? "" : "&preview=1") + mode;
          const out = await api(path, data, id, current.controller.signal);
          // En passant du direct à Whisper en pleine phrase, aucun accord
          // implicite. L'autre décodeur a pu perdre un mot ou une négation.
          finish(out.text?.trim(), "noSpeech", out.preview, !!out.uncertain || !!gated);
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
            const score = match[0].confidence;
            if (match.isFinal) finish(text, "noSpeech", undefined, score > 0 && score < .55);
            else onInterim(text, { current: marker() });
          };
          current.recognizer = engine;
          engine.start(track);
        } catch {
          nativeFailed();
        }
      }
      function receive(input, probability) {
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
            if (!monitor && !device?.shared && !handsFree) current.limit = setTimeout(() => current.finish(), LISTEN_MS);
            // Le moteur natif écoute la piste brute et contournerait le filtre.
            if (localEngine && !Number.isFinite(probability)) localEngine.then(local);
          } else if (track.getSettings?.().echoCancellation === false) return;
        }
        const neural = Number.isFinite(probability);
        if (current.neural !== neural) {
          current.neural = neural;
          onFilter?.(neural);
        }
        onEvidence?.(probability);
        const samples = detect(input, probability);
        if (samples && detect.background) {
          current.partial?.abort();
          onDiscard?.();
          finish("", "background");
        } else if (samples) submit(samples);
      }
      current.finish = () => submit(detect.finish());
      function submit(samples) {
        if (turn !== current || send || sending) return;
        if (!samples) return finish("");
        // Télévision repérée, bouche immobile : rien ne quitte le terminal.
        if (focus?.unseen?.() && focus.scene.endless) {
          onDiscard?.();
          return finish("", "background");
        }
        current.partial?.abort();
        send = () => transcribe(samples);
        mute();
        if (monitor) return monitor(send);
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

      source = frontInput(context, stream, stereo);
      if (loaded) {
        try {
          node = new AudioWorkletNode(context, "rihla-voice", {
            outputChannelCount: [1], processorOptions: { module, transmit: !!transmit },
          });
        } catch {
          // Certains WebKit ne permettent pas de cloner un WebAssembly.Module.
          node = new AudioWorkletNode(context, "rihla-voice", {
            outputChannelCount: [1], processorOptions: { transmit: !!transmit },
          });
        }
        node.port.onmessage = ({data}) => receive(data.samples || data, data.voice);
      } else {
        node = context.createScriptProcessor(1024, 1, 1);
        node.onaudioprocess = (event) => {
          const samples = event.inputBuffer.getChannelData(0);
          if (transmit) event.outputBuffer.getChannelData(0).set(samples);
          receive(samples);
        };
      }
      track.enabled = true;
      // Personne à moins d'un mètre : couper la piste elle-même, pas
      // seulement l'envoi. Elle se rouvre dès qu'un visage revient.
      unwatch = focus?.subscribe(() => {
        if (turn === current && track.enabled !== focus.present()) track.enabled = focus.present();
      });
      // Atténuer les vibrations continues et le souffle de ventilation.
      filter = context.createBiquadFilter?.();
      if (filter) {
        filter.type = "highpass";
        filter.frequency.value = 125;
        lowpass = context.createBiquadFilter();
        lowpass.type = "lowpass";
        lowpass.frequency.value = 7200;
        source.connect(filter).connect(lowpass);
      }
      disconnectFocus = connectFocus(context, lowpass || source, node, focus);
      if (gated && transmit) {
        // Le micro brut reste sur l’appareil. Le léger décalage garde l’attaque
        // des mots même quand la voix n’est confirmée qu’après plusieurs trames.
        delay = context.createDelay(.3);
        delay.delayTime.value = SEND_DELAY;
        node.connect(delay).connect(transmit);
      } else node.connect(transmit || context.destination);
    } catch {
      unavailable();
    }
  }
  return { prime, start, pause, abort, hint: value => turn?.hint?.(value),
    marker: () => turn?.marker?.(), finish: () => turn?.finish?.() };
}
