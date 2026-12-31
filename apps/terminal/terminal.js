import { createGuideCue, orientPlan } from "./arrow.js";
import { commerce } from "./commerce.js";
import { openGestures } from "./gestures.js";
import { openSigns } from "./signs.js";
import { languages, label, routeMinutes, spokenMinutes } from "./labels.js";
import { icon } from "./icons.js";
import { api } from "./network.js";
import { voiceMetrics } from "./voice-metrics.js";
import { voiceCheck } from "./voice-check.js";
import { closePanels, kiosk, kioskUrl, origins, renderProfile, simplified } from "./passenger.js";
import { scanJourney } from "./journey.js";
import { prepareDialogue, closeDialogue, refineReply, forgetDialogue } from "./live.js";
import { createRouteFinish } from "./route-finish.js";
import { directMedia } from "./direct.js";
import { createLocalFocus } from "./local-focus.js";
import { createCamera } from "./camera.js";
import { createProximity } from "./proximity.js";
import { createVisitor } from "./visitor.js";
import { acceptedLine } from "./waiting.js";
import { createConversation, isNoise, spokenDecision } from "./conversation.js";
import { LISTEN_MS, microphone } from "./microphone.js";
import { renderMap } from "./map.js";
import { playFilm } from "./film.js";
import { mountWalker, prepareWalker } from "./walker.js";
import { showDirections } from "./directions.js";
import { openVideo } from "./scan.js";
import { openMatch, jerseyGreeting } from "./match.js";
import { scene, watchPresence } from "./scene.js";
import { watchFace } from "./welcome.js";

const $ = (id) => document.getElementById(id);
const t = (key) => label(key, lang);
const locale = (language = lang) =>
  ({ fr: "fr-FR", en: "en-US", ar: "ar-MA", ma: "ar-MA", es: "es-ES" })[language];
const time = (value) => {
  if (!value) return "—";
  if (state?.source === "simulation") return value.slice(11, 16);
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Casablanca",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(value));
};
function boardingTime(value) {
  if (state.source !== "fids") return time(value);
  const date = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Casablanca",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
  const day = date.format(new Date(value));
  return (day !== date.format(new Date(state.clock)) ? day + " " : "") + time(value);
}
const mins = (n) => routeMinutes(n, lang);
function activeFlights() {
  if (!simulatedClock || state.source !== "simulation") return state.flights;
  return state.flights.map(f => f.state === "PLANNED" && Date.parse(f.boarding_at) <= Date.parse(simulatedClock)
    ? { ...f, state: "UNKNOWN", gate_id: null } : f);
}
function byCode(code) {
  const matches = state && activeFlights().filter((f) => f.code === code);
  return matches?.length === 1 ? matches[0] : null;
}
const usable = (f) => f?.state === "PLANNED" && /^gate\.(A01|A03|B04)$/.test(f.gate_id);
const station = (id) => (id.startsWith("gate.") ? id.slice(5) : t(id));
const service = (id) => state?.pois?.find((p) => p.id === id)?.[lang] || station(id);
const modal = $("modal"),
  content = $("content");
let state = null,
  lang = "fr",
  selectedLanguage,
  detectedLanguage,
  greetedLanguage,
  sid = "",
  sessionUsed = 0,
  creating,
  generation = 0,
  turn = 0;
const conversationLanguage = () => selectedLanguage || detectedLanguage;
// Une langue reconnue sert de repli pour les demandes ambiguës. Seul un
// choix manuel empêche de reconnaître une autre langue au prochain tour.
const languageMode = () => selectedLanguage ? "fixed" : "auto";
let choice,
  plan,
  detour = false,
  accessible = false;
let timeout,
  refresh,
  flightExpiry,
  stopCamera,
  supporter,
  stopTour,
  stopFilm,
  stopWalker,
  currentView = "map",
  tourVersion = 0,
  dialogVersion = 0,
  boardingOptions;
let audio = false,
  speech,
  listening = false,
  lastVersion = "";
let stopWelcome,
  hasOutfit = false,
  savedCode = "",
  resumedSession = false,
  simulatedClock = null,
  expires;
const robot = scene($("stage"));
// En défilant, conserver le même avatar à la place de l'emblème.
// Le parent #stageSlot garde sa place pour éviter les sauts de mise en page.
const dockAvatar = () => {
  const stage = $("stage");
  const slot = $("stageSlot");
  if (stage.parentNode !== slot || document.body.hasAttribute("data-arrival")) return;
  const edge = document.querySelector("header").getBoundingClientRect().bottom;
  const rect = slot.getBoundingClientRect();
  if (!rect.height) return;
  if (!stage.classList.contains("docked"))
    slot.style.setProperty("--avatar-height", rect.height + "px");
  stage.classList.toggle("docked", rect.bottom < edge + 35);
};
window.addEventListener("scroll", dockAvatar, { passive: true });
window.addEventListener("resize", dockAvatar);
new ResizeObserver(dockAvatar).observe($("stageSlot"));
new ResizeObserver(() => {
  document.documentElement.style.setProperty("--status-size", $("voiceStatus").offsetHeight + "px");
  $("reply").style.setProperty("--voice-height", $("voiceStatus").offsetHeight + "px");
}).observe($("voiceStatus"));
for (const id of ["reply", "checkRequest", "voiceChoices"]) {
  new ResizeObserver(() => {
    document.documentElement.style.setProperty("--" + id + "-size", $(id).offsetHeight + "px");
  }).observe($(id));
}
function displayTranscript(text = "", interim = false, gptLive = false) {
  $("captured").hidden = !text;
  $("gptLive").hidden = !text || !gptLive;
  $("captured").classList.toggle("interim", interim);
  $("capturedLabel").textContent = t(interim ? "interim" : "captured");
  const caption = $("capturedText");
  if (interim) caption.setAttribute("aria-busy", "true");
  caption.textContent = text.slice(0, 500);
  if (!interim) caption.removeAttribute("aria-busy");
  $("editCaptured").textContent = t("editCaptured");
  if (interim) $("capturedText").scrollTop = $("capturedText").scrollHeight;
  else $("capturedText").scrollTop = 0;
}
$("editCaptured").onclick = () => {
  // Annuler aussi la validation automatique pendant la saisie.
  endConversation();
  const field = $("question");
  field.value = $("capturedText").textContent;
  displayTranscript();
  field.focus();
  field.select();
};
const routeFinish = createRouteFinish({
  request, lang: () => lang,
  announce: (message, phase) => {
    if (playback || utterance || conversation?.speaking()) return false;
    if (!announceDirection(message)) return false;
    robot.act(phase === "qr" ? "point" : "heart", 1800);
    return true;
  },
  home: finishJourney,
  onComplete: () => present(true),
  onCancel: () => present(false),
  ready: () => !!plan && !modal.open && !state?.alert && !document.hidden &&
    !conversation?.busy() && !$("send").disabled,
});
const cue = createGuideCue({
  robot,
  t,
  say: (text) => {
    if (!conversation || conversation.held()) say(text, plan?.steps[0]?.turn);
    else if (presenting && !playback && !utterance && !conversation.speaking())
      conversation.guide(() => say(text, plan?.steps[0]?.turn));
  },
  view,
  onStart: () => present(true),
  canSpeak: () => !playback && !utterance && (!listening || !!conversation),
});
// La flèche occupe toute la page. L'arrêt des capteurs reste accessible.
const cueStop = element("button", "", "minor");
cueStop.id = "cueStop";
cueStop.dir = "auto";
cueStop.type = "button";
$("turnCue").append(cueStop);
cueStop.onclick = (event) => {
  event.stopPropagation();
  if (handsFree) stopStandby();
  else {
    endConversation();
    direct.stop();
    micLabel();
  }
};
let interaction = 0;
function hasSpeech(config) {
  return !!(config?.transcription || (config?.interactive && config.realtime && window.RTCPeerConnection));
}
const personal = createLocalFocus();
// Mode personnel : NourIA attend assise, se lève quand quelqu'un arrive à
// environ 1 m, puis le salue. Le micro reste éteint tant qu'il n'y a personne.
let personalZone = null, waitingDevice, arrival, absentSince;
function personalPresence() {
  const mode = handsFree || signing ? "off" : personal.focus.mode();
  const next = ["off", "paused"].includes(mode) ? null : mode === "wait" ? "away" : "near";
  if (next === personalZone) return;
  const previous = personalZone;
  personalZone = next;
  clearTimeout(arrival);
  if (handsFree || signing) return;
  if (next === "away") {
    absentSince = performance.now();
    // Laisser finir une consigne de trajet : elle reste utile en s'éloignant.
    if (!plan && !presenting) robot.approach("away");
    return;
  }
  if (next === "near") visitor.look();
  const delay = robot.approach(next) || 0;
  if (next === null && !waitingDevice) return;
  const away = previous === "away" ? performance.now() - absentSince : 0;
  arrival = setTimeout(() => {
    // Caméra prêtée au lecteur de carte : reprendre l'accueil à son retour.
    if (waitingDevice) return personal.focus.mode() !== "paused" && greetPersonal();
    if (away <= 15000 || plan || modal.open) return;
    const greet = known => {
      if (plan || modal.open || personalZone !== "near") return;
      if (known) conversation?.ask(knownQuestion(known));
      else conversation?.guide(() => {
        robot.act("wave");
        say(t("greet"), "greet");
      });
    };
    if (visitor.searching()) visitor.found().then(greet);
    else greet();
  }, delay);
}
function greetPersonal() {
  const device = waitingDevice;
  if (!device || direct.borrow() !== device || conversation) return void (waitingDevice = null);
  const begin = known => {
    if (waitingDevice !== device || direct.borrow() !== device || conversation) return;
    waitingDevice = null;
    show("voiceStatus");
    startConversation(true, device, false, null, known);
  };
  // Repartie pendant la recherche : la prochaine approche reprendra l'accueil.
  if (visitor.searching()) visitor.found().then(known => { if (personalZone !== "away") begin(known); });
  else begin();
}
// D'une borne à la suivante, uniquement pour un voyageur qui l'a accepté.
const visitor = createVisitor({
  api, kiosk, session: () => session(), lang: () => lang,
  camera: () => {
    const video = handsFree ? proximity.video() : $("localVideo");
    return video?.srcObject?.getVideoTracks()[0]?.readyState === "live" ? video : null;
  },
  enabled: () => !!state?.recognition && !signing && !state.alert,
});
function visitorConsent(expected) {
  if (expected.assist || !(expected.poi || expected.flight_code) || !visitor.shouldAsk()) return;
  visitor.keep();
  return { text: t("rememberMe"), hint: t("rememberHint"), lang, answer: visitor.answer };
}
function drawVisitor(key = visitor.saved() ? "rememberDone" : "rememberInfo") {
  const saved = visitor.saved();
  const offer = !saved && key === "rememberInfo";
  $("visitorNote").hidden = !plan || (offer && !visitor.shouldAsk());
  $("visitorText").textContent = t(key).replace("{time}", saved
    ? new Date(saved.until).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : "");
  $("visitorButton").hidden = !saved && !offer;
  $("visitorButton").textContent = t(saved ? "visitorForget" : "rememberButton");
}
async function saveVisitor() {
  if (!visitor.consented()) return drawVisitor();
  drawVisitor("rememberSaving");
  const current = plan;
  await visitor.save();
  if (plan === current) drawVisitor(visitor.saved() ? "rememberDone" : "rememberFailed");
}
$("visitorButton").onclick = async () => {
  if (visitor.saved()) {
    await visitor.forget().catch(() => {});
    $("visitorNote").hidden = true;
  } else {
    visitor.keep();
    visitor.answer(true);
    saveVisitor();
  }
};
function knownQuestion(known) {
  if (!selectedLanguage) {
    detectedLanguage = known.lang;
    translate(known.lang, true);
  }
  const flight = known.flight_code && byCode(known.flight_code);
  const place = known.poi ? service(known.poi)
    : t("voiceFlight") + " " + known.flight_code + (flight ? " · " + t(flight.city) : "");
  return {
    lang, open: true, hint: t("knownHint"),
    text: t("knownVisitor").replace("{n}", +known.from.slice(1)).replace("{place}", place),
    yes: async () => {
      try {
        const data = await visitor.reply(known.visitor, true);
        await creating?.catch(() => {});
        retire(sid);
        adoptSession(data);
        await navigate(data.poi ? { poi: data.poi } : { flight_code: data.flight_code, flight_id: data.flight_id },
          undefined, { resumed: data });
      } catch {
        respond(t("destinationPrompt"));
      }
    },
    no: async () => {
      respond(t("knownErased"));
      await visitor.reply(known.visitor, false);
    },
  };
}
let signing = false, signPanel, signLanguage = "mosl";
const direct = directMedia({
  framing: () => state?.preview_focus || personal.focus.guarded() ? personal : null,
  lostCamera: () => { endConversation(); stopSpeech(); },
  translate: t,
  ready: () => !!(!signing && state?.interactive && state.auto_media && state.voice && state.vision && hasSpeech(state) &&
    !document.hidden && !state.alert && !modal.open && !handsFree && !presenting && !conversation && !speech &&
    !camera.active() && !$("question").value && $("question") !== document.activeElement && !$("send").disabled && !plan),
  start: (device) => {
    show("error");
    continuous = voiceAccepted = true;
    if (!soundSuppressed) setAudio(true);
    if (personal.focus.present()) {
      // La personne est déjà là : attendre seulement la fin du lever.
      waitingDevice = device;
      arrival = setTimeout(greetPersonal, personalZone === "near" ? robot.approach("near") || 0 : 0);
      return;
    }
    waitingDevice = device;
    device.stream.getAudioTracks().forEach(track => { track.enabled = false; });
    show("voiceStatus", t("voiceApproach"));
  },
  interact,
  error: key => show("error", t(key), true),
});
const camera = createCamera({
  button: $("liveCamera"),
  api,
  session,
  lang: () => lang,
  flights: () => state?.flights || [],
  onPresence: () => welcome(true),
  onTicket: confirmTicket,
  beforeActivate: (facing) => {
    return suspendStandby(facing) || direct.releaseVideo(facing);
  },
  hasPreview: () => proximity.active() || !$("stopVideo").hidden,
  returnPreview: stream => {
    if (stream && handsFree && suspended && canApproach() && !document.hidden) {
      // Le panneau doit se fermer avant la reprise. Un arrêt simultané reste prioritaire.
      queueMicrotask(() => resumeStandby(stream));
      return true;
    }
    return !!(state?.auto_media && state.vision && !state.alert && direct.previewVideo(stream));
  },
  afterStop: () => { direct.finishTransfer(); queueMicrotask(resumeStandby); resumeDirect(); },
  onError: (message) => show("error", message, true),
});
$("liveCamera").onclick = () => {
  if (!state?.interactive || !state.vision || state.alert) return;
  show("error");
  if (camera.active()) camera.stop();
  else camera.open();
};
let jerseyHint = null,
  fanTimer,
  correctedSide = null;
function jerseyKey(snapshot) {
  const m = snapshot?.match;
  return snapshot?.vision && m?.jersey
    ? JSON.stringify([m.event_id, m.team, m.team_color, m.team_accent, m.opponent, m.opponent_color, m.opponent_accent])
    : null;
}
function hideFan() {
  clearTimeout(fanTimer);
  show("fanWelcome");
}
function forgetFan() {
  hideFan();
  jerseyHint = null;
  correctedSide = null;
}
function receiveJersey(hint, cameraGreeting = false) {
  if (
    !jerseyKey(state) ||
    hint?.event_id !== state.match.event_id ||
    !["team", "opponent"].includes(hint.side) ||
    jerseyHint ||
    correctedSide ||
    state.alert ||
    document.hidden ||
    plan ||
    stopWelcome ||
    (modal.open && !supporter) ||
    (sid && !cameraGreeting && !supporter) ||
    $("question").value ||
    listening
  )
    return;
  jerseyHint = { event_id: hint.event_id, side: hint.side };
  if (supporter) return supporter.update(state, jerseyHint);
  if (!cameraGreeting && !comfortEligible) return;
  const end = performance.now() + 9500;
  function announce() {
    if (
      !jerseyHint ||
      plan ||
      document.hidden ||
      modal.open ||
      listening ||
      !$("comfortOffer").hidden ||
      $("question").value ||
      performance.now() > end
    )
      return;
    if (document.body.hasAttribute("data-arrival") || playback || utterance) {
      fanTimer = setTimeout(announce, 180);
      return;
    }
    const result = jerseyGreeting(state.match, jerseyHint.side, t);
    show("reply");
    show("fanWelcome", result.message);
    robot.act(result.pose);
    say(result.message, null, "", result.fallback);
  }
  announce();
}
let gesturePanel,
  slowVoice = false,
  invitations = 0,
  comfortTimer,
  suggestedShop = false,
  comfortEligible = false;
