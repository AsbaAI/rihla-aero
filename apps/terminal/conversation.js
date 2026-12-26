// Une question n'engage aucun trajet avant validation. Les mots du passager
// ne sont jamais lus à voix haute : le libellé vient du catalogue de la borne.
import { realtime } from "./realtime.js";
import { LISTEN_MS, microphone } from "./microphone.js";
import { label } from "./labels.js";

const names = {
  toilet: "voiceToilet", coffee: "voiceCoffee", coffee_flight: "voiceCoffee",
  information: "voiceHelp", pharmacy: "voicePharmacy", rail: "voiceTrain",
  baggage: "voiceBags", baggage_claim: "voiceBags", transfer: "voiceTransfer",
  checkin: "voiceCheckin", zone_one: "voiceCheckin", transport: "voiceTransport",
  shop_flight: "shopStop", stay_flight: "stay", step_free: "voiceSteps",
  step_free_route: "voiceSteps", repeat_route: "voiceRepeat", match: "voiceMatch",
  scan_ticket: "voiceScan", timing: "voiceTiming", next_flight: "voiceNext",
};

export function shortRequest(answer, state) {
  const { intent, poi, lang, flight_code: code } = answer;
  const t = (key) => label(key, lang);
  if (answer.assist || ["welcome", "guardrails"].includes(answer.agent) || answer.choices?.length) return "";
  if (intent === "prayer") return t("voicePrayer");
  if (answer.service_label) return answer.service_label;
  if (intent === "identified" && code) return t("voiceFlight") + " " + code;
  if (intent === "status" && code) return t("voiceStatusFlight") + " " + code;
  if (intent === "gate_only" && poi?.startsWith("gate.")) return t("gate") + " " + poi.slice(5);
  if (Object.hasOwn(names, intent)) return t(names[intent]);
  return state?.pois?.find((item) => item.id === poi)?.[lang] || "";
}

export function spokenDecision(text) {
  const words = text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  if (/^(?:euh |ah |ben |bah )?(?:non|non non|non merci|non c est pas (?:ca|cela)|oui enfin non|oui en fait non|attends?|attendez|pas vraiment|pas du tout|pas exactement|ce n est pas (?:ca|cela)|je me suis trompe[e]?|recommence[rz]?|autre chose|je veux reformuler|nope|not quite|no es eso|ماشي هكا|لا لا)$/u.test(words)) return "no";
  if (/^(?:euh |ah |ben |bah )?(?:ouais|oui merci merci|oui c est exactement ca|oui c est bien cela|oui allez y|oui vas y|oui je confirme|c est bon|absolument|tout juste|yes exactly|yep|si correcto|ايوا)$/u.test(words)) return "yes";
  if (/^(?:oui(?: oui)?(?: c est (?:bien|bon|(?:bien )?(?:ca|cela))| parfait| merci| tout a fait| s il vous plait)?|c est (?:bien )?ca|exact(?:ement)?|d accord|ok(?:ay)?|bien sur|tout a fait|confirme[r]?|vas y|allez y|yes(?: please| that s right)?|that s right|correct|confirm|si(?: por favor)?|claro|vale|واخا|اه|ايه|نعم|اجل|صحيح|ايوه|طبعا|تمام)$/u.test(words)) return "yes";
  if (/^(?:non(?: non)?(?: merci| pas ca| c est pas ca| ce n est pas ca| pas du tout)?|pas (?:du tout|ca)|annule[r]?|no(?: thanks| gracias)?|cancel|لا(?: شكرا)?|ماشي هادشي|ماشي هدا|الغاء)$/u.test(words)) return "no";
  if (/^(?:stop|arrete[rz]?|terminer|fin de (?:la )?conversation|stop listening|parar|توقف|حبس)$/u.test(words)) return "stop";
  return "other";
}

