// Une question n'engage aucun trajet avant validation. Les mots du passager
// ne sont jamais lus à voix haute : le libellé vient du catalogue de la borne.
import { realtime } from "./realtime.js";
import { microphone } from "./microphone.js";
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
  if (/^(?:oui(?: oui)?(?: c est (?:bien|bon|(?:bien )?(?:ca|cela))| parfait| merci| tout a fait| s il vous plait)?|c est (?:bien )?ca|exact(?:ement)?|d accord|ok(?:ay)?|bien sur|tout a fait|confirme[r]?|vas y|allez y|yes(?: please| that s right)?|that s right|correct|confirm|si(?: por favor)?|claro|vale|واخا|اه|ايه|نعم|اجل|صحيح|ايوه|طبعا|تمام)$/u.test(words)) return "yes";
  if (/^(?:non(?: non)?(?: merci| pas ca| c est pas ca| ce n est pas ca| pas du tout)?|pas (?:du tout|ca)|annule[r]?|no(?: thanks| gracias)?|cancel|لا(?: شكرا)?|ماشي هادشي|ماشي هدا|الغاء)$/u.test(words)) return "no";
  if (/^(?:stop|arrete[rz]?|terminer|fin de (?:la )?conversation|stop listening|parar|توقف|حبس)$/u.test(words)) return "stop";
  return "other";
}

const $ = (id) => document.getElementById(id);
const WAIT = 3000;
// Laisser passer le dernier paquet AudioWorklet avant de conclure au silence.
const DRAIN = 120;

export function createConversation({
  session, lang, locale, slow, ready, speaking, say, silence, capture, preview, execute,
  interrupt, onEnd, interact, continuous, handsFree, windowState, initialDevice, voiceUI,
}) {
  const t = (key) => label(key, lang());
  let input, clock, pending, stopped = false, phase = "idle";
  let attempt = 0, checking = false, response, awaiting = false;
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
    input?.pause();
    capture(false);
    disarm();
  }
  function stop(reason) {
    if (stopped) return;
    stopped = true;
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
    if (stopped) return;
    if (pending && (key === "noSpeech" || key === "voiceBusy")) return correct();
    if ((key === "noSpeech" && continuous) || (key === "voiceBusy" && continuous && attempt++ < 2)) {
      pause();
      status(t(key), true);
      return afterReply();
    }
    stop(key);
    status(t(key || "voiceUnavailable"), true);
  }
  function onVoice() {
    if (stopped) return;
    disarm();
    if (phase !== "hearing") {
      response?.abort();
      awaiting = false;
      if (phase === "reply" || speaking()) silence();
      interrupt();
      capture(true, "listening");
    }
    interact();
    setPhase("hearing");
  }
  function progress(key) {
    if (stopped || (key === "micPermission" && phase === "reply")) return;
    if (key === "listening") {
      setPhase("listening");
      if (pending) {
        $("checkHint").textContent = t("checkSilence");
        $("voiceClock").hidden = false;
        clock = setTimeout(() => decide(true), WAIT + DRAIN);
      }
    } else if (key === "transcribing") {
      disarm();
      setPhase("transcribing");
    }
    capture(true, key);
    status(t(key));
  }
  function device() {
    if (!input) {
      const local = device => microphone(session, lang(), progress, result, fail, { ...device, continuous });
      input = !handsFree && continuous && windowState()?.realtime && window.RTCPeerConnection
        ? realtime(session, initialDevice, local, progress, result, voiceUI)
        : local(initialDevice);
      initialDevice = null;
    }
    return input;
  }
  function listen(duringReply) {
    if (!active()) return;
    if (!duringReply) {
      setPhase("starting");
      capture(true);
    }
    try {
      device().start({
        confirmation: !!pending, handsFree, duringReply, streamText: true,
        slow: slow(), language: lang(), locale: locale(), onSpeech: onVoice,
        onInterim: (text) => {
          if (stopped || !text) return;
          onVoice();
          status(text);
        },
      });
    } catch {
      fail("voiceUnavailable");
    }
  }
  function afterReply(maxDuration = 24000) {
    if (!active()) return;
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
    status(t("correctVoice"));
    say(t("correctVoice"));
    afterReply();
  }
  async function accept(question, freeText = false) {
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
      if (!continuous || !active() || current.signal.aborted) return;
      status(t("speakingNow"));
      if (!started) {
        started = awaiting = true;
        afterReply();
      }
    });
    if (!active() || current.signal.aborted) return;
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
    const { question } = pending;
    pause();
    hideCard();
    silence();
    interact();
    return accept(question);
  }
  async function result(text, included) {
    if (!active()) return;
    pause();
    interact();
    attempt = 0;
    text = text.trim();
    const decision = spokenDecision(text);
    if (decision === "stop") { silence(); return stop("stop"); }
    if (pending) {
      if (decision !== "other") return decide(decision === "yes");
      // « Non, la salle de prière » remplace la proposition, sans accepter la première.
      text = text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, "").trim();
      if (!text) return correct();
    }
    const wasCorrection = !!pending;
    hideCard();
    interrupt();
    setPhase("checking");
    status(t("waiting"));
    checking = true;
    try {
      const answer = await preview(text, cancel.signal, wasCorrection ? null : included);
      if (!active()) return;
      checking = false;
      if (wasCorrection && answer.intent === "blocked") return correct();
      if (answer.agent === "welcome" && !answer.assist && !answer.choices?.length &&
          answer.intent !== "goodbye" && input?.speak?.()) {
        status(t("speakingNow"));
        afterReply();
        return;
      }
      const title = shortRequest(answer, windowState());
      // Aide immédiate, questions imprécises, refus et salutations n'attendent pas un oui.
      if (!title) return accept(text, answer.agent === "welcome" && answer.intent !== "goodbye");
      pending = { question: text };
      const prompt = title + (["ar", "ma"].includes(answer.lang) ? "؟" : " ?");
      status("");
      $("intentTitle").textContent = prompt;
      $("checkHint").textContent = t("repeatConfirm");
      card.hidden = false;
      say(prompt, answer.lang);
      afterReply();
    } catch (error) {
      if (!stopped) fail(error.status === 410 ? "expired" : "offline");
    }
  }
  function start(greet, message) {
    $("mic").dataset.conversation = "";
    if (greet) {
      status(message || t("greet"));
      greet();
      afterReply(8000);
    } else listen();
  }
  return { stop, start, decide,
    speak: text => input?.speak?.(text),
    speaking: () => input?.speaking?.(),
    cancelSpeech: () => input?.cancelSpeech?.(),
    prime: () => device().prime(), busy: () => checking || !!pending || phase === "answer" };
}