let voiceAccepted = false,
  soundSuppressed = false;
let welcomeTimeout, scanTimeout, listenTimeout, playback, utterance;
let conversation, presenting = false;
// Une seule autorité pour le tracé, la flèche, le film et le parcours 3D.
// Une fin de vue ne peut pas réarmer la voix au milieu de la vue suivante.
function present(active) {
  if (!active && routeFinish.pending()) return;
  if (active === presenting) return;
  presenting = active;
  direct.refresh();
  drawCueStop();
  if (active) {
    if (speech) stopSpeech();
    conversation?.protect();
  } else if (handsFree && zone !== "near") {
    changeZone(zone);
  } else if (conversation) conversation.release();
  else resumeDirect();
}
// En mode mains libres, l’autorisation vaut pour cette page visible seulement.
// Le flux de veille survit au départ du voyageur, jamais sa session ni son micro.
let handsFree = false, liveNear = false, zone = "away", parked, resetDeparture, suspended = false;
personal.focus.subscribe(personalPresence);
let greeted = false, rearm, autoMuted = false, continuous = true;
// Le salut ne se réarme qu'après une vraie absence. Un changement de
// distance, un retour de carte ou une rotation de tête ne crée pas d’arrivée.
let welcomed = false, absentTimer, kitPair = "";
const proximity = createProximity({
  api, lang: () => lang, onZone: changeZone, onFocus: drawZone,
  onError: (message) => show("error", message, true),
  onStop: () => {
    if (!suspended) stopStandby();
  },
});
function canApproach() {
  return !!(!signing && state?.interactive && state.vision && state.voice && hasSpeech(state) &&
            state.proximity && !state.alert);
}
function drawCueStop() {
  cueStop.hidden = !(handsFree || conversation);
  if (cueStop.hidden) return;
  const active = $("mic").dataset.phase === "listening";
  const status = presenting ? t("guideQuiet") : active ? t("listening") : handsFree ? t("handsFree") : t("speakingNow");
  cueStop.textContent = status + " · " + t("stop");
}
function drawZone() {
  direct.refresh();
  drawCueStop();
  $("standby").hidden = !handsFree;
  $("groupAccess").hidden = !handsFree || suspended || zone !== "group";
  $("handsFree").hidden = handsFree || !canApproach();
  if (state) voiceNotice();
  $("zone").textContent = t(suspended ? "zonePaused" :
    ({ far: "zoneFar", middle: "zoneMiddle", near: proximity.focus.mode() === "group" ? "zoneFocus" : "zoneNear", group: "zoneGroup", away: "zoneAway" })[zone] || "zoneWait");
  $("mic").disabled = handsFree && (zone !== "near" || suspended);
}
function stopStandby() {
  suspended = false;
  if (!handsFree) return;
  if (proximity.active()) proximity.stop();
  else {
    // La piste de caméra peut avoir été libérée par le lecteur de billets.
    handsFree = liveNear = welcomed = false;
    if (kitPair) hideFan();
    kitPair = "";
    clearTimeout(absentTimer);
    clearTimeout(resetDeparture);
    resetDeparture = null;
    clearTimeout(rearm);
    parked?.stop();
    parked = null;
    endConversation();
    if (speech) stopSpeech();
    greeted = autoMuted = voiceAccepted = false;
    robot.approach();
    drawZone();
  }
}
function suspendStandby(facing) {
  if (!handsFree || suspended) return;
  suspended = true;
  clearTimeout(absentTimer);
  clearTimeout(resetDeparture);
  resetDeparture = null;
  clearTimeout(rearm);
  endConversation();
  const shared = facing === "user" ? proximity.take() : undefined;
  if (!shared) proximity.stop();
  robot.approach();
  drawZone();
  return shared;
}
function resumeStandby(shared) {
  if (shared && (!handsFree || !suspended || camera.active() || !canApproach() || document.hidden))
    shared.getTracks().forEach(track => track.stop());
  if (!handsFree || !suspended || camera.active()) return;
  if (!canApproach() || document.hidden) return stopStandby();
  suspended = false;
  zone = "away";
  robot.approach(zone);
  drawZone();
  proximity.start(shared, kitPair);
}
function changeZone(next, side) {
  if (!handsFree || suspended || document.hidden) return;
  zone = next;
  clearTimeout(absentTimer);
  if (next === "away") absentTimer = setTimeout(() => {
    if (zone !== "away" || !handsFree || suspended) return;
    welcomed = false;
    if (greeted) clearPassenger();
  }, 3000);
  drawZone();
  if (next === "group" && presenting) {
    // L'entrée est déjà suspendue. Un passant ne doit pas arrêter la visite.
    clearTimeout(resetDeparture);
    resetDeparture = null;
    return;
  }
  if (next !== "near") {
    if (kitPair) hideFan();
    // Une perte d’image arrête IMMEDIATEMENT le son. Le délai ne concerne que
    // la carte, afin de survivre à une brève rotation de la tête.
    if (conversation) endConversation();
    displayTranscript();
    if (speech) stopSpeech();
    if (greeted && !resetDeparture) {
      resetDeparture = setTimeout(() => {
        resetDeparture = null;
        if (!handsFree || zone === "near" || suspended) return;
        clearPassenger();
      }, 3500);
    }
    if (next === "away") {
      clearTimeout(rearm);
      rearm = setTimeout(() => {
        if (zone === "away") robot.approach("away");
      }, 850);
    } else {
      clearTimeout(rearm);
      robot.approach(next === "group" ? "near" : next);
    }
    return;
  }
  clearTimeout(rearm);
  clearTimeout(resetDeparture);
  resetDeparture = null;
  // Se lever d'abord, dire bonjour ensuite. Repartir entre-temps annule.
  if (!plan && !conversation) visitor.look();
  const standing = robot.approach("near");
  if (standing) {
    clearTimeout(arrival);
    arrival = setTimeout(() => { if (zone === "near") welcomeNear(side); }, standing);
  } else welcomeNear(side);
}
function welcomeNear(side) {
  if (!handsFree || suspended || document.hidden || zone !== "near") return;
  if (presenting || conversation || modal.open || camera.active() || autoMuted || $("send").disabled ||
      !canApproach() || $("question").value || $("question") === document.activeElement) return;
  const first = !welcomed;
  welcomed = greeted = voiceAccepted = true;
  if (!soundSuppressed) setAudio(true);
  if (first || sid) interact();
  const kit = side && kitPair ? kitPair.split(",")[side === "team" ? 0 : 1] : null;
  const greeting = first && !plan && $("reply").hidden;
  if (!greeting || !visitor.searching()) return startConversation(greeting, undefined, false, kit);
  visitor.found().then(known => {
    if (handsFree && !suspended && zone === "near" && !modal.open && !camera.active() && !autoMuted)
      startConversation(true, undefined, false, kit, known);
  });
}
// Une fin de trajet ne doit ni rouvrir le micro, ni couper le dernier mot.
// Afficher le grand avatar pendant le souhait, puis libérer la session.
// Un geste volontaire annule ce retour différé.
let journeyTimer;
function finishJourney() {
  clearPlan();
  present(true);
  displayTranscript();
  choice = null;
  window.scrollTo(0, 0);
  const message = t("journeyWish");
  show("reply", message);
  const start = performance.now();
  function finish(spoken = false) {
    const audible = audio && state?.voice && !soundSuppressed;
    if (!spoken && audible) spoken = announceDirection(message);
    const elapsed = performance.now() - start;
    if (elapsed < 1800 || (audible && elapsed < 8500 &&
        (!spoken || playback || utterance || conversation?.speaking()))) {
      journeyTimer = setTimeout(() => finish(spoken), 100);
      return;
    }
    clearPassenger(true);
  }
  robot.act("wave", 2300);
  finish();
}
function clearPassenger(sameVisitor = false) {
  if (!handsFree) {
    const keep = direct.borrow() || !$("stopVideo").hidden;
    return reset(false, !!keep, sameVisitor, sameVisitor && !!conversation && voiceAccepted);
  }
  const nearby = zone === "near" && !suspended;
  const muted = soundSuppressed;
  reset(true, false, nearby);
  greeted = false;
  if (!nearby) autoMuted = false;
  voiceAccepted = true;
  soundSuppressed = nearby && muted;
  robot.approach(zone);
  drawZone();
  if (nearby && !autoMuted) {
    if (conversation?.held()) {
      greeted = true;
      if (!muted) setAudio(true);
      resumeDirect();
    } else changeZone("near");
  }
}
$("standby").onclick = () => {
  camera.stop();
  stopStandby();
};
function teamName(code) {
  if (code === "ENG") return ({fr:"Angleterre", en:"England", ar:"إنجلترا", ma:"إنجلترا", es:"Inglaterra"})[lang];
  try { return new Intl.DisplayNames([locale()], { type: "region" }).of(code); }
  catch { return code; }
}
function kitSelector() {
  const codes = state.kit_codes;
  if (!codes?.includes("MA") || !codes.includes("ES")) return () => "";
  const active = option("compareKits", "compareKits");
  const fields = element("div");
  fields.hidden = true;
  const choices = ["MA", "ES"].map((initial, index) => {
    const wrap = element("label", t("kitSide") + " " + (index + 1), "voiceChoice");
    const list = element("select");
    list.id = "kit" + index;
    const names = codes.map(code => [teamName(code), code]);
    for (const [name, code] of names.sort(([a], [b]) => a.localeCompare(b, locale())))
      list.add(new Option(name, code));
    list.value = initial;
    wrap.append(list);
    fields.append(wrap);
    return list;
  });
  const update = () => {
    fields.hidden = !active.checked;
    for (const [index, list] of choices.entries())
      for (const option of list.options) option.disabled = option.value === choices[1-index].value;
  };
  active.onchange = choices[0].onchange = choices[1].onchange = update;
  update();
  content.append(fields);
  return () => active.checked ? choices.map(list => list.value).join(",") : "";
}
$("handsFree").onclick = () => {
  if (!canApproach() || handsFree) return;
  dialog("handsFree");
  content.append(element("p", t("autoPrivacy")), element("p", t("privateVoice")), element("p", t("checkNotice")),
    element("p", t("focusNotice")), element("p", t("autoData"), "privacyDetail"));
  if (state.recognition) content.append(element("p", t("visitorPrivacy"), "privacyDetail"));
  const chosenKits = kitSelector();
  const enableLive = state.realtime && window.RTCPeerConnection && option("liveNear", "shareNearVoice");
  const voiceChoice = voiceSelector();
  if (voiceChoice) {
    voiceChoice.disabled = true;
    enableLive.onchange = () => { voiceChoice.disabled = !enableLive.checked; };
  }
  action(t("enableAuto"), async () => {
    if (!canApproach() || document.hidden) return dismiss();
    // Ne jamais passer au cloud sans le choix explicite de la personne.
    if (!state.transcription && !enableLive?.checked) return notice("liveRequired", true);
    kitPair = chosenKits();
    dismiss();
    show("error");
    direct.stopAudio();
    micLabel();
    handsFree = true;
    liveNear = !!enableLive?.checked;
    if (liveNear) preferredVoice = voiceChoice.value || undefined;
    zone = "starting";
    voiceAccepted = true;
    parked = newConversation(true);
    parked.prime();
    robot.approach("away");
    drawZone();
    const shared = direct.releaseVideo("user");
    personal.stop();
    if (await proximity.start(shared, kitPair) && zone === "starting") changeZone("away");
  }, "major");
};
function endConversation(keepVoice = false) {
  if (!conversation) return;
  if (keepVoice && (handsFree || direct.borrow()) && conversation.hold()) return;
  conversation.stop();
  cancelVoice();
}
function micLabel() {
  direct.refresh();
  drawCueStop();
  const running = conversation || (direct.borrow() && !speech);
  const text = t(running ? "stopDialog" : listening ? "stop" : "speak");
  $("mic").querySelector("span").textContent = text;
  $("mic").setAttribute("aria-label", text);
}
let directionVoice, voiceMode = "", voiceIssue, activeVoice;
let metric, checker, reconnectTimer, networkRetries = 0;
const retryVoice = element("button", "", "retryVoice");
retryVoice.type = "button";
retryVoice.onclick = () => {
  networkRetries = 0;
  reconnectVoice();
};
function reconnectVoice() {
  // Réessayer sur la même piste, sans interrompre une phrase ou une validation.
  const device = direct.borrow();
  if (!device || voiceMode !== "fallback" || !canRetryVoice()) return;
  endConversation();
  startConversation(false, device, true);
}
function reconnectWhenIdle() {
  clearTimeout(reconnectTimer);
  if (networkRetries >= 2 || voiceIssue !== "VOICE_NETWORK" || voiceMode !== "fallback" ||
      !direct.borrow() || handsFree) return;
  const owner = conversation;
  reconnectTimer = setTimeout(() => {
    if (!owner || conversation !== owner || voiceMode !== "fallback" || !direct.borrow()) return;
    if (!canRetryVoice() || navigator.onLine === false || playback || utterance ||
        $("question").value || document.activeElement === $("question")) return;
    networkRetries++;
    reconnectVoice();
  }, networkRetries ? 15000 : 4500);
}
window.addEventListener("online", reconnectWhenIdle);
function canRetryVoice() {
  return $("mic").dataset.phase === "listening" && !conversation?.busy() && !modal.open && !document.hidden;
}
function voiceNotice() {
  if (!state) return;
  const notice = $("webNotice");
  notice.dataset.engine = voiceMode;
  if (state.realtime && !(handsFree && !liveNear)) {
    if (voiceMode === "fallback") {
      const why = { VOICE_KEY: "invalidKey", VOICE_QUOTA: "quota", VOICE_BILLING: "voiceBilling",
        VOICE_RATE: "voiceRate", VOICE_ACCESS: "noAccess", VOICE_BUSY: "voiceBusy", VOICE_CONFIG: "voiceConfig",
        VOICE_BUDGET: "quota" };
      notice.textContent = simplified() ? t("voiceLocal") + " · " + t("privateVoice") :
        t("speechBackup") + " · Whisper · " + t(why[voiceIssue] || "voiceOffline");
      if (direct.borrow()) {
        retryVoice.textContent = t("retryVoice");
        retryVoice.disabled = !canRetryVoice();
        notice.append(retryVoice);
      }
      return;
    }
    if (voiceMode === "live") {
      const name = activeVoice;
      const voice = ["marin", "coral", "shimmer"].includes(name) ? " · " + t(name) : "";
      notice.textContent = simplified() ? t("liveAudio") : "Realtime ✓" + voice + " · " + t("liveAudio");
      return;
    }
    if (voiceMode === "connecting") {
      notice.textContent = (simplified() ? "" : "Realtime… · ") + t("liveAudio");
      return;
    }
  }
  notice.textContent = handsFree && !liveNear ? t("privateVoice") :
    t(state.cloud_chat ? "cloudChat" : "webNotice") +
    (!simplified() && state.voice_check === "missing" ? " · " + t("missingKey") : "");
}
function recognizeLanguage(answer, text) {
  if (!selectedLanguage && languages.includes(answer.detected_language)) {
    detectedLanguage = answer.detected_language;
    if (lang !== detectedLanguage) {
      translate(detectedLanguage, true);
      if (text) displayTranscript(text, false, !$("gptLive").hidden);
    }
  }
  if (!text || !conversationLanguage() || greetedLanguage === lang || answer.assist ||
      answer.agent === "guardrails" || ["rephrase", "goodbye"].includes(answer.intent)) return;
  greetedLanguage = lang;
  // Les salutations seules ont déjà leur propre réponse au catalogue.
  if (answer.agent === "welcome" && ["welcome", "thanks"].includes(answer.intent)) return;
  return t("warmIntro");
}
function newConversation(auto, initialDevice) {
  if (!metric && state?.interactive && new URLSearchParams(location.search).get("voiceDebug") === "1")
    metric = voiceMetrics($("webNotice"));
  if (!checker && state?.interactive && new URLSearchParams(location.search).get("voiceTest") === "1")
    checker = voiceCheck($("question").closest("form") || $("webNotice"), () => lang);
  const current = createConversation({
    session, lang: () => lang, locale, slow: () => slowVoice, windowState: () => state, handsFree: auto,
    focus: auto ? proximity.focus : state?.preview_focus ? personal.focus : null, paired: auto && state?.front_pair,
    continuous: auto || continuous, initialDevice, allowRealtime: !auto || liveNear,
    ready: () => !signing && conversation === current && !modal.open && !document.hidden &&
      hasSpeech(state) && state.voice && !state.alert &&
      (!auto || (handsFree && !suspended && zone === "near")),
    speaking: () => !!(playback || utterance || waitingVoice || current.speaking()),
    voiceUI: {
      metric,
      check: checker,
      localAvailable: () => !!state?.transcription,
      voice: () => preferredVoice,
      slow: () => slowVoice,
      transcript: displayTranscript,
      language: () => lang,
      languageMode,
      recognized: recognizeLanguage,
      consent: visitorConsent,
      wait: sayWaiting,
      recentSpeech: () => recentSpeech.join(" "),
      guidingTo: answer => !!plan && !!choice && !answer.accessible &&
        (answer.poi ? answer.poi === choice.poi : !!answer.flight_code && answer.flight_code === choice.flight_code),
      audible: () => audio && state.voice,
      animate: (active, text, level) => robot.speak(active, { text, rate: 1, level }),
      mode: (key, reason) => {
        if (key === "connecting") activeVoice = preferredVoice || state.voice_style;
        if (!key) activeVoice = undefined;
        voiceMode = key;
        voiceIssue = reason;
        reconnectWhenIdle();
        voiceNotice();
      },
    },
    silence: cancelVoice,
    say: (message, language) => say(message, null, "", undefined, language || lang),
    lastSaid: () => lastSaid?.text || "",
    replay: (visible) => {
      if (!lastSaid) return;
      if (visible) show("reply", lastSaid.text);
      say(lastSaid.text, null, "", undefined, lastSaid.language);
    },
    capture: (active, key) => {
      if (conversation !== current) return;
      listening = active;
      retryVoice.disabled = !active || !canRetryVoice();
      if (key === "listening" && voiceMode === "fallback") reconnectWhenIdle();
      $("mic").setAttribute("aria-pressed", true);
      drawCueStop();
      robot.act(!active ? "idle" : key === "transcribing" ? "think" : "listen");
    },
    onRequest: pauseGuidance,
    preview: async (text, signal, included, correctionLanguage) => {
      const session_id = await session();
      if (signal.aborted) throw Error("cancelled");
      return included || api("ask", { session_id, lang: correctionLanguage || conversationLanguage() || lang,
        text, language_mode: correctionLanguage ? "fixed" : languageMode(), preview: true }, null, signal);
    },
    execute: (text, signal, started, expected) => {
      warmStart = !!expected;
      return ask(text, true, signal, started, expected);
    },
    interrupt: () => {
      // Garder le film en mouvement jusqu’à ce que l'intention soit connue.
      silenceDirections();
      robot.act("think");
      show("reply");
      show("error");
      $("voiceChoices").hidden = true;
    },
    onEnd: (reason) => {
      if (current !== conversation) return;
      clearTimeout(reconnectTimer);
      if (reason) networkRetries = 0;
      if (auto && ["stop", "voiceUnavailable", "voiceBusy", "noSpeech"].includes(reason)) autoMuted = true;
      if (!auto && reason === "expired" && direct.borrow()) queueMicrotask(clearPassenger);
      else if (!auto && reason) direct.stopAudio();
      if (reason === "stop") displayTranscript();
      conversation = null;
      $("mic").setAttribute("aria-pressed", false);
      micLabel();
    },
    interact,
  });
  return current;
}
let resumeTimer, navigating;
function resumeDirect() {
  if (signing) return;
  direct.refresh();
  if (!direct.borrow() && !handsFree) return;
  clearTimeout(resumeTimer);
  // Attendre le traitement du clic (nouveau panneau, saisie, trajet, arrêt).
  resumeTimer = setTimeout(() => {
    if (signing) return;
    const device = direct.borrow();
    if (waitingDevice && waitingDevice === device) return;
    const nearby = handsFree && !suspended && zone === "near" && !autoMuted && !camera.active();
    if (presenting || !(nearby || (device && !handsFree)) || speech || modal.open || document.hidden ||
        !state?.voice || !hasSpeech(state) || state.alert || $("send").disabled ||
        navigating === turn || $("question").value || document.activeElement === $("question")) return;
    if (conversation) return conversation.resume();
    if (nearby) {
      greeted = welcomed = voiceAccepted = true;
      if (!soundSuppressed) setAudio(true);
    }
    startConversation(false, device, true);
  }, 0);
}
$("question").addEventListener("blur", resumeDirect);
$("question").addEventListener("input", direct.refresh);
modal.addEventListener("close", resumeDirect);
function startConversation(greeting = false, initialDevice, resume = false, kit = null, known = null) {
  if (signing) return;
  if (presenting || conversation || (handsFree && (zone !== "near" || suspended))) return;
  if (!resume) {
    show("error");
    stopSpeech();
  }
  waitingDevice = null;
  conversation = parked || newConversation(handsFree, initialDevice || direct.borrow());
  parked = null;
  micLabel();
  session().catch(() => {}); // Préparer le moteur vocal pendant l’accueil.
  if (greeting) {
    greetedLanguage = lang;
    robot.act("wave");
  }
  if (known) return conversation.start(null, "", false, knownQuestion(known));
  // Avant la première phrase, inviter brièvement à parler, sans figer la langue.
  const hello = kit ? t("warmIntro") + " " + t("kitHello").replace("{team}", teamName(kit))
    : conversationLanguage() ? t("greet") : t("warmIntro");
  if (greeting && kit) show("fanWelcome", hello);
  conversation.start(greeting ? () => say(hello, !kit && conversationLanguage() ? "greet" : null) : null,
    hello, resume && !!(utterance || playback));
}
$("checkYes").onclick = () => conversation?.decide(true);
$("checkNo").onclick = () => conversation?.decide(false);
const originalLines = {
  greet: ["fr", "en", "ar"],
  scan: ["fr", "en", "ar"],
  early: ["fr", "en"],
  tight: ["fr", "en"],
};
const fixedLines = {
  matchScan: ["fr"],
  late: ["fr"],
  preferences: ["fr"],
  routeAccess: ["fr"],
  service: ["fr"],
  atlas: ["fr"],
  coupon: ["fr"],
  comfort: ["fr"],
  left: ["fr"],
  right: ["fr"],
  straight: ["fr"],
  backTurn: ["fr"],
  shopping: ["fr"],
  cheer: ["fr"],
  win: ["fr"],
  loss: ["fr"],
  coffee: ["fr"],
  greet: languages,
  scan: languages,
  early: ["fr", "en"],
  tight: ["fr", "en"],
};
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