const $ = (id) => document.getElementById(id);
// La fin doit désigner une seule demande. Le routeur vérifie ensuite le
// catalogue, la langue et le contexte avant toute reformulation.
const endings = {
  toilet: /(?:^| )(?:toilettes?|toiletes?|etoilettes?|sanitaires|w ?c|petit coin|toilets?|rest ?rooms?|washrooms?|bathrooms?|aseos?|banos?|الطواليط|التواليت|تواليت|الحمام|المرحاض|المراحيض|دورات المياه)$/u,
  prayer: /(?:^| )(?:prieres?|prier|mosquee|prayer room|pray|mosque|oracion|rezar|mezquita|المصلي|المصلى|المسجد|الصلاة|نصلي)$/u,
  pharmacy: /(?:^| )(?:pharmacie|pharmacy|farmacia|الصيدلية|الفرماسيان)$/u,
  coffee: /(?:^| )(?:cafe|coffee|cafeteria|espresso|restaurant|قهوة|القهوة|المقهى)$/u,
  rail: /(?:^| )(?:gare|train|railway station|estacion de tren|القطار|التران)$/u,
  checkin: /(?:^| )(?:enregistrement|m enregistrer|check ?in|bag drop|facturacion|facturar|التسجيل|نسجل)$/u,
  baggage: /(?:^| )(?:bagages?|valises?|bagages? perdus?|baggage|luggage|bags?|equipaje|maletas?|الامتعة|الباكاج)$/u,
  baggage_claim: /(?:^| )(?:bagages?|valises?|baggage claim|baggage|luggage|bags?|equipaje|maletas?|الامتعة)$/u,
  transfer: /(?:^| )(?:correspondances?|escale|transit|transfer|connection|conexion|escala|ترانزيت)$/u,
  transport: /(?:^| )(?:taxis?|bus|navettes?|shuttle|parking|autobus|lanzadera|الطاكسي|الطوبيسات)$/u,
  information: /(?:^| )(?:renseignements?|informations?|accueil|help desk|informacion|الاستعلامات|الاستقبال)$/u,
  identified: /(?:^| )[a-z]{2} ?[0-9]{2,4}$/,
  gate_only: /(?:^| )(?:porte|gate|puerta|بوابة) [a-z] ?[0-9]{2}$/,
};
function requestEnding(text) {
  const phrase = text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  if (!phrase || phrase.length > 105) return "";
  // Ne pas confondre « Où puis-je… » et « … ou la pharmacie ».
  const request = phrase.replace(/^(?:(?:bonjour|excusez moi|svp) )?(?:ou |comment )?(?:puis je )?/u, "");
  if (/(?:^| )(?:pas|non|sauf|sans|plutot|no|not|without|ni|mais|et|ou|puis|ensuite|avant|apres|and|or|then|but|pero|sin|y|o|لا|ماشي|ثم|او)(?: |$)/u.test(request)) return "";
  return phrase.replace(/(?: (?:svp|s il (?:vous|te) plait|merci|please|thanks|por favor|gracias|من فضلك|عفاك))+$/u, "");
}
function matchesEnding(end) {
  return !!end && Object.values(endings).some(pattern => pattern.test(end));
}
export function completeRequest(text, answer) {
  const end = requestEnding(text);
  if (!end || answer.assist || answer.choices?.length || answer.departure_options?.length ||
      answer.accessible || answer.service_label || !Object.hasOwn(endings, answer.intent) ||
      !endings[answer.intent].test(end)) return false;
  if (answer.intent === "identified")
    return !!answer.flight_code && end.replaceAll(" ", "").endsWith(answer.flight_code.toLowerCase());
  if (answer.intent === "gate_only")
    return !!answer.poi?.startsWith("gate.") && end.replaceAll(" ", "").endsWith(answer.poi.slice(5).toLowerCase());
  return !!answer.poi || ["baggage", "baggage_claim", "transfer", "transport"].includes(answer.intent);
}