function element(tag, text, style) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (style) el.className = style;
  return el;
}
function show(id, text, warning = false) {
  const el = $(id);
  el.textContent = text || "";
  if (id === "reply") $("scan").classList.remove("suggestScan");
  el.hidden = !text;
  el.classList.toggle("warning", warning);
}
let stopFarewell;
function detachFarewell(text) {
  const stop = conversation?.farewell(text, () => {
    if (stopFarewell === stop) stopFarewell = null;
  });
  if (stop) direct.stopAudio(true);
  return stop;
}
// Phrase d'attente lue par la voix de l'appareil. La réponse prend sa suite.
let waitingVoice;
// Le « oui » vient d'être dit : commencer la réponse par un mot chaleureux.
let warmStart = false;
function sayWaiting(text, language) {
  if (signing || !audio || !state?.voice || playback || utterance || !window.speechSynthesis) return;
  const item = new SpeechSynthesisUtterance(text);
  item.lang = locale(language);
  item.rate = ((state.voice_rate ?? 100) / 100) * (slowVoice ? 0.82 : 1);
  const voice = localVoices.get((preferredVoice || state.voice_style) + "/" + item.lang);
  if (voice) item.voice = voice;
  waitingVoice = item;
  recentSpeech = [...recentSpeech, text].slice(-4);
  item.onstart = () => { if (waitingVoice === item && !utterance) robot.speak(true, { text, rate: item.rate }); };
  item.onend = item.onerror = () => {
    if (waitingVoice !== item) return;
    waitingVoice = null;
    if (!utterance) robot.speak(false);
  };
  speechSynthesis.speak(item);
}
function cancelVoice(keepWaiting = false) {
  stopFarewell?.();
  directionVoice = null;
  conversation?.cancelSpeech(keepWaiting === true);
  if (playback) {
    playback.onplaying = playback.onended = playback.onerror = null;
    playback.pause();
    playback = null;
  }
  utterance = null;
  if (keepWaiting !== true || !waitingVoice) {
    waitingVoice = null;
    window.speechSynthesis?.cancel();
    robot.speak(false);
  }
}
const localVoices = new Map();
let preferredVoice;
// Dernière phrase prononcée, pour reconnaître son écho dans le micro.
let lastSaid, recentSpeech = [];
function say(text, line, directions = "", fallback, language = lang) {
  cancelVoice(true);
  if (signing) return;
  if ((!audio && line !== "goodbye") || !state?.voice || !text || listening) return;
  text = spokenMinutes(text, language);
  directions = spokenMinutes(directions, language);
  lastSaid = { text, language };
  recentSpeech = [...recentSpeech, text].slice(-4);
  const style = preferredVoice || state.voice_style;
  const original = style === "original";
  const useSystem = style !== "male" && !original;
  const rate = ((state.voice_rate ?? 100) / 100) * (slowVoice ? 0.82 : 1);
  function synthesize(message = text) {
    const onFailure = () => {
      if (fallback && fixedLines[fallback]?.includes(language) && !original && !useSystem)
        say(message, fallback, "", undefined, language);
    };
    if (!window.speechSynthesis) return onFailure();
    const item = new SpeechSynthesisUtterance(message);
    utterance = item;
    item.lang = locale(language);
    item.rate = rate;
    if (style !== "system") {
      // Même voix locale du premier mot jusqu’à l’arrivée, y compris après un changement de vue.
      const key = style + "/" + item.lang;
      if (!localVoices.has(key)) {
        const pattern = style === "male"
          ? /\b(male|homme|thomas|henri|daniel|aaron|jorge|pablo|majed|tarik|hassan|david|paul|guy)\b/i
          : /\b(female|femme|amelie|audrey|aurelie|hortense|julie|marie|lea|samantha|sara|salma|zahra|monica|lucia|paulina|flo|karen|zira|laila|mouna)\b/i;
        const selected = speechSynthesis.getVoices?.().find(v =>
          v.lang.toLowerCase().startsWith(item.lang.slice(0, 2)) &&
          pattern.test(v.name.normalize("NFD").replace(/\p{M}/gu, "")));
        if (selected) localVoices.set(key, selected);
      }
      if (localVoices.has(key)) item.voice = localVoices.get(key);
    }
    item.onstart = () => {
      if (utterance === item) robot.speak(true, { text: message, rate });
    };
    item.onboundary = (event) => {
      if (utterance === item && event.name !== "sentence") robot.boundary(event.charIndex);
    };
    item.onend = () => {
      if (utterance !== item) return;
      robot.speak(false);
      utterance = null;
    };
    item.onerror = () => {
      if (utterance !== item) return;
      item.onend();
      onFailure();
    };
    speechSynthesis.speak(item);
  }
  if (conversation?.speak(text, () => { if (audio && state?.voice) synthesize(); }, language)) return;
  const key = line + "-" + language;
  if (useSystem || !(original ? originalLines : fixedLines)[line]?.includes(language))
    return synthesize();
  if (waitingVoice) cancelVoice();
  const sound = new Audio((original ? "/voice/original/" : "/voice/") + key + ".mp3");
  sound.playbackRate = rate;
  playback = sound;
  sound.onplaying = () => {
    if (playback === sound)
      robot.speak(true, { text, rate, language, media: sound, greeting: original && line === "greet" });
  };
  sound.onended = () => {
    if (playback === sound) {
      playback = null;
      robot.speak(false);
      if (directions) {
        fallback = plan?.steps[0]?.turn;
        synthesize(directions);
      }
    }
  };
  sound.onerror = () => {
    if (playback === sound) {
      playback = null;
      robot.speak(false);
      synthesize();
    }
  };
  sound.play().catch(() => sound.onerror?.());
}
function setAudio(value) {
  audio = !!(!signing && value && state?.voice);
  $("sound").setAttribute("aria-pressed", audio);
  const holder = $("sound").querySelector("i");
  holder.replaceChildren();
  icon(holder, audio ? "sound" : "muted");
}
function respond(message) {
  show("reply", message);
  say(message);
}
function stopSpeech() {
  clearTimeout(listenTimeout);
  if (speech) {
    speech.onresult = speech.onend = speech.onerror = null;
    speech.abort();
  }
  if (listening) {
    robot.act("idle");
    show("voiceStatus");
  }
  speech = null;
  listening = false;
  $("mic").setAttribute("aria-pressed", !!conversation);
  micLabel();
  cancelVoice();
}
function notice(key, warning = false) {
  show("modalNotice", t(key), warning);
}
function action(text, run, style = "rowLink") {
  const el = element("button", text, style);
  el.type = "button";
  el.onclick = run;
  if (style === "rowLink") el.append(icon(element("i"), "go"));
  content.append(el);
  return el;
}
function dismiss() {
  endSalute();
  if (plan && currentView === "map") present(false);
  cue.stop();
  commerce.dismiss();
  gesturePanel?.close();
  gesturePanel = null;
  stopSpeech();
  clearTimeout(scanTimeout);
  if (modal.contains($("stage"))) {
    robot.act("idle");
    $("stageSlot").append($("stage"));
    modal.classList.remove("scanMode");
  }
  dialogVersion++;
  boardingOptions = null;
  stopCamera?.();
  stopCamera = null;
  supporter?.close();
  supporter = null;
  if (modal.open) modal.close();
  content.replaceChildren();
  show("modalNotice");
}
function dialog(key) {
  routeFinish.cancel();
  direct.cancel();
  displayTranscript();
  endConversation(["services", "nextBoarding", "help", "police", "security", "staff", "medical", "lost_child",
    "scanning", "confirm", "sport"].includes(key));
  if (key !== "speak") camera.stop();
  dismiss();
  document.querySelector("#film video")?.pause();
  stopTour?.pause?.();
  modal.querySelector(".boardHead").prepend($("stage"));
  $("title").textContent = t(key);
  modal.showModal();
}
$("close").onclick = dismiss;
modal.oncancel = (e) => {
  e.preventDefault();
  dismiss();
};