export function isNoise(text) {
  const clean = text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  return !clean || /^(?:ruido(?: de fondo)?|música|silencio|inaudible|aplausos|موسيقى|ضوضاء|ضجيج|صمت|غير مسموع|crowd noise|airport noise|unintelligible|bruit de fond|bruit de foule|annonce sonore)$/u.test(clean) ||
    /^(?:bruits?(?: ambiants?)?|brouhaha|musique|applaudissements|silence|inaudible|music|noise|background noise|murmures?|sous titres?)$/u.test(clean) ||
    clean.split(" ").every(word => /^(?:euh+|hum+|hmm+|heu+|uh+|mhm|bruits?|ambiants?|noise|music|musique|background|applaudissements|silence)$/u.test(word)) ||
    /^(?:merci d['’]avoir (?:regardé|visionné) (?:cette|la) vidéo|thanks for watching|sous-titres (?:réalisés|par)|amara\.org)/iu.test(text);
}

const WAIT = 3000;
// Laisser passer le dernier paquet AudioWorklet avant de conclure au silence.
const DRAIN = 120;

export function createConversation({
  session, lang, locale, slow, ready, speaking, say, silence, capture, preview, execute,
  interrupt, onRequest, onEnd, interact, continuous, handsFree, focus, paired, windowState, initialDevice, voiceUI, allowRealtime = !handsFree,
}) {
  const t = (key) => label(key, lang());
  const persistent = handsFree || !!initialDevice?.shared;
  let input, clock, pending, stopped = false, phase = "idle";
  let checking = false, response, awaiting = false, correcting = false;
  let limit, partialTimer, candidate, partialVersion = 0, turnID = 0;
  let failure, quiet = 0, silentInput = false;
  let lastPacket = 0, resumeTimer;
  const protectedTurn = () => phase === "guiding" || phase === "held";
  // Un bloc de zéros délivré par iOS n'est pas une phrase incomprise.
  function level(rms) {
    lastPacket = performance.now();
    const mic = $("mic");
    const gain = Math.max(0, Math.min(1, (Math.log10(Math.max(.0001, rms)) + 4) / 2.8));
    mic.style.setProperty("--mic-level", gain.toFixed(2));
    if (phase !== "listening" || pending || failure || handsFree) return;
    quiet = rms < .00004 ? quiet + 1 : 0;
    if (quiet >= 36 && !silentInput) {
      silentInput = true;
      status(t("micSilent"), true);
    } else if (quiet === 0 && silentInput) {
      silentInput = false;
      status(t(persistent ? "micReady" : "listening"));
    }
  }
  function invalidate() {
    partialVersion++;
    clearTimeout(partialTimer);
    candidate?.abort();
    candidate = null;
  }
  function clearTurn() {
    clearTimeout(resumeTimer);
    turnID++;
    invalidate();
    clearTimeout(limit);
    limit = null;
    quiet = 0;
    lastPacket = 0;
    silentInput = false;
    $("mic").style.removeProperty("--mic-level");
  }
  function standby() {
    clearTimeout(limit);
    limit = null;
    correcting = false;
    input?.standby?.();
    if (!silentInput && !failure) status(t("micReady"));
  }
  function armLimit() {
    if (limit || stopped) return;
    const id = turnID;
    limit = setTimeout(() => {
      if (stopped || id !== turnID) return;
      if (phase === "listening") return persistent ? standby() : fail("noSpeech");
      input.finish();
    }, LISTEN_MS);
  }
  const cancel = new AbortController();
  const card = $("checkRequest");
  function status(text, warning = false) {
    $("voiceStatus").hidden = !text;
    $("voiceStatus").textContent = text || "";
    $("voiceStatus").classList.toggle("warning", warning);
  }
  function disarm() {
    clearTimeout(clock);
    $("voiceClock").hidden = true;
    $("checkHint").textContent = "";
  }
  function hideCard() {
    disarm();
    pending = null;
    card.hidden = true;
    $("intentTitle").textContent = "";
  }
  function pause() {
    clearTurn();
    input?.pause();
    capture(false);
    disarm();
  }
  const unsubscribe = focus?.subscribe(() => {
    // Même une présence latérale brève pendant les trois secondes rend
    // la validation silencieuse incertaine. Demander un choix explicite.
    if (pending && focus.active() && !$("voiceClock").hidden) {
      disarm();
      $("checkHint").textContent = t("repeatConfirm");
    }
  });
  function stop(reason) {
    if (stopped) return;
    stopped = true;
    unsubscribe?.();
    clearTurn();
    cancel.abort();
    response?.abort();
    input?.abort();
    hideCard();
    capture(false);
    status("");
    delete $("mic").dataset.phase;
    delete $("mic").dataset.conversation;
    $("voiceChoices").replaceChildren();
    $("voiceChoices").hidden = true;
    onEnd(reason);
  }
  function active() {
    if (!stopped && !ready()) stop();
    return !stopped;
  }
  function setPhase(next) {
    phase = next;
    $("mic").dataset.phase = next;
  }
  function fail(key) {
    if (stopped || protectedTurn()) return;
    if (pending && (key === "noSpeech" || key === "voiceBusy")) return correct();
    if (persistent && ["noSpeech", "voiceBusy", "offline"].includes(key) && active()) {
      pause();
      correcting = false;
      checking = false;
      failure = key;
      if (key === "noSpeech") voiceUI.transcript();
      status(t(key), true);
      listen();
      return;
    }
    stop(key);
    status(t(key || "voiceUnavailable"), true);
  }
  function onVoice() {
    if (stopped || protectedTurn()) return;
    disarm();
    if (phase !== "hearing") {
      if (persistent && !correcting) {
        clearTimeout(limit);
        limit = null;
      }
      armLimit();
      failure = null;
      if (!pending) voiceUI.transcript();
      status(t("hearing"));
      response?.abort();
      awaiting = false;
      if (phase === "reply" || speaking()) silence();
      interrupt();
      setPhase("hearing");
      capture(true, "listening");
    }
    interact();
  }
  function progress(key) {
    if (stopped || protectedTurn() || (key === "micPermission" && phase === "reply")) return;
    if (key === "listening") {
      if (phase === "hearing" || phase === "transcribing") return;
      disarm();
      setPhase("listening");
      armLimit();
      if (pending && (pending.alternative || focus?.active())) $("checkHint").textContent = t("repeatConfirm");
      if (pending && !pending.alternative && !focus?.active()) {
        $("checkHint").textContent = t("checkSilence");
        $("voiceClock").hidden = false;
        const activeTurn = turnID;
        clock = setTimeout(() => {
          if (activeTurn !== turnID || !pending || phase !== "listening" || stopped) return;
          // Un navigateur suspendu ou une piste gelée ne prouvent pas le silence.
          // Une confirmation tactile reste possible sans exécuter le mauvais trajet.
          if (focus?.active() || document.hidden || !lastPacket || performance.now() - lastPacket > 550) {
            disarm();
            $("checkHint").textContent = t("repeatConfirm");
            return;
          }
          decide(true);
        }, WAIT + DRAIN);
      }
    } else if (key === "transcribing") {
      clearTimeout(limit);
      limit = null;
      $("mic").style.removeProperty("--mic-level");
      disarm();
      setPhase("transcribing");
    }
    capture(true, key);
    if (key !== "listening") return status(t(key));
    if (failure) return status(t(failure), true);
    status(t(correcting ? "listenAgain" : persistent ? "micReady" : "listening"));
  }
  function device() {
    if (!input) {
      const local = (device, events = {}) => microphone(session, lang(), events.progress || progress,
        result, events.fail || fail, { ...device, continuous });
      input = allowRealtime && continuous && windowState()?.realtime && window.RTCPeerConnection
        ? realtime(session, initialDevice, local, progress, result, { ...voiceUI, focus, paired }, fail)
        : local(initialDevice);
      initialDevice = null;
    }
    return input;
  }
  // La vérification et le délai de stabilité se chevauchent. Un nouvel
  // énoncé, le résultat final ou l'arrêt invalident les deux ensemble.
  function interim(text, { current = () => true, repeated = false, secondary = false } = {}) {
    invalidate();
    if (isNoise(text)) return;
    if (phase !== "transcribing") onVoice();
    const version = partialVersion;
    const valid = () => !stopped && version === partialVersion &&
      (phase === "hearing" || phase === "transcribing") && (current() || repeated);
    if (pending) {
      // Un « oui » provisoire peut devenir « oui, enfin non ». Demander
      // la transcription finale plus tôt, sans valider sur le fragment.
      const replacement = requestEnding(text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, ""));
      if (spokenDecision(text) !== "other" || matchesEnding(replacement)) {
        partialTimer = setTimeout(() => {
          if (valid() && phase === "hearing" && active()) input.finish();
        }, slow() ? 720 : 420);
      }
      return;
    }
    voiceUI.transcript(text, true);
    if (!matchesEnding(requestEnding(text)) || !valid()) return;
    const since = performance.now();
    partialTimer = setTimeout(async () => {
      if (!valid()) return;
      const request = candidate = new AbortController();
      try {
        const answer = await preview(text, request.signal);
        if (!valid() || !completeRequest(text, answer)) return;
        const stable = correcting ? 720 : slow() ? 540 : phase === "transcribing" ? 110 : 180;
        const propose = () => {
          if (!valid() || !active()) return;
          // En cas de bruit continu, deux aperçus identiques permettent de
          // clore la capture. Analyser toute la fin plutôt que tronquer un mot.
          // Le moteur principal conserve la priorité sur le moniteur local.
          if (secondary || repeated) {
            if (phase === "hearing") input.finish();
            return;
          }
          result(text, answer);
        };
        partialTimer = setTimeout(propose, Math.max(0, stable - (performance.now() - since)));
      } catch { /* Le résultat final garde la priorité en cas d’échec réseau. */ }
    }, 40);
  }
  function listen(duringReply) {
    if (phase === "guiding" || !active()) return;
    if (!duringReply) {
      setPhase("starting");
      capture(true);
    }
    clearTurn();
    const id = turnID;
    try {
      device().start({
        confirmation: !!pending, handsFree, focus, paired, duringReply, streamText: !pending,
        onLevel: rms => { if (!stopped && id === turnID) level(rms); },
        languageMode: voiceUI.language?.() || pending ? "fixed" : "auto",
        slow: slow() || correcting, language: lang(), locale: locale(), onSpeech: () => {
          if (id !== turnID) return;
          invalidate();
          onVoice();
        },
        onInterim: (text, options) => {
          if (!stopped && id === turnID && text) interim(text, options);
        },
      });
    } catch {
      fail("voiceUnavailable");
    }
  }
  function afterReply(maxDuration = 14500) {
    if (protectedTurn() || !active()) return;
    setPhase("reply");
    // La piste est réutilisée. Pendant la réponse, un signal vocal soutenu
    // prend la parole. Le compte à rebours ne commence qu'après la voix.
    const until = performance.now() + (pending ? 5500 : maxDuration);
    let tail;
    listen(() => {
      const now = performance.now();
      if ((speaking() || awaiting) && now < until) return true;
      if (speaking()) silence();
      tail ??= now + 60;
      return now < tail;
    });
  }
  function correct() {
    if (!active()) return;
    pause();
    hideCard();
    silence();
    correcting = true;
    status(t("correctVoice"));
    say(t("correctVoice"));
    afterReply();
  }
  async function accept(question, freeText = false, expected) {
    if (!active()) return;
    status("");
    setPhase("answer");
    const current = response = new AbortController();
    let started = false;
    // Autoriser une correction pendant le temps de réflexion de la discussion.
    if (continuous && windowState()?.cloud_chat && freeText) {
      started = awaiting = true;
      status(t("waiting"));
      afterReply();
    }
    await execute(question, current.signal, () => {
      if (protectedTurn() || !continuous || !active() || current.signal.aborted) return;
      status(t("speakingNow"));
      if (!started) {
        started = awaiting = true;
        afterReply();
      }
    }, expected);
    if (protectedTurn() || !active() || current.signal.aborted) return;
    awaiting = false;
    if (started) {
      if (speaking()) status(t("speakingNow"));
      return;
    }
    if (!continuous) return stop();
    if (speaking()) status(t("speakingNow"));
    afterReply();
  }
  function decide(yes) {
    if (!active() || !pending) return;
    if (!yes) return correct();
    const { question, expected } = pending;
    pause();
    hideCard();
    silence();
    interact();
    return accept(question, false, expected);
  }
  async function result(text, included) {
    if (protectedTurn() || !active()) return;
    pause();
    interact();
    correcting = false;
    failure = null;
    text = text.trim();
    if (isNoise(text)) return fail("noSpeech");
    const decision = spokenDecision(text);
    if (decision === "stop") { silence(); return stop("stop"); }
    if (!pending || decision === "other") voiceUI.transcript(text);
    const refusal = /^(?:non|no|لا)(?:[\s,.،!]|$)/iu.test(text);
    if (pending) {
      if (decision !== "other") return decide(decision === "yes");
      // « Non, la salle de prière » remplace la proposition, sans accepter la première.
      text = text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, "").trim();
      if (!text) return correct();
    }
    const wasCorrection = !!pending;
    const previousTitle = $("intentTitle").textContent;
    hideCard();
    interrupt();
    setPhase("checking");
    status(t("waiting"));
    checking = true;
    const id = turnID;
    try {
      const answer = await preview(text, cancel.signal, wasCorrection ? null : included);
      if (id !== turnID || !active()) return;
      checking = false;
      // Ne retenir la langue que sur une transcription acceptée, jamais
      // sur un fragment de préécoute périmé ou sur un oui/non.
      const intro = voiceUI.recognized?.(answer, text);
      if (answer.intent === "rephrase") return correct();
      if (wasCorrection && !answer.assist && (answer.intent === "blocked" ||
          (answer.intent === "chat" && (refusal || /^(?:pas|non|euh|c.est pas|je (?:ne )?veux pas|no |لا)/iu.test(text)))))
        return correct();
      const title = shortRequest(answer, windowState());
      // Aide immédiate, questions imprécises, refus et salutations n'attendent pas un oui.
      if (!title) return accept(text, answer.agent === "welcome" && answer.intent !== "goodbye");
      onRequest?.();
      // Un autre lieu ne peut pas être accepté par le seul silence.
      const alternative = answer.intent === "pharmacy" && answer.poi === "poi.help";
      pending = { question: text, expected: answer, alternative };
      const prompt = alternative ? answer.message : (answer.lang === "es" ? "¿" : "") + title +
        (["ar", "ma"].includes(answer.lang) ? "؟" : answer.lang === "fr" ? " ?" : "?");
      if (wasCorrection && previousTitle === prompt && (refusal || /^(?:pas |je (?:ne )?veux pas)/iu.test(text)))
        return correct();
      status("");
      $("intentTitle").textContent = prompt;
      $("checkHint").textContent = t("repeatConfirm");
      card.hidden = false;
      say(intro ? intro + " " + prompt : prompt, answer.lang);
      afterReply();
    } catch (error) {
      if (id === turnID && !stopped) fail(error.status === 410 ? "expired" : "offline");
    }
  }
  function start(greet, message, duringReply) {
    $("mic").dataset.conversation = "";
    if (duringReply) return afterReply();
    if (greet) {
      device();
      status(message || t("greet"));
      greet();
      afterReply(8000);
    } else listen();
  }
  // Pendant une présentation, suspendre les DEUX entrées (locale et
  // WebRTC) sans fermer la session, ni toucher au son de la borne.
  function protect() {
    if (stopped) return;
    clearTimeout(resumeTimer);
    if (phase === "guiding") return;
    setPhase("guiding");
    pause();
    hideCard();
    awaiting = checking = correcting = false;
    failure = null;
    status(t("guideQuiet"));
  }
  function release() {
    if (stopped || phase !== "guiding") return;
    clearTimeout(resumeTimer);
    const deadline = performance.now() + 16000;
    // Les derniers paquets peuvent encore sortir du haut-parleur après
    // la dernière image. Une voix bloquée ne doit pas condamner le micro.
    function check() {
      if (stopped || phase !== "guiding") return;
      if (speaking() && performance.now() < deadline) {
        resumeTimer = setTimeout(check, 100);
        return;
      }
      if (speaking()) silence();
      if (!continuous) return stop();
      setPhase("held");
      resume();
    }
    resumeTimer = setTimeout(check, 180);
  }
  // Annoncer un virage entre deux questions, sans couper une dictée en cours.
  function guide(announce) {
    if (stopped || !["listening", "guiding"].includes(phase) || pending || checking || correcting || speaking()) return false;
    const standalone = phase === "listening";
    if (standalone) protect();
    announce();
    if (standalone) release();
    return true;
  }
  // Une sélection tactile suspend la transmission mais conserve la voix WebRTC.
  // Ne jamais mettre en attente une confirmation ou une phrase inachevée.
  function hold(changingLanguage = false) {
    if (phase === "held") return true;
    if (!["listening", "reply", "answer", "guiding"].includes(phase) || checking || awaiting || stopped) return false;
    if (changingLanguage) {
      // Invalider l'ancienne proposition sans recréer la connexion audio.
      hideCard();
      correcting = false;
    } else if (pending || correcting) return false;
    silence();
    pause();
    status("");
    setPhase("held");
    return true;
  }
  function resume() {
    if (phase !== "held" || !active()) return;
    setPhase("starting");
    if (speaking()) afterReply();
    else listen();
  }
  function farewell(text, done) {
    const release = input?.farewell?.(text, done);
    if (release) input = null;
    return release;
  }
  return { stop, start, decide, guide, hold, resume, protect, release, farewell, held: () => phase === "held",
    speak: (text, fallback) => input?.speak?.(text, fallback),
    speaking: () => input?.speaking?.(),
    cancelSpeech: () => input?.cancelSpeech?.(),
    prime: () => device().prime(), busy: () => checking || !!pending || phase === "answer" };
}