function retire(id) {
  if (id) api("end", { session_id: id }).catch(() => {});
}
function interact(event) {
  if (journeyTimer) {
    clearTimeout(journeyTimer);
    journeyTimer = null;
    if (!plan && navigating == null) present(false);
  }
  if (!event?.target?.closest?.("#routeFinish")) routeFinish.cancel();
  clearTimeout(timeout);
  timeout = setTimeout(clearPassenger, 90000);
  $("ad").hidden = true;
  $("end").hidden = false;
}
function session() {
  // Après un retour automatique la piste reste ouverte, mais le serveur
  // peut avoir expiré la session préparée pour l'accueil (TTL de 120 s).
  if (sid && (direct.borrow() || handsFree) && !plan && !savedCode && performance.now() - sessionUsed > 110000) {
    retire(sid);
    sid = "";
  }
  if (sid) {
    sessionUsed = performance.now();
    return Promise.resolve(sid);
  }
  if (!creating) {
    const epoch = generation;
    creating = api("session", { kiosk, lang })
      .then((data) => {
        if (epoch !== generation) {
          retire(data.session_id);
          throw Error("stale session");
        }
        sid = data.session_id;
        sessionUsed = performance.now();
        $("end").hidden = false;
        $("welcomeCam").hidden = !stopWelcome;
        $("optInCamera").hidden = true;
        return sid;
      })
      .finally(() => {
        if (epoch === generation) creating = null;
      });
  }
  return creating;
}
// Reprendre ici la session créée par le serveur à partir d'une autre borne.
function adoptSession(data) {
  sid = data.session_id;
  resumedSession = true;
  simulatedClock = data.simulated_clock;
  if (updateTimer && state?.web_demo) {
    clearTimeout(updateTimer);
    updateTimer = setTimeout(update, 3000);
  }
  sessionUsed = performance.now();
  accessible = data.accessible;
}
async function request(path, data = {}, onFirst, signal) {
  const session_id = await session();
  return api(path, { session_id, ...data }, null, signal, onFirst);
}
function releaseFilm() {
  stopWalker?.();
  stopWalker = null;
  stopFilm?.();
  stopFilm = null;
  $("film").hidden = $("replay").hidden = true;
  $("film").classList.remove("immersive");
}
function clearPlan() {
  present(false);
  routeFinish.cancel();
  cue.stop();
  silenceDirections();
  $("home").append($("stageSlot"));
  commerce.clear();
  releaseFilm();
  clearTimeout(refresh);
  clearTimeout(flightExpiry);
  tourVersion++;
  stopTour?.();
  stopTour = null;
  plan = null;
  widen(false);
  direct.refresh();
  $("guide").hidden = true;
  $("move").hidden = true;
  $("resume").hidden = !state?.handoff || kiosk === "B01";
  show("continuation");
  $("home").hidden = false;
  for (const id of ["tour", "map", "steps", "stats", "code", "destination", "advice", "firstStep"])
    $(id).replaceChildren();
}
function reset(keepCamera = false, keepDirect = false, sameVisitor = false, keepMic = false) {
  if (signing) {
    if (sameVisitor) closeSigns();
    else leaveSigns();
  }
  closePanels();
  const preferences = { lang, audio, soundSuppressed };
  clearTimeout(journeyTimer);
  journeyTimer = null;
  clearTimeout(resumeTimer);
  displayTranscript();
  if (!sameVisitor) visitor.clear();
  if (!(keepDirect || sameVisitor))
    selectedLanguage = detectedLanguage = greetedLanguage = undefined;
  if (!keepDirect && !(keepCamera === true && zone === "near")) preferredVoice = undefined;
  if (keepCamera !== true) stopStandby();
  clearTimeout(resetDeparture);
  resetDeparture = null;
  // Nouveau contexte passager, mêmes pistes pour le visiteur encore présent.
  const reuse = sameVisitor && continuous && !document.hidden &&
    (keepMic || (keepDirect && direct.borrow()) ||
      (keepCamera === true && handsFree && zone === "near" && !suspended && !autoMuted));
  if (!reuse || !conversation?.hold(true)) endConversation();
  continuous = true;
  camera.stop();
  if (!keepDirect) direct.stop();
  show("voiceStatus");
  forgetFan();
  comfortEligible = false;
  endSalute();
  commerce.reset();
  clearTimeout(comfortTimer);
  invitations = 0;
  suggestedShop = slowVoice = false;
  document.documentElement.classList.remove("contrast", "seated");
  $("comfortOffer").hidden = true;
  finishWelcome();
  clearTimeout(expires);
  savedCode = "";
  resumedSession = false;
  simulatedClock = null;
  hasOutfit = false;
  $("forget").hidden = true;
  $("resume").classList.remove("suggest");
  generation++;
  turn++;
  clearTimeout(timeout);
  timeout = null;
  dismiss();
  stopSpeech();
  clearPlan();
  forgetDialogue();
  retire(sid);
  sid = "";
  creating = null;
  choice = null;
  accessible = detour = voiceAccepted = false;
  soundSuppressed = signing;
  robot.act("idle");
  setAudio(false);
  $("tools").hidePopover?.();
  window.scrollTo(0, 0);
  $("end").hidden = !handsFree;
  $("question").value = "";
  $("send").disabled = false;
  document.documentElement.classList.remove("large");
  show("reply");
  show("error");
  if (keepDirect || (keepMic && conversation?.held())) {
    $("end").hidden = false;
    voiceAccepted = !!direct.borrow() || !!conversation;
    soundSuppressed = preferences.soundSuppressed;
    setAudio(preferences.audio);
    if (direct.borrow()) resumeDirect();
    else conversation?.resume();
  }
  translate(keepDirect || sameVisitor ? preferences.lang : "fr");
}
function problem(e, fallback = "offline") {
  if (e.status === 410) {
    clearPassenger();
    show("error", t("expired"), true);
  } else show(modal.open ? "modalNotice" : "error", t(fallback), true);
}
function assistanceEnabled() {
  return accessible || slowVoice || document.documentElement.matches(".contrast,.large,.seated");
}
function translate(next, spoken = false) {
  if (!spoken && next !== lang) {
    endConversation();
    camera.stop();
  }
  lang = languages.includes(next) ? next : "fr";
  document.documentElement.lang = lang === "ma" ? "ary" : lang;
  document.documentElement.dir = ["ar", "ma"].includes(lang) ? "rtl" : "ltr";
  document
    .querySelectorAll("[data-lang]")
    .forEach((el) => el.setAttribute("aria-pressed", el.dataset.lang === lang));
  const auto = $("autoLanguage");
  auto.setAttribute("aria-pressed", !selectedLanguage);
  auto.title = t("autoLanguage");
  auto.setAttribute("aria-label", auto.title);
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  for (const id of [
    "mic",
    "access",
    "signs",
    "help",
    "close",
    "send",
    "question",
    "demo",
    "sound",
    "full",
  ]) {
    const key = { mic: "speak", send: "ask", question: "ask" }[id] || id;
    $(id).setAttribute("aria-label", t(key));
    if (["demo", "sound", "access", "full", "signs"].includes(id)) $(id).title = t(key);
  }
  drawZone();
  micLabel();
  $("terminal").textContent = t("kiosk") + " " + kiosk;
  const other = kiosk === "B01" ? "B02" : "B01";
  $("other").textContent = kiosk + " → " + t("kiosk") + " " + other;
  $("other").href = "/?kiosk=" + other;
  $("question").placeholder = t("question");
  $("access").setAttribute("aria-pressed", assistanceEnabled());
  lastVersion = "";
  if (state) renderStatus();
  if (plan) {
    const video = $("film").querySelector("video");
    const position = currentView === "map" ? { redraw: true } :
      currentView === "tour" ? stopTour?.position?.() :
      video && { time: video.currentTime, paused: video.paused, ended: video.ended };
    renderGuide(currentView, false, position);
  }
}
function renderStatus() {
  $("signs").hidden = !state.vision || (state.web_demo && !state.interactive);
  renderProfile(state, lang, t);
  document.documentElement.style.setProperty("--zellige", (state.zellige ?? 5) / 100);
  $("gestures").hidden = !(state.vision && state.gestures);
  $("tryComfort").hidden = !state.comfort;
  $("tryComfort").disabled = !!state.alert;
  if (!state.comfort) $("comfortOffer").hidden = true;
  $("resume").hidden = !state.handoff || kiosk === "B01" || !!plan;
  $("stopVideo").setAttribute("aria-label", t("stopVideo"));
  $("stopVideo").title = t("stopVideo");
  $("webNotice").hidden = !state.web_demo;
  $("simulate").hidden = simplified() || !state.web_demo || canApproach();
  drawZone();
  $("tryWelcome").hidden = !!state.web_demo && !canApproach();
  $("clips").hidden = !!state.web_demo;
  $("liveCamera").hidden = !(state.interactive && state.vision);
  $("scan").hidden = state.web_demo && !state.interactive;
  $("simulate").className = state.interactive ? "minor" : "major";
  document.querySelector('#tools [data-t="budget"]').hidden = !!state.web_demo;
  $("source").textContent = t(state.source === "simulation" ? "source" : state.source);
  $("time").textContent = time(state.source === "simulation" && simulatedClock ? simulatedClock : state.clock);
  show("flow", kiosk === "B01" && !accessible && (state.busy || detour) ? t("busy") : "");
  $("scan").disabled = !state.vision || !state.scan;
  $("welcomeCam").disabled = !state.vision;
  $("optInCamera").hidden = !simplified() || !!state.web_demo || !state.attention || !!sid || !!stopWelcome;
  $("welcomeCam").hidden = state.web_demo || (!!sid && !stopWelcome);
  $("clips").disabled = !state.vision;
  $("sport").disabled = false;
  $("sport").hidden = !state.match;
  show("cameraNotice", jerseyKey(state) && state.jersey_camera ? t("cameraNotice") : "");
  $("mic").hidden = (state.web_demo && !state.interactive) || !state.voice;
  $("sound").hidden = !state.voice;
  $("tryWelcome").disabled = !!state.alert;
  $("services").disabled = !state.pois?.length;
  show("ad", !timeout && !sid && !modal.open && !state.present && !state.alert ? state.ad : "");
  const flights = activeFlights();
  const version = JSON.stringify([
    state.source,
    flights,
    state.source === "fids" && time(state.clock).slice(0, 2),
  ]);
  if (version === lastVersion) return;
  lastVersion = version;
  const list = $("flights");
  list.replaceChildren();
  if (!flights.length || state.source === "unavailable") {
    list.append(element("p", t("missing"), "warning"));
    return;
  }
  const counts = new Map();
  for (const f of flights) counts.set(f.code, (counts.get(f.code) || 0) + 1);
  const ordered = [...flights].sort(
    (a, b) => Date.parse(a.boarding_at) - Date.parse(b.boarding_at) || a.code.localeCompare(b.code),
  );
  for (const f of ordered) {
    const btn = element("button", undefined, "flight");
    btn.dataset.flight = f.code;
    const dest = element("span");
    dest.append(element("b", t(f.city)), element("small", f.code));
    btn.disabled = !usable(f) || counts.get(f.code) !== 1;
    const status = btn.disabled
      ? t(f.state === "PLANNED" ? "UNKNOWN" : f.state)
      : f.gate_id.slice(5);
    btn.append(
      dest,
      element("bdi", boardingTime(f.boarding_at)),
      element("bdi", status, "gate"),
      icon(element("i"), "go"),
    );
    btn.onclick = () => navigate({ flight_code: f.code, flight_id: f.id });
    list.append(btn);
  }
}
let mediaRequested = false, statusFailures = 0, updateTimer, watchingPresence = false;
function ready() {
  $("startup").hidden = true;
  if (!watchingPresence && !state.web_demo) {
    watchingPresence = true;
    watchPresence(kiosk, welcome, reset, proposeComfort, receiveJersey);
  }
}
async function update() {
  let expired = false;
  try {
    updateTimer = null;
    const watchedSid = resumedSession ? sid : "";
    const next = await api("status?kiosk=" + kiosk, null, watchedSid);
    if (watchedSid && sid === watchedSid && next.session_valid === false) reset();
    const prev = state;
    if (next.kiosk !== kiosk) throw Error("kiosk mismatch");
    state = next;
    renderProfile(state, lang, t);
    statusFailures = 0;
    if (next.interactive && !next.live_llm && !next.alert) prepareDialogue();
    else if (prev?.interactive && !prev.live_llm && !prev.alert) closeDialogue();
    if (next.alert && next.alert !== prev?.alert) reset();
    $("help").disabled =
      $("signs").disabled =
      $("access").disabled =
      $("sound").disabled =
      $("demo").disabled =
        !!next.alert;
    $("normal").hidden = !!next.alert;
    $("alert").hidden = !next.alert;
    $("alertText").textContent = next.alert || "";
    if (next.alert) return ready();
    if (playback && prev?.voice_rate !== next.voice_rate)
      playback.playbackRate = (next.voice_rate / 100) * (slowVoice ? 0.82 : 1);
    if (!canApproach()) stopStandby();
    if (!next.auto_media || !next.voice || !next.vision || !hasSpeech(next)) {
      if (direct.borrow()) endConversation();
      direct.stop();
      micLabel();
    }
    if (!next.interactive || !next.vision) camera.stop();
    camera.allowScan(next.scan);
    if (prev && (hasSpeech(prev) !== hasSpeech(next) || prev.interactive !== next.interactive)) {
      voiceAccepted = false;
      endConversation();
      stopSpeech();
    }
    if (!next.voice && (audio || listening || playback || utterance)) {
      endConversation();
      stopSpeech();
      setAudio(false);
    }
    if (gesturePanel && (!next.vision || !next.gestures)) dismiss();
    if (signPanel && (!next.vision || prev?.interactive !== next.interactive)) closeSigns();
    if (jerseyKey(prev) !== jerseyKey(next) || (prev?.jersey_camera && !next.jersey_camera)) {
      if (!$("fanWelcome").hidden) cancelVoice();
      forgetFan();
    }
    if (supporter && !supporter.update(next, jerseyHint)) dismiss();
    if (
      (stopCamera || (!supporter && modal.classList.contains("scanMode"))) &&
      (!next.vision || (prev?.scan && !next.scan))
    )
      dismiss();
    // Le signal de présence stabilisé est indépendant du compteur brut.
    if (stopWelcome && !next.attention) reset();
    if (!prev) show("error");
    const changed =
      prev &&
      (next.busy !== prev.busy ||
        next.revision[0] !== prev.revision[0] ||
        next.source !== prev.source ||
        JSON.stringify(next.flights) !== JSON.stringify(prev.flights));
    renderStatus();
    if (
      boardingOptions &&
      (!currentBoardings(boardingOptions) ||
        next.source !== prev?.source ||
        JSON.stringify(next.flights) !== JSON.stringify(prev?.flights))
    ) {
      dismiss();
      respond(t("boardChanged"));
    }
    if (plan && changed) {
      // Un changement du panneau sans rapport avec ce trajet ne doit pas
      // effacer le QR ni redémarrer la visite.
      if (!routeFinish.pending() || (choice?.flight_code && !currentBoardings([plan.departure])) ||
          next.busy !== prev.busy || next.source !== prev.source || next.revision[0] !== prev.revision[0]) {
        routeFinish.cancel();
        refreshGuide();
      }
    }
    ready();
    if (!signing && !mediaRequested && next.interactive && next.auto_media && next.voice && next.vision && hasSpeech(next) && !document.hidden) {
      mediaRequested = true;
      direct.open();
    }
  } catch (error) {
    expired = error.status === 401;
    if (!expired && state?.interactive && ++statusFailures === 1) return;
    if (state) {
      state = null;
      reset();
    }
    $("resume").hidden = true;
    for (const id of ["scan", "clips", "services", "sport", "welcomeCam", "signs"]) $(id).disabled = true;
    $("flights").replaceChildren();
    show("error", t("offline"), true);
    if (expired || !$("startup").hidden) {
      $("startup").hidden = false;
      $("startup").dataset.failure = "true";
      $("loadingStatus").textContent = expired
        ? "Votre accès privé a expiré. Reconnectez-vous pour reprendre."
        : "La borne est momentanément indisponible. Nouvelle tentative automatique…";
      if (expired) $("startup").querySelector("a").textContent = "Se reconnecter";
    }
  } finally {
    // Une connexion expirée exige une action volontaire, sans boucle de 401.
    if (!expired) {
      if (state?.web_demo && document.hidden) {
        document.addEventListener("visibilitychange", update, { once: true });
      } else {
        updateTimer = setTimeout(update, state?.web_demo && !resumedSession && !statusFailures ? 30000 : 3000);
      }
    }
  }
}

// Une question, une alerte ou une annonce de vol restent prioritaires.

function silenceDirections() {
  if (directionVoice && (directionVoice === playback || directionVoice === utterance || directionVoice === conversation))
    cancelVoice();
  directionVoice = null;
}
function announceDirection(message, turn, afterTurn = false) {
  if (modal.open || (listening && !conversation) || conversation?.busy() || $("send").disabled ||
      document.hidden || state?.alert) return false;
  // Ne jamais couper la consigne du virage pour son rappel en ligne droite.
  if (afterTurn && (playback || utterance || conversation?.speaking())) return false;
  silenceDirections();
  if (playback || utterance) return false;
  const announce = () => {
    if (turn === "left" || turn === "right") robot.act(turn, 2100);
    say(message, null, "", turn);
    directionVoice = utterance || playback || (conversation?.speaking() ? conversation : null);
  };
  if (conversation) return conversation.guide(announce);
  announce();
  return true;
}
// La vue 3D ou le film prend tout l'écran ; le micro et l'arrêt restent en bas.
function widen(on) {
  if (on === document.body.hasAttribute("data-wide")) return;
  document.body.toggleAttribute("data-wide", on);
  $("wideView").setAttribute("aria-pressed", on);
  const text = $("wideView").querySelector("span");
  text.dataset.t = on ? "reduce" : "enlarge";
  text.textContent = $("wideView").title = t(text.dataset.t);
  $("wideView").setAttribute("aria-label", text.textContent);
  if (!on) $("wideView").scrollIntoView({ block: "nearest" });
}
$("wideView").onclick = () => widen(!document.body.hasAttribute("data-wide"));
document.addEventListener("keydown", event => { if (event.key === "Escape") widen(false); });
async function view(mode, resume) {
  cue.stop();
  silenceDirections();
  if (!plan) return;
  const film = plan.video;
  const simulated = plan.simulated && (!film || film.source === "simulation");
  if (mode === "film" && !film) mode = "map";
  currentView = mode;
  $("wideView").hidden = mode === "map";
  $("wideView").setAttribute("aria-label", t(document.body.hasAttribute("data-wide") ? "reduce" : "enlarge"));
  if (mode === "map") widen(false);
  // Traduire un plan statique en pleine confirmation ne démarre pas un
  // nouveau guidage. Seule une animation de la carte suspend la voix.
  routeFinish.view(mode, resume?.redraw);
  if (mode === "map" && resume?.redraw) present(false);
  else if (mode !== "map") present(mode !== "film" || !resume?.paused);
  releaseFilm();
  const open = mode === "tour";
  const stamp = ++tourVersion;
  stopTour?.();
  stopTour = null;
  $("tour").replaceChildren();
  $("tour").hidden = !open;
  $("map").hidden = mode !== "map";
  $("tourTab").setAttribute("aria-pressed", open);
  $("planTab").setAttribute("aria-pressed", mode === "map");
  $("filmTab").setAttribute("aria-pressed", mode === "film");
  const directions = showDirections(
    plan.steps,
    lang,
    (node) => node.startsWith("gate.") ? t("gate") + " " + station(node) : station(node),
    announceDirection,
    silenceDirections,
  );
  let walker;
  function report(index, turn, playing, shot) {
    if (stamp !== tourVersion || !plan) return;
    if (open) present(playing);
    const finished = !playing && (open ? shot?.arrival === 1 : $("film").querySelector("video")?.ended);
    directions(index, turn, playing, finished, shot);
    if (!shot) return;
    if (!walker) {
      walker = mountWalker(open ? $("tour").querySelector(".tourScene") : $("film"), !open);
      stopWalker = walker.stop;
    }
    walker.draw(shot, turn);
  }
  if (mode === "film") {
    let sync;
    if (film.source === "simulation") {
      try {
        const { filmCues } = await import("/tour/tour.js");
        if (stamp !== tourVersion || !plan) return;
        sync = filmCues(plan.steps, report, $("film"), lang, simulated);
      } catch {
        // Le film contient déjà des indications incrustées.
        if (stamp !== tourVersion || !plan) return;
      }
    }
    $("film").hidden = $("replay").hidden = false;
    stopFilm = playFilm(
      $("film"),
      film,
      t("film") + " · " + $("destination").textContent,
      () => {
        if (stamp !== tourVersion || !plan) return;
        plan.video = null;
        $("filmTab").hidden = true;
        view("map");
        show("error", t("noFilm"), true);
      },
      $("replay"),
      t,
      resume,
      sync,
      playing => { if (stamp === tourVersion && plan) present(playing); },
    );
    return;
  }
  if (!open) return;
  try {
    const { mountTour } = await import("/tour/tour.js");
    if (stamp === tourVersion && plan) {
      stopTour = mountTour($("tour"), plan, lang, report, resume, simulated);
      if (!stopTour.position) present(false);
    }
  } catch {
    if (stamp === tourVersion) {
      view("map");
      show("error", t("noTour"), true);
    }
  }
}
function selection(p = plan) {
  return { PAUSE_SELECTED: "coffee", SHOP_SELECTED: "shop", STAY_SELECTED: "stay" }[p?.advice];
}

function recommendation(p) {
  if (p.timing === "LATE") return t("LATE");
  if (p.can_wait)
    return t(
      p.advice === "PAUSE_OPTION" && !commerce.declined() && invitations < 2
        ? "EARLY"
        : "earlyWait",
    );
  if (p.leave_by) return t("STAY_SELECTED").replace("{time}", time(p.leave_by));
  return t(p.advice);
}

function departureSummary(p) {
  // Sur un trajet direct, la première indication donne déjà la durée totale.
  const parts = [$("destination").textContent];
  if (p.duration_min !== p.steps[0].minutes) parts.push(mins(p.duration_min));
  return [...parts, $("firstStep").textContent].join(". ");
}

function speakGuide(detail = "") {
  const p = plan;
  if (conversation || direct.borrow() || (handsFree && zone === "near" && !suspended)) {
    // En mode tactile, la voix locale peut annoncer le trajet avant la reprise
    // du micro. Garder la même première consigne qu’en conversation.
    // Le premier virage est annoncé pendant le tracé.
    const first = p.steps[0];
    const destination = $("destination").textContent;
    const direction = t(first.turn) + (first.to === p.gate_id ? "" : " · " + station(first.to));
    const instruction = { left: "tournez à gauche", right: "tournez à droite",
      straight: "continuez tout droit", backTurn: "faites demi-tour" }[first.turn];
    const brief = lang === "fr" && instruction
      ? [detail || destination, "Pour commencer, " + instruction +
          (first.to === p.gate_id ? "" : " vers le panneau « " + station(first.to) + " »"),
         "Comptez " + p.duration_min + (p.duration_min > 1 ? " minutes" : " minute") + " de marche"]
      : [detail || destination, direction, mins(p.duration_min)];
    if (p.advice !== "SERVICE") {
      if (p.advice === "PAUSE_OPTION") invitations++;
      brief.push(recommendation(p));
    }
    const warm = warmStart && !["TIGHT", "LATE"].includes(p.timing) ? acceptedLine(lang) + " " : "";
    warmStart = false;
    return say(warm + brief.map(part => part.replace(/[.]$/, "")).join(". "), null, "", first.turn);
  }
  if (p.advice === "SERVICE" && $("map").classList.contains("tracing"))
    return say(recommendation(p), null, "", "service");
  const canInvite = !selection() && !commerce.declined() && invitations < 2;
  const invite = p.offer && canInvite ? " " + t("invite") : "";
  const message = recommendation(p) + invite;
  if (canInvite && (invite || p.advice === "PAUSE_OPTION") && audio && state?.voice) invitations++;
  const directions = departureSummary(p);
  // Les annonces enregistrées sont réservées aux scénarios qu'elles décrivent.
  const line =
    p.timing === "LATE"
      ? "late"
      : p.timing === "TIGHT"
        ? "tight"
        : invite && p.advice === "PAUSE_OPTION"
          ? "early"
          : p.advice === "PAUSE_OPTION" && !p.offer && canInvite
            ? "coffee"
            : null;
  say(message + " " + directions, line, directions, p.steps[0]?.turn);
}

function renderOptions(p) {
  const selected = selection();
  const warning = p.timing === "TIGHT" || p.timing === "LATE";
  const advice = $("advice");
  advice.dataset.timing = p.timing || "";
  show("advice", recommendation(p), warning);
  if (p.reserve_min) {
    advice.append(element("small", t("reserve") + " · " + mins(p.reserve_min)));
  }
  $("coffee").hidden = !["PAUSE_OPTION", "PAUSE_SELECTED"].includes(p.advice);
  $("coffee").querySelector("span").textContent = t(
    selected === "coffee" ? "removeCoffee" : "addCoffee",
  );
  $("stay").hidden = !p.can_wait && selected !== "stay";
  $("stay").querySelector("span").textContent = t(selected === "stay" ? "changeMind" : "stay");
  $("shop").hidden = !p.offer;
  $("discount").textContent = p.offer ? "−" + p.offer.discount_percent + " %" : "";
  if (p.discovery && p.offer && !selected && !commerce.declined())
    advice.append(element("small", t("discovery")));
  commerce.options(p);
  $("shopAction").textContent = t(selected === "shop" ? "removeShop" : "visitShop");
}

function renderGuide(preferred, announceCoupon = false, resume) {
  const p = plan,
    f = byCode(choice.flight_code);
  $("home").hidden = true;
  $("guideAvatar").append($("stageSlot"));
  $("guide").hidden = false;
  $("code").textContent = f ? t(f.city) + " · " + f.code : t("services");
  $("destination").textContent = f
    ? t("gate") + " " + station(p.gate_id)
    : p.gate_id.startsWith("gate.")
      ? t("gate") + " " + station(p.gate_id)
      : service(p.gate_id);
  const fields = [
    ["duration", mins(p.duration_min)],
    [p.leave_by ? "arrivalNow" : "arrival", time(p.arrival_at)],
  ];
  if (f)
    fields.push(
      ["boarding", time(p.boarding_at)],
      ["margin", (p.margin_min > 0 ? "+" : "") + mins(p.margin_min)],
    );
  $("stats").replaceChildren(
    ...fields.map(([key, v]) => {
      const line = element("div");
      const dd = element("dd");
      const value = element("bdi", v);
      // En arabe, lire le nombre avant l’unité et garder le signe avec les chiffres.
      value.dir = "auto";
      if (key === "margin" && (lang === "ar" || lang === "ma") && /^[+-]\d/.test(v)) {
        const [amount, unit] = v.split(" ");
        const number = element("bdi", amount);
        number.dir = "ltr";
        value.dir = "rtl";
        value.replaceChildren(number, " " + unit);
      }
      dd.append(value);
      line.append(element("dt", t(key)), dd);
      return line;
    }),
  );
  renderOptions(p);
  $("resume").hidden = true;
  $("move").hidden = !state.handoff || kiosk === "B03" || !!savedCode ||
    (!f && (!choice.poi || choice.poi === "node.checkin"));
  if (p.continuation) show("continuation", t(p.continuation));
  const shop = selection() === "shop" && p.offer?.stop;
  const stop = shop || (selection() === "coffee" && "poi.cafe");
  const stopLabel = shop ? t("shopStop") : t("poi.cafe");
  const atShop = shop && p.node_ids[0] === shop;
  renderMap(
    $("map"),
    p,
    (node) => (node === shop ? stopLabel : station(node)),
    atShop ? kiosk + " · " + p.offer.shop : kiosk,
    state.orientation,
    () => view("map"),
  );
  const steps = [];
  for (const s of p.steps) {
    if (s.from === stop) steps.push(element("li", stopLabel + " · " + mins(p.pause_min), "pause"));
    steps.push(element("li", t(s.turn) + " · " + station(s.to) + " · " + mins(s.minutes)));
  }
  $("steps").replaceChildren(...steps);
  const first = p.steps[0];
  $("firstTurn").dataset.turn = first.turn;
  $("firstStep").textContent = atShop
    ? steps[0].textContent
    : t(first.turn) + " · " + station(first.to) + " · " + mins(first.minutes);
  $("firstTurn").querySelector("i").hidden = !!atShop;
  $("mobility").hidden = !accessible;
  if (p.video?.source === "simulation") prepareWalker();
  $("filmTab").hidden = !p.video;
  $("seconds").textContent = p.video ? p.video.duration_s + " s" : "";
  $("tourTab").hidden = first.turn === "backTurn";
  const started = performance.now();
  const currentInput = interaction;
  commerce.render({
    p,
    lang,
    request,
    openRoute: () => {
      pauseGuidance();
      routeFinish.open();
    },
    say,
    announceCoupon: () =>
      announceCoupon &&
      !listening &&
      !commerce.declined() &&
      plan === p &&
      interaction === currentInput &&
      performance.now() - started < 2200,
    onCoupon: (message) =>
      message
        ? say(
            message,
            "coupon",
            departureSummary(p),
          )
        : speakGuide(),
    dialog,
    dismiss,
    content,
    element,
  });
  cue.start({
    plan: p,
    preferred,
    resume,
    atShop,
    shop,
    seconds: p.coupon ? 0 : state.arrow_seconds,
    size: state.arrow_size,
  });
}
function refreshGuide() {
  clearTimeout(refresh);
  if (!plan) return;
  if ($("send").disabled || modal.open || (listening && $("mic").dataset.phase !== "listening") ||
      conversation?.busy() || routeFinish.pending()) {
    // Ne pas laisser une carte périmée derrière une demande prioritaire.
    if (choice?.flight_code && !currentBoardings([plan.departure])) {
      clearPlan();
      choice = null;
      show("error", t("boardChanged"), true);
    } else refresh = setTimeout(refreshGuide, 500);
    return;
  }
  navigate(choice, selection(), { automatic: true });
}
async function navigate(target, activity, { automatic = false, detail = "", resumed } = {}) {
  const ticket = ++turn;
  navigating = ticket;
  if (!automatic || !conversation || !listening) {
    stopSpeech();
    robot.act("idle");
  }
  const priorGate = automatic && plan?.gate_id;
  const priorTiming = automatic && plan?.timing;
  const prior = automatic && plan;
  const priorView = currentView;
  // La carte périmée et le lecteur sont retirés avant la requête, même en pause.
  const video = prior && priorView === "film" && $("film").querySelector("video");
  const position = video && video.readyState >= 1
    ? { time: video.currentTime, paused: video.paused || video.ended, ended: video.ended }
    : null;
  const tourPosition = prior && priorView === "tour" && stopTour?.position?.();
  const started = performance.now();
  clearPlan();
  present(true);
  show("error");
  show("reply");
  if (!automatic) { closePanels(); dismiss(); }
  $("comfortOffer").hidden = true;
  suggestedShop = false;
  $("send").disabled = false;
  try {
    if (!state || state.alert) throw Error("status");
    if (target.flight_code && !target.flight_id) {
      const f = byCode(target.flight_code);
      if (!usable(f)) throw Error("flight");
      target = { ...target, flight_id: f.id };
    }
    const data = await request("route", {
      ...target,
      busy: detour || state.busy,
      coffee: activity === "coffee",
      shop: activity === "shop",
      stay: activity === "stay",
      accessible,
    });
    if (ticket !== turn) return;
    const p = data.payload;
    const from = origins[kiosk];
    const flight = byCode(target.flight_code);
    const expected = target.poi || flight?.gate_id;
    let refreshIn = 55000, validityRemaining;
    if (target.flight_code && data.source === "fids") {
      const validity = Date.parse(data.valid_until) - Date.parse(data.as_of);
      validityRemaining = validity - (performance.now() - started);
      if (!Number.isFinite(validityRemaining) || validityRemaining <= 0) throw Error("expired");
      refreshIn = Math.min(refreshIn, Math.max(0, validityRemaining - 1500));
      if (refreshIn < 500) throw Error("expired");
    }
    if (
      data.decision !== "GUIDE" ||
      data.graph_version !== "terminal-demo-v2" ||
      (target.flight_code &&
        (!usable(flight) ||
          flight.id !== target.flight_id ||
          p.flight_id !== target.flight_id ||
          Date.parse(flight.boarding_at) !== Date.parse(p.boarding_at))) ||
      p.gate_id !== expected ||
      !p.steps?.length ||
      p.node_ids[0] !== from ||
      p.node_ids.at(-1) !== expected ||
      p.steps.length !== p.node_ids.length - 1 ||
      !p.steps.every(
        (s, i) =>
          s.from === p.node_ids[i] && s.to === p.node_ids[i + 1] && (!accessible || s.step_free),
      )
    ) {
      throw Error("invalid guidance");
    }
    orientPlan(p, state.orientation || 0);
    p.simulated = data.source === "simulation";
    plan = p;
    direct.refresh();
    if (resumed) {
      // Le réseau de circulation peut changer entre la reprise et le calcul du trajet.
      const unchanged = resumed.on_path && resumed.remaining_nodes?.length === p.node_ids.length &&
        resumed.remaining_nodes.every((node, i) => node === p.node_ids[i]);
      p.continuation = resumed.gate_id && resumed.gate_id !== expected ? "gateChanged" :
        unchanged && resumed.gate_id === expected && p.timing !== "LATE" ? "onPath" : "newPath";
    }
    if (target.flight_code) plan.departure = flight;
    if (target.flight_code && data.source === "fids") {
      // Une fenêtre modale ou le QR peuvent différer le rafraîchissement,
      // jamais prolonger la validité d’une porte.
      flightExpiry = setTimeout(() => {
        if (plan !== p) return;
        clearPlan();
        choice = null;
        show("error", t("boardChanged"), true);
      }, validityRemaining);
    }
    choice = target;
    // Ne reprendre le film que si le passage et les consignes sont toujours valides.
    const samePath = prior && priorGate === p.gate_id &&
      prior.steps[0].turn === p.steps[0].turn &&
      JSON.stringify(prior.edge_ids) === JSON.stringify(p.edge_ids);
    const resume = samePath && position && priorTiming === p.timing &&
      prior.advice === p.advice && p.video && prior.video?.url === p.video.url &&
      prior.video.source === p.video.source && prior.video.duration_s === p.video.duration_s
      ? position : null;
    // Ne jamais redémarrer une visite à zéro sur une actualisation.
    const preferred = (priorView === "film" && !resume || priorView === "tour" && !tourPosition)
      ? "map" : priorView;
    renderGuide(samePath ? preferred : undefined, !automatic && !!p.coupon,
      samePath ? (resume || tourPosition) : null);
    if (resumed) drawVisitor();
    else if (!automatic) saveVisitor();
    const gateChanged = priorGate && priorGate !== p.gate_id;
    const urgent = p.timing === "TIGHT" || p.timing === "LATE";
    const withdrawn = activity && activity !== selection();
    if (gateChanged) show("reply", t("gateChanged"));
    else if (withdrawn) show("reply", t("skipBreak"));
    if (!automatic) {
      $("destination").focus({ preventScroll: true });
      window.scrollTo(0, 0);
      if (resumed) {
        const lead = p.timing === "LATE" && p.continuation !== "gateChanged" ? "" : t(p.continuation);
        say([lead, urgent ? recommendation(p) : "", $("destination").textContent, $("firstStep").textContent]
          .filter(Boolean).join(" · "), null, "", p.steps[0].turn);
      } else if (!p.coupon) speakGuide(detail);
    } else if (gateChanged) {
      say(
        [
          t("gateChanged"),
          $("destination").textContent,
          recommendation(p),
          $("firstStep").textContent,
        ].join(". "),
      );
    } else if (withdrawn || (urgent && priorTiming !== p.timing)) {
      speakGuide();
    }
    refresh = setTimeout(() => {
      if (data.source === "simulation" && routeFinish.pending()) refresh = setTimeout(refreshGuide, 20000);
      else refreshGuide();
    }, refreshIn);
  } catch (e) {
    if (ticket !== turn) return;
    clearPlan();
    choice = null;
    problem(e, "blocked");
  } finally {
    if (navigating === ticket) {
      navigating = null;
      if (!plan) present(false);
      resumeDirect();
    }
  }
}
function currentBoardings(options) {
  return options.every((f) => {
    const current = byCode(f.code);
    return (
      usable(current) && ["id", "city", "boarding_at", "gate_id"].every((k) => current[k] === f[k])
    );
  });
}
function askDestination(answer) {
  clearPlan();
  choice = null;
  show("reply");
  const options = answer.departure_options;
  if (options && !currentBoardings(options)) return respond(t("boardChanged"));
  if (conversation) {
    // Le passager peut choisir à voix haute au lieu de quitter le dialogue.
    const holder = $("voiceChoices");
    holder.replaceChildren();
    const add = (text, target) => {
      const option = element("button", text, "minor");
      option.type = "button";
      option.onclick = () => {
        endConversation(true);
        holder.hidden = true;
        navigate(target);
      };
      holder.append(option);
    };
    if (options) {
      for (const f of options) add([t(f.city), f.code, boardingTime(f.boarding_at)].join(" · "),
        { flight_code: f.code, flight_id: f.id });
    } else {
      for (const id of answer.choices) add(service(id), { poi: id });
    }
    holder.hidden = false;
    return respond(answer.message);
  }
  dialog(options ? "nextBoarding" : "services");
  content.append(element("p", answer.message));
  if (options) {
    boardingOptions = options;
    for (const f of options) {
      const label = [boardingTime(f.boarding_at), f.code, t(f.city), f.gate_id.slice(5)].join(
        "  ·  ",
      );
      const row = action(label, () => navigate({ flight_code: f.code, flight_id: f.id }));
      row.dataset.boarding = f.code;
      row.dir = "ltr";
    }
  } else {
    for (const id of answer.choices) {
      action(service(id), () => navigate({ poi: id })).dataset.service = id;
    }
  }
  say(answer.message);
}
function assist(kind, message, intent) {
  // L’aide doit pouvoir interrompre une recherche ou un trajet en cours.
  ++turn;
  $("send").disabled = false;
  show("reply");
  $("comfortOffer").hidden = true;
  dialog(intent === "police" || intent === "security" ? intent : kind || "help");
  if (!state || state.web_demo || state.profile === "passenger") {
    content.append(element("strong", t("kiosk") + " " + kiosk, "helpKiosk"));
    if (message) content.append(element("p", message));
    content.append(element("p", t("webHelp"), "warning"));
    say(message || t("webHelp"));
    if (!kind) {
      for (const item of ["lost_child", "medical", "police", "staff"]) {
        action(t(item), () => {
          dismiss();
          ask(t(item));
        });
      }
    }
    return;
  }
  const location = t("kiosk") + " " + kiosk;
  content.append(element("strong", location, "helpKiosk"));
  if (message) {
    content.append(element("p", message));
    say(message);
  } else {
    content.append(element("p", t("assist")));
    say(location + ". " + t("assist"));
  }
  for (const item of kind ? [kind] : ["lost_child", "medical", "staff"]) {
    action(t(kind ? "helpTest" : item), async (e) => {
      const version = dialogVersion;
      const button = e.currentTarget;
      if (item === "lost_child" || item === "medical") {
        clearPlan();
        choice = null;
      }
      button.disabled = true;
      try {
        const out = await request("assist", { kind: item });
        if (version !== dialogVersion) return;
        // Confirmer d'abord ce qui compte pour le passager : la demande est
        // partie et il doit rester là. La mention de démo vient ensuite.
        // Face à un incendie ou un colis suspect, il faut s'éloigner :
        // ne jamais demander de rester près de la borne.
        const stay = intent === "security" ? "" : t("stayNear");
        content.replaceChildren(
          element("strong", location, "helpKiosk"),
          element("p", t("sent") + " " + out.reference, "helpSent"),
          ...(stay ? [element("p", stay, "helpStay")] : []),
          element("p", message || t("assist")),
          element("p", t("notSent"), "warning"),
        );
        say(t("sent") + " " + out.reference + ". " + (stay ? stay + " " : "") + t("notSent"));
      } catch (err) {
        button.disabled = false;
        if (version === dialogVersion) problem(err);
      }
    });
  }
}
function pauseGuidance() {
  present(false);
  routeFinish.cancel();
  cue.stop();
  document.querySelector("#film video")?.pause();
  stopTour?.pause?.();
}
async function ask(text, spoken = false, signal, started, expected) {
  routeFinish.cancel();
  if (!text) return;
  if (listening) stopSpeech();
  if (!spoken) {
    displayTranscript();
    endConversation(true);
  }
  show("voiceStatus");
  silenceDirections();
  $("comfortOffer").hidden = true;
  if (plan && choice?.flight_code) {
    const words = text
      .trim()
      .toLocaleLowerCase()
      .replace(/[!.,?؟]+$/u, "");
    const noCoffee =
      /^(pas de caf[ée]|non au caf[ée]|no coffee|sin caf[eé]|ما بغيتش قهوة|لا قهوة)$/u.test(words);
    const noThanks = /^(non( merci)?|no( thanks| gracias)?|لا( شكرا)?|باراكا)$/u.test(words);
    if (
      noCoffee &&
      plan.offer &&
      !selection() &&
      !commerce.declined() &&
      !suggestedShop &&
      invitations < 2
    ) {
      pauseGuidance();
      $("question").value = "";
      invitations++;
      suggestedShop = true;
      robot.act("present");
      show("reply", t("shopping"));
      say(t("shopping"), "shopping");
      return;
    }
    if (noCoffee || noThanks) {
      $("question").value = "";
      if (!plan.can_wait && !selection()) {
        speakGuide();
        return;
      }
      commerce.decline();
      return navigate(choice, selection() ? undefined : "stay");
    }
    if (suggestedShop && plan.offer && /^(oui|yes|si|sí|نعم|واخا)$/u.test(words)) {
      $("question").value = "";
      return navigate(choice, "shop");
    }
  }
  const ticket = ++turn;
  stopSpeech();
  robot.act("think");
  show("reply", t("waiting"));
  show("error");
  $("question").value = "";
  $("send").disabled = true;
  try {
    let lead, firstVoice;
    const begin = (first, language) => {
      if (ticket !== turn || signal?.aborted) return;
      lead = first;
      if ($("turnCue").hidden) robot.act("heart", 1600);
      show("reply", first);
      say(first, null, "", undefined, language);
      firstVoice = utterance;
      started?.();
    };
    // Avec Realtime, une seule synthèse pour la réponse écrite complète.
    // Deux response.create consécutifs interrompraient la première phrase.
    const streamLead = state?.interactive && (!spoken || continuous) && voiceMode !== "live";
    // Exécuter dans la langue de la proposition validée, y compris si la
    // transcription a utilisé un indice acoustique absent du texte seul.
    const answer = await request("ask", { text, lang: expected?.lang || conversationLanguage() || lang,
      language_mode: expected ? "fixed" : languageMode() }, streamLead ? begin : null, signal);
    if (ticket !== turn || signal?.aborted) return;
    // Entre le récapitulatif et le oui, les vols et le contexte peuvent changer.
    // Ne jamais lancer un autre trajet en utilisant la confirmation précédente.
    if (expected && !answer.assist && ["intent", "poi", "flight_code", "accessible"].some(
      key => (expected[key] ?? null) !== (answer[key] ?? null))) {
      robot.act("idle");
      respond(t(expected.flight_code ? "boardChanged" : "correctVoice"));
      return;
    }
    if (answer.dialogue) {
      await refineReply(answer, signal);
      if (ticket !== turn || signal?.aborted) return;
    }
    if (!expected) recognizeLanguage(answer);
    if (answer.agent === "welcome") {
      // Un merci ou une salutation préserve aussi bien la lecture que la pause.
      if (answer.lang !== lang) translate(answer.lang, true);
      const bye = answer.intent === "goodbye";
      if (bye) {
        forgetDialogue();
        if (handsFree) autoMuted = true;
        const farewell = detachFarewell(answer.message);
        direct.stopAudio();
        displayTranscript();
        endConversation();
        if (farewell) {
          stopFarewell = farewell;
          show("reply", answer.message);
          if ($("turnCue").hidden) robot.act("wave");
          return;
        }
      }
      if ($("turnCue").hidden)
        robot.act(bye || answer.intent === "welcome" ? "wave" : "heart", 1600);
      if (lead === answer.message) return;
      if (lead && answer.message.startsWith(lead + " ")) {
        const rest = answer.message.slice(lead.length).trim();
        const continueReply = () => {
          if (ticket !== turn || signal?.aborted) return;
          show("reply", answer.message);
          say(rest, null, "", undefined, answer.lang);
        };
        if (firstVoice && utterance === firstVoice) {
          const done = firstVoice.onend;
          firstVoice.onend = () => {
            if (utterance !== firstVoice) return;
            done();
            continueReply();
          };
          // Si le navigateur ne signale jamais la fin, le texte reste lisible.
          setTimeout(() => {
            if (ticket === turn && !signal?.aborted && $("reply").textContent === lead)
              show("reply", answer.message);
          }, 2200);
        } else continueReply();
      } else {
        show("reply", answer.message);
        say(answer.message, null, "", undefined, answer.lang);
      }
      return;
    }
    pauseGuidance();
    if (answer.agent === "guardrails" || answer.assist) show("voiceStatus");
    if (answer.lang !== lang) translate(answer.lang, true);
    robot.act("idle");
    if (answer.accessible) {
      accessible = true;
      $("access").setAttribute("aria-pressed", "true");
      renderStatus();
    }
    if (answer.intent === "scan_ticket") {
      show("reply");
      return inviteScan(!!state.match && /ticket|match|partido|entrada|ماتش|مباراة/iu.test(text));
    }
    if (answer.intent === "match" && state?.match) {
      show("reply");
      return showMatch();
    }
    if (answer.intent === "leisure_choice" && plan?.advice === "TIGHT") {
      show("reply");
      speakGuide();
      return;
    }
    if (answer.intent === "step_free" && plan) return navigate(choice, selection());
    if (answer.choices?.length || answer.departure_options?.length) return askDestination(answer);
    if (answer.assist) {
      choice = null;
      clearPlan();
      assist(answer.assist, answer.message, answer.intent);
      return;
    }
    const pharmacyFallback = answer.intent === "pharmacy" && answer.poi === "poi.help";
    if (pharmacyFallback && !expected) {
      clearPlan();
      choice = null;
      show("reply");
      dialog("voicePharmacy");
      content.append(element("p", answer.message));
      action(t("toDesk"), () => navigate({ poi: "poi.help" }), "major");
      action(t("no"), dismiss, "minor");
      say(answer.message);
      return;
    }
    if (answer.flight_code || answer.poi) {
      const activity = ["coffee", "shop", "stay"].find((option) => answer[option]);
      if (answer.stay && /non merci|no thanks|no gracias|لا شكرا/iu.test(text)) commerce.decline();
      const keepStop = ["timing", "repeat_route", "status", "identified"].includes(answer.intent)
        && answer.flight_code && choice?.flight_code === answer.flight_code;
      const detail = answer.service_label || answer.intent === "status" ? answer.message : "";
      const pending = navigate(
        answer.poi ? { poi: answer.poi } : { flight_code: answer.flight_code },
        keepStop ? selection() : activity, { detail },
      );
      const current = turn;
      await pending;
      if (turn !== current || !plan) return;
      if (!activity && !pharmacyFallback && !["identified", "timing"].includes(answer.intent))
        show("reply", answer.message);
      if (detail && !conversation) say(detail + " " + $("firstStep").textContent);
    } else {
      if (answer.agent === "flight" || answer.intent === "already_here") {
        clearPlan();
        choice = null;
      }
      if (answer.intent === "flight" && state?.vision && state.scan) {
        // Le numéro ou la destination suffisent. Une demande vague ne vaut
        // jamais accord pour accéder à la caméra du lecteur.
        respond(t("offerScan"));
        $("scan").classList.add("suggestScan");
      } else respond(answer.message);
    }
  } catch (e) {
    if (ticket === turn && !signal?.aborted) {
      robot.act("idle");
      show("reply");
      problem(e);
    }
  } finally {
    if (ticket === turn) $("send").disabled = false;
  }
}
$("ask").onsubmit = (e) => {
  e.preventDefault();
  const text = $("question").value.trim();
  $("question").blur();
  ask(text).finally(resumeDirect);
};
// Le scanner attend toujours une confirmation explicite. La reconnaissance externe reste ponctuelle.
function listen(confirmFlight = null) {
  if (signing) return;
  if (listening) {
    stopSpeech();
    show("reply");
    return;
  }
  const feedback = confirmFlight ? "modalNotice" : "voiceStatus";
  const realtimeOnly = !confirmFlight && !state?.transcription && hasSpeech(state);
  const local = !!state?.transcription || realtimeOnly;
  if ((!local && !Recognition) || !state?.voice || (state.web_demo && !state.interactive)) {
    show(feedback, t("voiceUnavailable"));
    return;
  }
  if (presenting || (handsFree && (zone !== "near" || suspended))) return;
  if (!voiceAccepted) {
    dialog("speak");
    content.append(element("p", t(local ? (state.realtime ? "liveAudio" : "privateVoice") : "voiceNotice")));
    if (local && !confirmFlight) content.append(element("p", t("checkNotice")));
    const follow = local && !confirmFlight && !realtimeOnly && option("followUp", "followUp", true);
    const voiceChoice = follow && voiceSelector();
    action(
      t("listen"),
      () => {
        if (follow) continuous = follow.checked;
        if (voiceChoice) preferredVoice = voiceChoice.value || undefined;
        dismiss();
        voiceAccepted = true;
        if (!soundSuppressed) setAudio(true);
        listen(confirmFlight);
      },
      "major",
    );
    return;
  }
  if (realtimeOnly) continuous = true;
  if (local && !confirmFlight) return startConversation();
  pauseGuidance();
  stopSpeech();
  try {
    let input;
    const fail = (key) => {
      if (speech !== input) return;
      stopSpeech();
      endConversation();
      show(feedback, t(typeof key === "string" ? key : "voiceUnavailable"), true);
    };
    const progress = (key) => {
      if (speech !== input) return;
      show(feedback, t(key));
      if (key === "transcribing") robot.act("think");
    };
    const result = (question, _preview, { uncertain = false } = {}) => {
      if (speech !== input) return;
      stopSpeech();
      show(feedback);
      if (isNoise(question) || uncertain)
        return show(feedback, t(confirmFlight ? "repeatConfirm" : "noSpeech"), true);
      if (!confirmFlight) {
        displayTranscript(question);
        return ask(question, true);
      }
      const decision = spokenDecision(question);
      if (decision === "yes") confirmFlight();
      else if (decision === "no" || decision === "stop") dismiss();
      else show(feedback, t("repeatConfirm"));
    };
    if (local) {
      input = microphone(session, lang, progress, result, fail, direct.borrow());
    } else {
      input = new Recognition();
      input.lang = locale();
      input.interimResults = input.continuous = false;
      input.onerror = input.onend = fail;
      input.onresult = (e) => {
        const { transcript, confidence } = e.results[0][0];
        result(transcript.trim(), null, { uncertain: confidence > 0 && confidence < .55 });
      };
    }
    speech = input;
    listening = true;
    robot.act("listen");
    $("mic").setAttribute("aria-pressed", "true");
    micLabel();
    if (!local) progress("listening");
    listenTimeout = setTimeout(fail, local ? LISTEN_MS + 10000 : LISTEN_MS);
    if (local) input.start({ confirmation: !!confirmFlight,
      focus: handsFree ? proximity.focus : state?.preview_focus ? personal.focus : null });
    else input.start();
  } catch {
    stopSpeech();
    endConversation();
    show(feedback, t("voiceUnavailable"));
  }
}
$("mic").onclick = () => {
  if (signing) return;
  if (waitingDevice && waitingDevice === direct.borrow()) return greetPersonal();
  if (conversation || (direct.borrow() && !speech)) {
    if (handsFree) autoMuted = true;
    endConversation();
    direct.stopAudio();
    micLabel();
    displayTranscript();
    return;
  }
  if (handsFree && (suspended || zone !== "near")) return;
  autoMuted = false;
  listen();
};
$("sound").onclick = () => {
  if (signing) return;
  if (stopFarewell) return cancelVoice();
  if (conversation) cancelVoice();
  else stopSpeech();
  soundSuppressed = audio;
  setAudio(!audio);
  if (!audio || conversation) return;
  if (plan && !$("wayfinding").hidden) say($("guidanceText").textContent);
  else if (plan) speakGuide();
  else if ($("reply").textContent) say($("reply").textContent);
  else {
    robot.act("wave");
    say(t("greet"), "greet");
  }
};
$("help").onclick = () => assist();
// Fermer le viseur libère la caméra. Le silence persiste pendant le guidage
// et le QR. Seule une action explicite peut ensuite rouvrir le micro.
function closeSigns() {
  signPanel?.close();
  signPanel = null;
  if ($("signDialog").open) $("signDialog").close();
}
function setSigning(enabled) {
  signing = soundSuppressed = enabled;
  voiceAccepted = false;
  setAudio(false);
  document.body.toggleAttribute("data-signing", enabled);
  $("signMode").hidden = !enabled;
  $("signs").setAttribute("aria-pressed", enabled);
  drawZone();
}
function leaveSigns() {
  closeSigns();
  signLanguage = "mosl";
  setSigning(false);
}
$("exitSigns").onclick = leaveSigns;
$("signs").onclick = () => {
  if (!state?.vision || state.alert || document.hidden || signPanel || (state.web_demo && !state.interactive)) return;
  mediaRequested = true;
  setSigning(true);
  clearTimeout(resumeTimer);
  clearTimeout(reconnectTimer);
  direct.cancel();
  endConversation();
  stopSpeech();
  camera.stop();
  const shared = suspendStandby("user") || direct.releaseVideo("user");
  stopStandby();
  direct.stop();
  personal.stop();
  ++turn;
  if ($("send").disabled) show("reply");
  $("send").disabled = false;
  displayTranscript();
  show("voiceStatus");
  pauseGuidance();
  closePanels();
  dismiss();
  signPanel = openSigns({
    t, lang, shared, pois: state.pois, interact, onClose: closeSigns,
    language: signLanguage, setLanguage(value) { signLanguage = value; },
    select(id) {
      closeSigns();
      if (!signing || state.alert || document.hidden) return;
      if (id === "write") {
        $("question").focus();
        $("question").scrollIntoView({ block: "center" });
      } else if (id === "help") assist();
      else if (id === "flights") {
        if (!$("departures").hidden && $("departures").getAttribute("aria-expanded") !== "true") $("departures").click();
        $("flightBoard").focus({ preventScroll: true });
        $("flightBoard").scrollIntoView({ block: "start" });
      } else if (id === "elevator" || id === "services") {
        if (id === "elevator") {
          accessible = true;
          $("access").setAttribute("aria-pressed", "true");
        }
        $("services").click();
        if (id === "elevator") notice("signAccessible");
      } else if (state.pois.some(p => p.id === id)) navigate({ poi: id });
      else $("services").click();
    },
  });
};
$("gestures").onclick = () => {
  if (!state?.gestures || !state.vision) return;
  const buttons = plan ? ["coffee", "shop", "stay", "back"] : ["scan", "services"];
  const options = buttons
    .filter((id) => !$(id).hidden && !$(id).disabled)
    .slice(0, 2)
    .map((id) => ({
      id,
      label: id === "shop" ? $("shopAction").textContent : $(id).textContent.trim(),
    }));
  if (!options.length) return;
  dialog("gestures");
  gesturePanel = openGestures({
    content,
    lang,
    say,
    options,
    onSelect: (id) => {
      dismiss();
      if (!$(id).hidden && !$(id).disabled) $(id).click();
    },
  });
};
$("comfortYes").onclick = () => {
  $("comfortOffer").hidden = true;
  stopSpeech();
  accessible = slowVoice = true;
  document.documentElement.classList.add("large", "contrast", "seated");
  $("access").setAttribute("aria-pressed", "true");
  renderStatus();
  show("reply", t("accessible"));
  say(t("accessible"), "routeAccess");
};
$("comfortNo").onclick = () => {
  $("comfortOffer").hidden = true;
  stopSpeech();
};
function suggestComfort(cameraGreeting = false) {
  if (
    !state?.comfort ||
    (sid && !cameraGreeting) ||
    plan ||
    assistanceEnabled() ||
    modal.open ||
    state.alert ||
    document.hidden ||
    listening ||
    $("question").value
  )
    return;
  if (playback || utterance) {
    comfortTimer = setTimeout(() => suggestComfort(cameraGreeting), 250);
    return;
  }
  comfortEligible = false;
  hideFan();
  $("comfortOffer").hidden = false;
  robot.act("present");
  say(t("comfortText"), "comfort");
}
$("tryComfort").onclick = () => {
  reset(false, false, true);
  welcome();
  clearTimeout(comfortTimer);
  comfortTimer = setTimeout(suggestComfort, 5150);
};
function voiceSelector() {
  if (!state.realtime || !window.RTCPeerConnection) return;
  const label = element("label", t("voiceChoice"), "voiceChoice");
  const list = element("select");
  list.id = "voiceChoice";
  for (const name of ["", "marin", "coral", "shimmer"]) {
    const item = element("option", t(name || "defaultVoice"));
    item.value = name;
    list.append(item);
  }
  list.value = preferredVoice || "";
  label.append(list);
  content.append(label);
  return list;
}
$("groupAccess").onclick = () => $("access").click();
$("access").onclick = () => {
  dialog("access");
  const voiceChoice = voiceSelector();
  const large = document.documentElement.classList.contains("large");
  const options = {};
  for (const [key, value] of [
    ["large", large],
    ["contrast", document.documentElement.classList.contains("contrast")],
    ["slowVoice", slowVoice],
    ["sit", document.documentElement.classList.contains("seated")],
    ["accessible", accessible],
  ]) {
    const wrap = element("label");
    const check = element("input");
    check.type = "checkbox";
    check.checked = value;
    options[key] = check;
    wrap.append(check, t(key));
    content.append(wrap);
  }
  action(
    t("yes"),
    () => {
      dismiss();
      if (voiceChoice) preferredVoice = voiceChoice.value || undefined;
      accessible = options.accessible.checked;
      slowVoice = options.slowVoice.checked;
      $("comfortOffer").hidden = true;
      document.documentElement.classList.toggle("contrast", options.contrast.checked);
      document.documentElement.classList.toggle("seated", options.sit.checked);
      document.documentElement.classList.toggle("large", options.large.checked);
      $("access").setAttribute("aria-pressed", assistanceEnabled());
      if (state) renderStatus();
      if (plan) navigate(choice, selection());
    },
    "major",
  );
};
$("services").onclick = () => {
  dialog("services");
  for (const p of state.pois) action(p[lang], () => navigate({ poi: p.id }));
};
function showMatch(scanned = false) {
  if (!state?.match || state.alert) return;
  dialog("sport");
  if (!soundSuppressed) setAudio(true);
  modal.classList.add("scanMode");
  modal.prepend($("stage"));
  robot.act("present");
  supporter = openMatch({
    state,
    jerseyHint,
    correctedSide,
    onCorrection: (side) => {
      forgetFan();
      correctedSide = side;
    },
    scanned,
    t,
    element,
    content,
    say,
    act: (pose) => robot.act(pose),
  });
}
$("sport").onclick = () => showMatch();
function matchTicket(id) {
  if (!id || id !== state?.match?.event_id) return scannerFailed("matchUnavailable");
  showMatch(true);
}
function option(id, key, checked = false) {
  const wrap = element("label");
  const input = element("input");
  input.id = id;
  input.type = "checkbox";
  input.checked = checked;
  wrap.append(input, t(key));
  content.append(wrap);
  return input;
}
function finishWelcome() {
  clearTimeout(welcomeTimeout);
  stopWelcome?.();
  stopWelcome = null;
  $("welcomeCam").setAttribute("aria-pressed", "false");
  $("attentionPanel").hidden = true;
  $("hold").value = 0;
  $("welcomeCam").hidden = state?.web_demo || !!sid;
}
$("optInCamera").onclick = () => $("welcomeCam").click();
$("welcomeCam").onclick = () => {
  if (stopWelcome) return reset();
  if (sid || !state?.vision) return;
  dialog("welcomeCam");
  if (!state.attention) {
    notice("noModel", true);
    return;
  }
  content.append(element("p", t("privacyCam")));
  const speak = state.voice && option("camAudio", "voiceCam", true);
  if (jerseyKey(state)) content.append(element("p", t("compareColours")));
  const age = !simplified() && state.age_demo && option("camAge", "ageOptIn");
  const colors = option("camOutfit", "outfit");
  action(
    t("startCam"),
    () => {
      if (!state?.attention || state.alert) return dismiss();
      dismiss();
      welcomeTimeout = setTimeout(reset, 30000);
      show("error");
      show("reply");
      $("ad").hidden = true;
      $("welcomeCam").setAttribute("aria-pressed", "true");
      $("attentionPanel").hidden = false;
      $("attentionState").textContent = t("faceWait");
      stopWelcome = watchFace({
        session,
        outfit: colors.checked,
        ageOptIn: age?.checked,
        progress: ({ state: pose, elapsed_ms }) => {
          $("hold").value = elapsed_ms;
          $("attentionState").textContent =
            pose === "waiting"
              ? t("faceHold") + " · " + Math.floor(elapsed_ms / 1000) + " / 4 s"
              : t(pose === "multiple" ? "faceMany" : "faceWait");
        },
        ready: ({ hint, outfit, comfort_hint, jersey_hint }) => {
          finishWelcome();
          if (!sid || !state?.attention || document.hidden || modal.open || state.alert)
            return reset();
          interact();
          hasOutfit = outfit;
          setAudio(speak?.checked);
          salute();
          $("resume").classList.toggle("suggest", hint);
          show("reply", t(hint ? "suggest" : "greet"));
          say(t(hint ? "suggest" : "greet"), hint ? null : "greet");
          if ((age?.checked && comfort_hint) || state.offer_comfort) {
            comfortTimer = setTimeout(() => suggestComfort(true), 4600);
          } else if (jersey_hint && !hint) receiveJersey(jersey_hint, true);
        },
        error: (err) => {
          reset();
          show("error", t(err?.status === 503 ? "noModel" : "cameraError"), true);
        },
      });
    },
    "major",
  );
};
async function forget(code) {
  const epoch = generation;
  try {
    await api("forget", { code });
    if (epoch !== generation) return;
    reset();
    show("reply", t("forgotten"));
    interact();
  } catch (e) {
    if (epoch === generation) problem(e);
  }
}
$("forget").onclick = () => forget(savedCode);
$("move").onclick = () => {
  dialog("move");
  const usage = element("p", t("onePass"));
  content.append(usage);
  const remember = option("remember", "manyPass");
  const attach = hasOutfit && option("attach", "colorsHour");
  const syncChoice = () => {
    if (attach) {
      attach.disabled = !remember.checked;
      if (attach.disabled) attach.checked = false;
    }
    usage.hidden = remember.checked;
  };
  const confirm = action(
    t("createPass"),
    async (e) => {
      const epoch = generation;
      const version = dialogVersion;
      e.currentTarget.disabled = remember.disabled = true;
      if (attach) attach.disabled = true;
      try {
        const result = await request("transfer", {
          journey: true, lang, slow: slowVoice,
          contrast: document.documentElement.classList.contains("contrast"),
          seated: document.documentElement.classList.contains("seated"),
          remember: remember.checked,
          outfit: !!attach?.checked,
          large: document.documentElement.classList.contains("large"),
          audio,
        });
        if (epoch !== generation || version !== dialogVersion) {
          // Session consommée côté serveur, mais titre jamais montré au voyageur.
          api("forget", { code: result.code }).catch(() => {});
          if (epoch === generation) reset();
          return;
        }
        const previous = lang;
        sid = "";
        reset();
        interact();
        translate(previous);
        dialog("move");
        const qr = new Image();
        qr.className = "journeyQR";
        qr.alt = t("qrResume");
        qr.src = result.image;
        const code = element("output", "", "journeyCode");
        code.dir = "ltr";
        for (const group of result.code.match(/.{3}/g)) code.append(element("span", group));
        const reusable = result.code.length === 12;
        content.append(element("b", t(reusable ? "passMany" : "passOnce")), qr, code,
          element("p", t("passHelp")));
        action(t("hidePass"), () => reset(), "major");
        action(t("forget"), () => forget(result.code), "minor");
        if (!state.fixed_kiosk && state.profile !== "passenger") {
          const next = kiosk === "B01" ? "B02" : "B03";
          const link = element("a", t("kiosk") + " " + next);
          link.href = kioskUrl(next);
          content.append(link);
        }
        scanTimeout = setTimeout(() => reset(), 45000);
      } catch (err) {
        if (version === dialogVersion) {
          confirm.disabled = remember.disabled = false;
          syncChoice();
          problem(err, err.status === 429 ? "memoryFull" : "blocked");
        }
      }
    },
    "major",
  );
  remember.onchange = syncChoice;
  syncChoice();
};
$("resume").onclick = () => {
  dialog("resume");
  const scan = action(t("qrResume"), startScan, "minor");
  scan.id = "scanJourney";
  scan.hidden = !state.vision || !state.scan;
  if (!scan.hidden) content.append(element("small", t("qrPrivacy")));
  content.append(element("p", t("enter")));
  const form = element("form"),
    field = element("input");
  field.inputMode = "numeric";
  field.type = "password";
  field.pattern = "[0-9]{6}([0-9]{6})?";
  field.maxLength = 12;
  field.required = true;
  field.autocomplete = "one-time-code";
  field.oninput = () => {
    field.value = field.value.replace(/[٠-٩۰-۹]/g, (d) => String(d.charCodeAt(0) & 15));
  };
  field.dir = "ltr";
  field.setAttribute("aria-label", t("enter"));
  const submit = element("button", t("readCode"), "major");
  form.append(field, submit);
  content.append(form);
  action(t("startOver"), () => { dismiss(); $("question").focus(); }, "plain");
  if (!scan.hidden) scan.focus();
  else field.focus();
  field.onfocus = () => { stopCamera?.(); stopCamera = null; scan.disabled = false; };
  function startScan() {
    scan.disabled = true;
    show("modalNotice");
    const shared = suspendStandby("user") || direct.releaseVideo("user");
    stopCamera = scanJourney({
      holder: content,
      shared,
      restore: stream => {
        if (handsFree && suspended) resumeStandby(stream);
        else if (stream && !(state?.auto_media && state.vision && !state.alert && direct.previewVideo(stream))) {
          stream.getTracks().forEach(track => track.stop());
        }
        direct.finishTransfer();
      },
      onFailure: () => {
        stopCamera = null;
        scan.disabled = false;
        notice("cameraError", true);
        field.focus();
      },
      onCode: resumeJourney,
    });
  }
  form.onsubmit = e => { e.preventDefault(); resumeJourney(field.value); };
  async function resumeJourney(code) {
    if (submit.disabled) return;
    stopCamera?.();
    stopCamera = null;
    const version = dialogVersion;
    scan.disabled = field.disabled = submit.disabled = true;
    try {
      field.value = "";
      const start = performance.now();
      const data = await api("resume", { kiosk, code });
      if (version !== dialogVersion) {
        retire(data.session_id);
        return;
      }
      reset(false, false, true);
      interact();
      adoptSession(data);
      if (data.remember) {
        slowVoice = !!data.slow;
        document.documentElement.classList.toggle("contrast", !!data.contrast);
        document.documentElement.classList.toggle("seated", !!data.seated);
        const remaining = data.remaining_ms - (performance.now() - start);
        if (remaining <= 0) return reset();
        savedCode = code;
        $("forget").hidden = false;
        expires = setTimeout(reset, remaining);
        setAudio(data.audio);
        document.documentElement.classList.toggle("large", data.large);
      }
      $("end").hidden = false;
      // Reprendre le trajet dans sa langue sans transformer la lecture
      // du code en choix manuel sur la nouvelle borne.
      if (!selectedLanguage) detectedLanguage = data.lang;
      translate(conversationLanguage());
      navigate(
        data.poi ? { poi: data.poi } : { flight_code: data.flight_code, flight_id: data.flight_id },
        undefined, { resumed: data },
      );
    } catch (err) {
      if (version === dialogVersion) {
        notice(err.status === 429 ? "retryLater" : err.status === 404 || err.status === 422 ? "invalid" : "offline", true);
        scan.disabled = field.disabled = submit.disabled = false;
        field.focus();
      }
    }
  }
};
function scanner(key = "scanning") {
  dialog(key);
  modal.classList.add("scanMode");
  modal.prepend($("stage"));
  robot.act(key === "confirm" ? "idle" : "point");
}
function manualEntry() {
  action(
    t("manual"),
    () => {
      dismiss();
      if (plan) clearPlan();
      show("reply", t("flightHint"));
      $("question").focus();
    },
    "minor",
  );
}
function confirmTicket(code) {
  const flight = byCode(code);
  scanner("confirm");
  if (!usable(flight)) {
    notice("blocked", true);
    manualEntry();
    return;
  }
  const confirm = () => navigate({ flight_code: code, flight_id: flight.id });
  boardingOptions = [flight];
  const description = [code, t(flight.city), boardingTime(flight.boarding_at)].join(" · ");
  content.append(element("h2", description));
  action(t("yes"), confirm, "major");
  action(t("no"), dismiss, "minor");
  if (voiceAccepted && state.voice && !handsFree) action(t("speakConfirm"), () => listen(confirm), "minor");
  say(t("confirm") + " " + description);
}
function scannerFailed(key = "cameraError") {
  scanner();
  notice(key, true);
  action(t("retry"), inviteScan, "major");
  if (state?.match) action(t("sport"), () => showMatch(), "minor");
  manualEntry();
}
function startScanTimeout() {
  scanTimeout = setTimeout(() => scannerFailed("scanExpired"), 30000);
}
function usbScan() {
  const version = dialogVersion;
  // Le lecteur USB dédié envoie une ligne puis Entrée. Ne jamais traiter la
  // frappe hors de ce champ éphémère, ni réafficher le texte de la carte.
  const line = element("input");
  line.type = "password";
  line.autocomplete = "off";
  line.maxLength = 4096;
  line.inputMode = "none";
  line.setAttribute("aria-label", t("scan"));
  line.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const code = line.value;
    line.value = "";
    if (!code || line.disabled) return;
    line.disabled = true;
    try {
      const out = await request("vision/code", { code });
      if (version !== dialogVersion) return;
      if (Object.hasOwn(out, "match_id")) return matchTicket(out.match_id);
      if (out.flight_code) return confirmTicket(out.flight_code);
      scannerFailed("blocked");
    } catch (e) {
      if (version !== dialogVersion) return;
      if (e.status === 410) problem(e);
      else scannerFailed();
    }
  });
  content.append(line);
  line.focus();
  startScanTimeout();
}
function promptForTicket(isMatch) {
  const specific = isMatch === true && !!state?.match;
  const key = specific ? "matchScan" : "scanning";
  $("title").textContent = t(key);
  say(t(key), specific ? "matchScan" : "scan");
}
async function inviteScan(isMatch = false) {
  if (!state?.vision || !state.scan || state.alert) return;
  if (state.interactive) {
    endConversation(true);
    dismiss();
    if (!soundSuppressed) setAudio(true);
    robot.act("point");
    say(t("scanning"), "scan");
    camera.open(true);
    return;
  }
  isMatch = isMatch === true;
  scanner();
  if (!soundSuppressed) setAudio(true);
  const version = dialogVersion;
  const usb = new URLSearchParams(location.search).get("reader") === "usb";
  const reader = element("div", undefined, "reader");
  reader.append(
    icon(element("i"), "scan"),
    element("strong", t(state.match ? "bothTickets" : "ticket")),
  );
  content.append(
    reader,
    element("p", t(usb ? (state.match ? "bothUsb" : "usbPrivacy") : "cameraPrivacy")),
  );
  if (usb) {
    promptForTicket(isMatch);
    usbScan();
    manualEntry();
    return;
  }
  action(t("start"), () => video(null, isMatch), "major");
  manualEntry();
  passLink();
  // Une borne dont la caméra est déjà autorisée évite l'écran de confirmation.
  try {
    const permission = await navigator.permissions.query({ name: "camera" });
    if (permission.state === "granted" && version === dialogVersion) return video(null, isMatch);
  } catch {
    /* Le bouton d’activation explicite reste disponible. */
  }
  if (version === dialogVersion) promptForTicket(isMatch);
}
async function video(clip, isMatch = false) {
  if (clip) dialog(clip);
  else {
    scanner();
    promptForTicket(isMatch);
    startScanTimeout();
  }
  const version = dialogVersion;
  try {
    const id = await session();
    if (version !== dialogVersion) return;
    stopCamera = openVideo({
      clip,
      sid: id,
      holder: content,
      notice: (key, warning) => {
        if (version !== dialogVersion) return;
        if (!clip && warning) scannerFailed(key);
        else notice(key, warning);
      },
      settings: () => state,
      onRead: confirmTicket,
      onMatch: matchTicket,
      onExpired: () => problem({ status: 410 }),
      onBusy: () => {
        if (kiosk === "B01" && byCode("RX101"))
          action(
            t("tryDetour"),
            () => {
              detour = true;
              renderStatus();
              navigate({ flight_code: "RX101" });
            },
            "major",
          );
      },
    });
    if (!clip) {
      content.append(element("p", t("cameraPrivacy")));
      manualEntry();
    }
  } catch (e) {
    if (version === dialogVersion) problem(e, "cameraError");
  }
}
function passLink() {
  if (simplified()) return;
  const link = element("a", t("demoPass"));
  link.href = "/tickets/";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  content.append(link);
}
$("scan").onclick = inviteScan;
$("clips").onclick = () => {
  dialog("clips");
  for (const n of ["01", "02", "03"]) {
    action(t(n), () => video(n)).disabled = n === "02" && !state.scan;
  }
  passLink();
};
$("end").onclick = () => {
  const goodbye = t("goodbye");
  const language = lang;
  const spoken = audio && !soundSuppressed;
  const farewell = spoken && detachFarewell(goodbye);
  reset();
  if (spoken) {
    robot.act("wave");
    if (farewell) stopFarewell = farewell;
    else say(goodbye, "goodbye", "", undefined, language);
  }
};
$("back").onclick = () => {
  clearPassenger(true);
};
for (const activity of ["coffee", "shop", "stay"]) {
  $(activity).onclick = () => navigate(choice, selection() === activity ? undefined : activity);
}
$("planTab").onclick = () => view("map");
$("tourTab").onclick = () => view("tour");
$("filmTab").onclick = () => view("film");
document.querySelectorAll("[data-i]").forEach((el) => icon(el, el.dataset.i));
function chooseLanguage(next) {
  // Interrompre une éventuelle confirmation dans l'ancienne langue, en
  // gardant la même piste et le même canal entre deux tours de parole.
  const wasConversing = !!conversation;
  if (conversation && !conversation.hold(true)) endConversation();
  if ($("send").disabled && navigating !== turn) {
    ++turn;
    $("send").disabled = false;
  }
  stopSpeech();
  show("reply");
  show("voiceStatus");
  selectedLanguage = next;
  detectedLanguage = greetedLanguage = undefined;
  displayTranscript();
  translate(next || lang, true);
  if (presenting) conversation?.protect();
  else if (conversation) conversation.resume();
  else if (wasConversing && !direct.borrow() && !handsFree) startConversation();
}
$("autoLanguage").onclick = () => chooseLanguage();
document.querySelectorAll("[data-lang]").forEach(el => {
  el.onclick = () => chooseLanguage(el.dataset.lang);
});
window.addEventListener("pagehide", () => reset());
// L’onglet masqué libère les pistes. La reprise exige un nouveau geste,
// y compris quand Safari restaure la page depuis son cache de navigation.
window.addEventListener("pageshow", direct.refresh);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) reset();
  else direct.refresh();
});
// Le tactile et le clavier gardent la priorité sur un accueil en attente.
function manual(e) {
  if (e.target.closest?.("#signDialog")) return interact(e);
  if (e.type === "keydown" && ["Tab","Shift","Control","Alt","Meta"].includes(e.key)) return;
  if (e.target.closest?.("#retryMedia,#resumeAudio")) return;
  if (e.target.closest?.("button,input,a,select,textarea") &&
      !e.target.closest("#stopVideo,#sound,.languages,#languageMenu,#moreActions")) direct.cancel();
  resumeDirect();
  if (conversation && e.target.closest?.("button,input,a,select,textarea") &&
      !e.target.closest?.(".languages,#languageMenu,#schedule,#moreActions,#departures,#mic,#end,.retryVoice,#checkRequest,#routeFinish,#routeQr,#back,#voiceChoices,#turnCue,#liveCamera,#cameraPanel,#stopVideo,.cameraQuickStop,#full,#sound") &&
      !e.defaultPrevented) {
    const keepVoice = e.target.closest("#services,#scan,#coffee,#shop,#stay,.flight,#question,#send,#help,#sport") ||
      (modal.open && conversation.held() && e.target.closest("#content button,#close"));
    const playbackControl = e.target.closest("#filmTab,#tourTab,#planTab,#map .mapTools button,#repeatTurn,#tour button,#replay");
    if (!playbackControl) endConversation(!!keepVoice);
    else if (!presenting && !e.target.closest("#map .mapTools button,#tour button,#planTab") &&
        !conversation.hold()) endConversation();
    if (!e.target.closest("#editCaptured")) displayTranscript();
  }
  hideFan();
  interaction++;
  comfortEligible = false;
  endSalute();
  clearTimeout(comfortTimer);
  if (
    e.target.closest?.("footer") &&
    !sid &&
    !modal.open &&
    !e.target.closest?.("#clips,#welcomeCam")
  )
    return;
  if (stopWelcome && !e.target.closest?.("#welcomeCam")) {
    finishWelcome();
    if (sid) api("vision/reset", { session_id: sid }).catch(() => {});
  }
  interact(e);
}
document.addEventListener("click", manual, true);
document.addEventListener("keydown", manual);
$("clips").disabled = $("scan").disabled = $("services").disabled = true;
setAudio(false);
translate(lang);
let saluteTimer;
function endSalute() {
  clearTimeout(saluteTimer);
  delete document.body.dataset.arrival;
  $("home").style.removeProperty("--arrival-height");
  $("salute").hidden = true;
}
function salute() {
  robot.act("wave");
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  endSalute();
  // Le portrait devient fixe. Garder sa place dans la grille pour empêcher
  // les vols de glisser sous le doigt entre l'appui et le relâchement.
  $("home").style.setProperty("--arrival-height", $("home").getBoundingClientRect().height + "px");
  document.body.dataset.arrival = "";
  $("salute").hidden = false;
  saluteTimer = setTimeout(endSalute, 3700);
}
function proposeComfort() {
  if (!comfortEligible || !state?.comfort || !$("comfortOffer").hidden) return;
  clearTimeout(comfortTimer);
  comfortTimer = setTimeout(
    suggestComfort,
    document.body.hasAttribute("data-arrival") ? 4600 : 100,
  );
}
function welcome(fromCamera = false) {
  if (
    signing ||
    !state ||
    state.alert ||
    document.hidden ||
    modal.open ||
    plan ||
    (sid && fromCamera !== true) ||
    (fromCamera === true && ($("send").disabled || !$("reply").hidden || !$("voiceStatus").hidden)) ||
    stopWelcome ||
    listening ||
    $("question").value
  )
    return;
  interact();
  salute();
  comfortEligible = true;
  if (!soundSuppressed) setAudio(true);
  say(t("greet"), "greet");
  if (state.offer_comfort) proposeComfort();
}
$("simulate").onclick = $("tryWelcome").onclick = () => {
  reset(false, false, true);
  welcome();
};
$("tools").addEventListener("click", () => $("tools").hidePopover());
$("full").hidden = !document.fullscreenEnabled;
$("full").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    $("full").hidden = true;
  }
};
document.addEventListener("fullscreenchange", () => {
  const title = t(document.fullscreenElement ? "exitFull" : "full");
  $("full").setAttribute("aria-label", title);
  $("full").title = title;
});
window.addEventListener("pagehide", closeDialogue);
update();
robot.act("idle");
