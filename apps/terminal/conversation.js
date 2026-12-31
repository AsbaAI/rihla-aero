// Une question n'engage aucun trajet avant validation. Les mots du passager
// ne sont jamais lus à voix haute : le libellé vient du catalogue de la borne.
import { realtime } from "./realtime.js";
import { LISTEN_MS, microphone } from "./microphone.js";
import { label } from "./labels.js";
import { isSerious, phraseLanguage, waitingLine } from "./waiting.js";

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
  toilet: /(?:^| )(?:toilettes?|toiletes?|etoilettes?|sanitaires|w ?c|petit coin|toilets?|rest ?rooms?|washrooms?|bathrooms?|aseos?|banos?|twailet|twalit|twall?et|(?:ال)?(?:طواليط|طواليت|تواليت)|الحمام|المرحاض|المراحيض|دورات المياه)$/u,
  prayer: /(?:^| )(?:prieres?|prier|mosquee|prayer room|pray|mosque|oracion|rezar|mezquita|المصلي|المصلى|المسجد|الصلاة|نصلي|اصلي|nselli|nsalli)$/u,
  pharmacy: /(?:^| )(?:pharmacie|pharmacy|farmacia|الصيدلية|الفرماسيان|الفارماسي)$/u,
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
  if (!phrase || phrase.length > 105 || isNoise(text)) return "";
  // Ne pas confondre « Où puis-je… » et « … ou la pharmacie ».
  const request = phrase.replace(/^(?:(?:bonjour|excusez moi|svp) )?(?:ou |comment )?(?:puis je )?/u, "");
  if (/(?:^| )(?:pas|non|sauf|sans|plutot|no|not|don t|without|ni|mais|et|ou|puis|ensuite|avant|apres|and|or|then|but|pero|sin|y|o|لا|ماشي|ما ?بغيتش|ma ?bghitch|ثم|او)(?: |$)/u.test(request)) return "";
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
  const clean = text.normalize("NFC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  // Sorties parasites courantes des décodeurs et annonces de terminal.
  // Ne jamais utiliser une liste de mots-clés isolés pour éliminer une demande.
  const words = clean.normalize("NFD").replace(/\p{M}/gu, "");
  if (/^(?:thank you for watching|gracias por (?:ver|mirar) (?:el|este) video|شكرا (?:جزيلا )?عل[يى] المشاهدة|اشتركوا في القناة|sous titres? (?:par|realises)|subtitles by|subtitulos (?:de|por)|transcription (?:by|par)|amara org|bruits? de (?:pas|ventilation|foule)|background (?:music|chatter)|sonido ambiente|ضجيج الخلفية)(?: |$)/u.test(words)) return true;
  if (/^(?:votre attention (?:s il vous plait|svp)|dernier appel (?:pour|aux)|les passagers (?:du|a destination)|attention please|last (?:boarding )?call for|passengers (?:on|for) flight|atencion por favor|ultima llamada (?:para|a)|senores pasajeros|نداء (?:اخير|الصعود)|يرج[يى] من (?:المسافرين|الركاب))(?: |$)/u.test(words)) return true;
  if (/^(.{2,32}?)(?: \1){2,}$/u.test(words) &&
      /^(?:merci|thanks|thank you|gracias|شكرا|oui|yes|si|نعم|واخا|bonjour|hello|hola)(?: |$)/u.test(words)) return true;
  return !clean || /^(?:ruido(?: de fondo)?|música|silencio|inaudible|aplausos|موسيقى|ضوضاء|ضجيج|صمت|غير مسموع|crowd noise|airport noise|unintelligible|bruit de fond|bruit de foule|annonce sonore)$/u.test(clean) ||
    /^(?:bruits?(?: ambiants?)?|brouhaha|musique|applaudissements|silence|inaudible|music|noise|background noise|murmures?|sous titres?)$/u.test(clean) ||
    clean.split(" ").every(word => /^(?:euh+|hum+|hmm+|heu+|uh+|mhm|bruits?|ambiants?|noise|music|musique|background|applaudissements|silence)$/u.test(word)) ||
    /^(?:merci d['’]avoir (?:regardé|visionné) (?:cette|la) vidéo|thanks for watching|sous-titres (?:réalisés|par)|amara\.org)/iu.test(text);
}

// Un connecteur en fin de fragment laisse au passager le temps de compléter
// sa demande. Une simple proximité de mots ne vaut jamais une validation.
export function pauseHint(text, confirmation) {
  const words = text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  if (confirmation && spokenDecision(text) !== "other") return "complete";
  if (!confirmation &&
      /^(?:bonjour|bonsoir|salut|excusez moi|hello|hi|good (?:morning|evening)|excuse me|hola|buenos dias|buenas (?:tardes|noches)|مرحبا|مرحبا بك|سلام|(?:ال)?سلام عليكم|عافاك|salam(?: alaykoum)?|marhba)(?: (?:nouria|نوريا))?$/u.test(words))
    return "greeting";
  if (/(?:^| )(?:euh+|heu+|hum+|uh+|um+|je cherche|je voudrais|plutot|en fait|sans|mais|ou|et|a la|les|le|la|non|not|and|or|but|instead|looking for|the|quiero|busco|pero|sin|y|o|no|بغيت|ماشي|فين|اين|اريد|بدون|او|و|bghit|fin|machi)$/u.test(words))
    return "unfinished";
  // « Porte A… », « vol RX 1… » : le numéro arrive, ne pas clore la phrase.
  if (/(?:^| )(?:(?:porte|gate|puerta|بوابه|بوابة)(?: [a-z])?|(?:vol|flight|vuelo|رحلة)(?: [a-z]{1,2})?(?: ?[0-9])?)$/u.test(words))
    return "unfinished";
  return matchesEnding(requestEnding(text)) ? "complete" : null;
}
const samePhrase = text => text.normalize("NFC").trim().replace(/\s+/gu, " ").replace(/[.!?؟]+$/u, "").trim();

// Une borne au son fort s'entend elle-même malgré l'annulation d'écho. Dès
// que c'est établi, ne plus écouter pendant qu'elle parle, le temps que
// l'installation change éventuellement (volume, casque).
const ECHO_MS = 10 * 60 * 1000;
let echoUntil = 0;
const spokenWords = text => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")
  .match(/[\p{L}\p{N}]+/gu) || [];
// Trois mots au moins : un passager peut répéter le nom d'un lieu proposé.
export function isEcho(heard, said) {
  const words = spokenWords(heard);
  if (words.length < 3 || !said) return false;
  const known = new Set(spokenWords(said));
  return words.filter(word => known.has(word)).length / words.length >= .7;
}

const WAIT = 3000;
const SILENT = 9000;
// Laisser passer le dernier paquet AudioWorklet avant de conclure au silence.
const DRAIN = 120;

export function createConversation({
  session, lang, locale, slow, ready, speaking, say, lastSaid = () => "", replay = () => {}, silence, capture, preview, execute,
  interrupt, onRequest, onEnd, interact, continuous, handsFree, focus, paired, windowState, initialDevice, voiceUI, allowRealtime = !handsFree,
}) {
  const metric = voiceUI.metric;
  // Une conversation continue garde le micro ouvert : un silence, un bruit ou
  // une coupure réseau relancent l'écoute au lieu de fermer la conversation.
  const persistent = handsFree || !!initialDevice?.shared || !!continuous;
  let input, clock, pending, stopped = false, phase = "idle";
  const t = (key) => label(key, pending?.expected.lang || lang());
  let checking = false, response, correcting = false, awaiting = false;
  // Au-delà, une fin de réponse jamais signalée ne doit pas laisser le micro
  // sur le seuil d'interruption. Même limite que resumeAfterAudio.
  const ANSWER_MS = 16000;
  // Texte que la borne prononçait quand une voix l'a coupée, et nombre
  // d'interruptions de suite qui n'ont donné aucune demande.
  let interrupted = "", suspicious = 0;
  function falseInterruption(certain) {
    suspicious += certain ? 2 : 1;
    if (suspicious >= 2) echoUntil = performance.now() + ECHO_MS;
  }
  // La borne s'est coupée seule : redire la phrase au lieu de se répondre.
  function repeatReply() {
    interrupted = "";
    checking = false;
    failure = null;
    replay(!pending);
    afterReply();
  }
  let limit, partialTimer, candidate, partialVersion = 0, turnID = 0;
  // Écoute discrète pendant le guidage : elle n'interrompt rien tant qu'une
  // vraie demande n'est pas reconnue.
  let discreet = false, overheard = false, overhearTimer;
  // Une phrase d'attente au plus par demande, quand des mots ont été entendus.
  let heardWords = "", hearingSince = 0, patienceTimer;
  // Attente réelle entre la fin de parole et la réponse, sur les derniers tours.
  // Sous 0,8 s aucune phrase, sous 1,6 s une très courte.
  let endedAt = 0, patience = 1200;
  function measureWait() {
    if (endedAt) patience += .5 * (Math.min(4000, performance.now() - endedAt) - patience);
    endedAt = 0;
  }
  function fillSilence() {
    clearTimeout(patienceTimer);
    if (pending || discreet || !["transcribing", "checking"].includes(phase) || focus?.unseen() || hearingSince === Infinity) return;
    const voice = input?.voice ? input.voice() : "local";
    if (!voice) return;
    const live = voice === "live";
    if (live ? !heardWords : performance.now() - hearingSince < 600) return;
    if (patience < 800 || isSerious(heardWords)) return;
    const language = heardWords ? phraseLanguage(heardWords, lang()) : lang();
    const line = waitingLine(language, patience > 1600);
    // La voix en ligne met environ une demi-seconde à partir : la demander
    // tout de suite. La voix de l'appareil est immédiate : patienter un peu.
    const speakLine = () => {
      if (stopped || pending || !["transcribing", "checking"].includes(phase)) return;
      hearingSince = Infinity;
      if (live) input.wait(line, language);
      else voiceUI.wait?.(line, language);
    };
    if (live) speakLine();
    else patienceTimer = setTimeout(speakLine, 450);
  }
  let resolving;
  let failure, quiet = 0, silentInput = false;
  let lastPacket = 0, resumeTimer, noisyPackets = 0, noisyTurn = false;
  const confirmHint = () => pending?.custom?.hint || t("repeatConfirm");
  function requireConfirmation() {
    if (!pending) return;
    pending.explicit = true;
    disarm();
    $("checkHint").textContent = confirmHint();
  }
  const protectedTurn = () => phase === "guiding" || phase === "held";
  const receiving = () => !stopped && !protectedTurn() && phase !== "checking" && phase !== "answer";
  // Un bloc de zéros délivré par iOS n'est pas une phrase incomprise.
  function level(rms) {
    lastPacket = performance.now();
    const mic = $("mic");
    const gain = Math.max(0, Math.min(1, (Math.log10(Math.max(.0001, rms)) + 4) / 2.8));
    mic.style.setProperty("--mic-level", gain.toFixed(2));
    // Quatre paquets de 80 ms de fond soutenu ne valent pas un silence.
    if (phase === "listening") {
      noisyPackets = rms > .006 ? noisyPackets + 1 : 0;
      if (noisyPackets === 4) {
        noisyTurn = true;
        requireConfirmation();
      }
    }
    if (phase !== "listening" || pending || failure || handsFree || focus?.guarded()) return;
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
    candidate?.controller.abort();
    candidate = null;
  }
  function clearTurn() {
    showConfirmation();
    clearTimeout(resumeTimer);
    turnID++;
    resolving?.abort();
    resolving = null;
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
    if (!silentInput && !failure) status(t(prompt()));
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
  function showConfirmation(text = "") {
    const reply = $("confirmationTranscript");
    reply.hidden = !text;
    reply.textContent = text.slice(0, 500);
    if (text) reply.scrollTop = reply.scrollHeight;
  }
  function hideCard() {
    disarm();
    pending = null;
    card.hidden = true;
    $("intentTitle").textContent = "";
  }
  function pause() {
    clearTimeout(overhearTimer);
    discreet = overheard = false;
    clearTurn();
    input?.pause();
    capture(false);
    disarm();
  }
  let heardInGroup = false;
  const prompt = () => ({ wait: "voiceApproach", mask: "voiceMasked", solo: "voiceFacing",
    unavailable: "voiceCameraFailed", paused: "voiceCameraBusy",
    group: "zoneFocus" })[focus?.mode()] || (persistent ? "micReady" : "listening");
  let lastMode;
  const unsubscribe = focus?.subscribe(() => {
    if (lastMode === focus.mode()) return;
    lastMode = focus.mode();
    silentInput = false;
    quiet = 0;
    if (phase === "listening" && !pending && !failure && !correcting) status(t(prompt()));
    // Même une présence latérale brève pendant les trois secondes rend
    // la validation silencieuse incertaine. Demander un choix explicite.
    if (!focus.active()) return;
    if (phase === "hearing" || phase === "transcribing" || checking) heardInGroup = true;
    requireConfirmation();
  });
  function stop(reason) {
    if (stopped) return;
    stopped = true;
    clearTimeout(overhearTimer);
    clearTimeout(patienceTimer);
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
    if (stopped) return;
    if (discreet && phase === "guiding") {
      overheard = false;
      if (["noSpeech", "voiceBusy", "offline", "background"].includes(key)) overhear(250);
      return;
    }
    if (protectedTurn()) return;
    if (key === "background" && active()) {
      // Une voix de fond n'appelle ni message ni question. Reprendre l'écoute.
      pause();
      if (interrupted) return repeatReply();
      voiceUI.transcript();
      return listen();
    }
    metric?.("reject");
    if (interrupted && key === "noSpeech" && active()) {
      pause();
      falseInterruption(false);
      return repeatReply();
    }
    if (pending && (key === "noSpeech" || key === "voiceBusy")) {
      // L'annonce d'un vol ou un « oui » douteux n'est ni un accord ni un refus.
      pause();
      requireConfirmation();
      listen();
      return;
    }
    if (persistent && ["noSpeech", "voiceBusy", "offline"].includes(key) && active()) {
      pause();
      correcting = false;
      checking = false;
      failure = key;
      if (key === "noSpeech") voiceUI.transcript();
      status(t(key), true);
      // Finir la phrase d'attente avant de rouvrir l'écoute normale.
      if (speaking()) afterReply(4000);
      else listen();
      return;
    }
    stop(key);
    status(t(key || "voiceUnavailable"), true);
  }
  function overhear(delay = 0) {
    clearTimeout(overhearTimer);
    overheard = false;
    // En groupe, un voisin ne doit pas pouvoir arrêter la visite.
    if (!persistent || !continuous || focus?.active()) return;
    overhearTimer = setTimeout(() => {
      if (stopped || phase !== "guiding") return;
      if (focus?.active()) return overhear(600);
      if (input?.discreet && !input.discreet()) return;
      // Haut-parleur trop fort pour l'annulation d'écho : attendre la fin de l'annonce.
      if (performance.now() < echoUntil && speaking()) return overhear(300);
      discreet = true;
      status(t("guideListen"));
      try {
        device().start({
          confirmation: false, handsFree, focus, paired, duringReply: speaking, streamText: false,
          languageMode: voiceUI.languageMode(), slow: slow(), language: lang(), locale: locale(lang()),
          onLevel: () => {}, onInterim: () => {}, onDiscard: () => {}, onRestart: () => {},
          onSpeech: () => { overheard = true; },
        });
      } catch { discreet = false; }
    }, delay);
  }
  async function during(text, included, options) {
    overheard = false;
    text = text.trim();
    const decision = spokenDecision(text);
    const words = spokenWords(text), said = new Set(spokenWords(voiceUI.recentSpeech?.() || ""));
    const unseen = !!focus?.unseen();
    // Sa propre annonce captée par le micro, ou la télévision.
    const own = words.length > 0 && words.filter(word => said.has(word)).length / words.length >= .7;
    if (isNoise(text) || ["yes", "no"].includes(decision) || (own && (unseen || words.length > 2)) ||
        (unseen && focus.scene.endless)) return overhear();
    let answer;
    if (decision !== "stop") {
      try {
        answer = await preview(text, cancel.signal, included);
      } catch { return overhear(400); }
      if (stopped || phase !== "guiding" || !discreet) return;
      // Redemander la destination déjà affichée ne relance pas le guidage.
      if (!answer.assist && (answer.approximate || !shortRequest(answer, windowState()) || voiceUI.guidingTo?.(answer))) return overhear();
    }
    discreet = false;
    setPhase("transcribing");
    onRequest?.();
    silence();
    if (decision === "stop") return listen();
    return result(text, answer, options);
  }
  function onVoice() {
    if (!receiving()) return;
    if (focus?.active()) heardInGroup = true;
    disarm();
    if (phase !== "hearing") {
      metric?.("speech");
      if (persistent && !correcting) {
        clearTimeout(limit);
        limit = null;
      }
      armLimit();
      failure = null;
      if (!pending) voiceUI.transcript();
      status(t("hearing"));
      response?.abort();
      interrupted = phase === "reply" && (speaking() || awaiting) ? lastSaid() : "";
      awaiting = false;
      if (phase === "reply" || speaking()) silence();
      interrupt();
      setPhase("hearing");
      heardWords = "";
      hearingSince = performance.now();
      capture(true, "listening");
    }
    interact();
  }
  function progress(key) {
    if (!receiving() || (key === "micPermission" && phase === "reply")) return;
    if (key === "listening") {
      if (phase === "hearing" || phase === "transcribing") return;
      disarm();
      setPhase("listening");
      armLimit();
      if (pending && (pending.explicit || focus?.active())) $("checkHint").textContent = confirmHint();
      if (pending?.custom) {
        // Le silence ne vaut jamais un accord à cette question.
        const activeTurn = turnID;
        clock = setTimeout(() => {
          if (activeTurn === turnID && pending?.custom && phase === "listening") settle("silent");
        }, SILENT);
      }
      if (pending && !pending.explicit && !focus?.active()) {
        $("checkHint").textContent = t("checkSilence");
        $("voiceClock").hidden = false;
        const activeTurn = turnID;
        clock = setTimeout(() => {
          if (activeTurn !== turnID || !pending || phase !== "listening" || stopped) return;
          // Un navigateur suspendu ou une piste gelée ne prouvent pas le silence.
          // Une confirmation tactile reste possible sans exécuter le mauvais trajet.
          if (pending.explicit || focus?.active() || document.hidden || !lastPacket || performance.now() - lastPacket > 550) {
            disarm();
            $("checkHint").textContent = t("repeatConfirm");
            return;
          }
          decide(true);
        }, WAIT + DRAIN);
      }
    } else if (key === "transcribing") {
      metric?.("end");
      clearTimeout(limit);
      limit = null;
      $("mic").style.removeProperty("--mic-level");
      disarm();
      setPhase("transcribing");
      endedAt = pending ? 0 : performance.now();
      fillSilence();
    }
    capture(true, key);
    if (key !== "listening") return status(t(key));
    if (failure) return status(t(failure), true);
    status(t(correcting ? "listenAgain" : prompt()));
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
  function interim(text, { current = () => true, repeated = false, secondary = false,
                           realtime = false, gptLive = false, doubtful = false } = {}) {
    if (!receiving()) return;
    // Garder le calcul déjà lancé quand le décodeur ajoute un espace ou
    // une ponctuation finale. Tout nouveau mot invalide encore le calcul.
    if (gptLive && !pending && !doubtful && candidate?.phrase === samePhrase(text)) {
      voiceUI.transcript(text, true, true);
      return;
    }
    invalidate();
    input?.hint?.(null);
    if (isNoise(text) || doubtful) {
      if (pending) showConfirmation();
      else if (gptLive) voiceUI.transcript();
      return;
    }
    if (current()) input?.hint?.(pauseHint(text, !!pending));
    if (phase !== "transcribing") onVoice();
    metric?.("delta");
    if (!pending) {
      heardWords = text;
      if (phase === "transcribing") fillSilence();
    }
    const version = partialVersion;
    const valid = () => !stopped && version === partialVersion &&
      (phase === "hearing" || phase === "transcribing") && (current() || repeated);
    if (pending) {
      if (gptLive) showConfirmation(text);
      // Un « oui » provisoire peut devenir « oui, enfin non ». Demander
      // la transcription finale plus tôt, sans valider sur le fragment.
      const replacement = requestEnding(text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, ""));
      if (spokenDecision(text) !== "other" || matchesEnding(replacement)) {
        partialTimer = setTimeout(() => {
          if (valid() && phase === "hearing" && active()) input.finish({ decision: true });
        }, slow() ? 720 : 420);
      }
      return;
    }
    if (!focus?.unseen()) voiceUI.transcript(text, true, gptLive);
    if (!matchesEnding(requestEnding(text)) || !valid()) return;
    const since = performance.now();
    partialTimer = setTimeout(async () => {
      if (!valid()) return;
      const controller = new AbortController();
      try {
        const promise = preview(text, controller.signal);
        candidate = { controller, promise, phrase: samePhrase(text) };
        const answer = await promise;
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
          // Le fragment peut préparer la carte, jamais la valider en silence.
          // La finale garde la priorité, notamment sur les négations tardives.
          if (realtime) return input.finish({ text, preview: answer });
          input.finish();
        };
        partialTimer = setTimeout(propose, Math.max(0, stable - (performance.now() - since)));
      } catch { /* Le résultat final garde la priorité en cas d’échec réseau. */ }
    }, 40);
  }
  function listen(duringReply) {
    if (phase === "guiding" || !active()) return;
    heardInGroup = false;
    noisyPackets = 0;
    noisyTurn = false;
    if (!duringReply) {
      setPhase("starting");
      capture(true);
    }
    clearTurn();
    const id = turnID;
    const language = pending?.expected.lang || lang();
    try {
      device().start({
        confirmation: !!pending, handsFree, focus, paired, duringReply, streamText: !pending,
        onFilter: neural => metric?.(neural ? "rnnoise" : "browser"),
        onLevel: rms => { if (!stopped && id === turnID) level(rms); },
        languageMode: pending ? "fixed" : voiceUI.languageMode(),
        slow: slow() || correcting, language, locale: locale(language), onSpeech: () => {
          if (id !== turnID) return;
          invalidate();
          onVoice();
        },
        onInterim: (text, options) => {
          if (!stopped && id === turnID && text) interim(text, options);
        },
        onRestart: () => {
          if (stopped || id !== turnID) return;
          invalidate();
          clearTimeout(limit);
          limit = null;
          armLimit();
          if (!pending) voiceUI.transcript();
        },
        onDiscard: () => {
          if (stopped || id !== turnID) return;
          invalidate();
          input?.hint?.(null);
          if (pending) showConfirmation();
          else voiceUI.transcript();
        },
      });
    } catch {
      fail("voiceUnavailable");
    }
  }
  function afterReply(maxDuration = 14500) {
    if (protectedTurn() || !active()) return;
    if (performance.now() < echoUntil) {
      setPhase("answer");
      return resumeAfterAudio("answer");
    }
    setPhase("reply");
    // Le salut et les demandes de confirmation acceptent la parole.
    // Le compte à rebours ne commence qu'après la voix.
    const until = performance.now() + (pending ? 5500 : maxDuration);
    let tail;
    listen(() => {
      const now = performance.now();
      // Entre deux fragments de la réponse, la borne n'a pas fini de parler.
      if ((speaking() || awaiting) && now < until) return true;
      if (speaking()) silence();
      tail ??= now + 60;
      return now < tail;
    });
  }
  function correct(language = pending?.expected.lang || lang()) {
    if (!active()) return;
    pause();
    hideCard();
    silence();
    correcting = true;
    const prompt = label("correctVoice", language);
    status(prompt);
    say(prompt, language);
    afterReply();
  }
  async function accept(question, expected) {
    if (!active()) return;
    metric?.("action");
    // Le passager peut couper la parole : dès que la réponse commence, la
    // piste écoute avec le seuil d'interruption, plus exigeant que l'écoute
    // normale pour ne pas réagir à la voix de la borne elle-même.
    setPhase("answer");
    status(t("waiting"));
    const current = response = new AbortController();
    const valid = () => phase === "answer" && !current.signal.aborted && active();
    let listening = false;
    const listenDuringAnswer = () => {
      if (listening || !continuous || !valid()) return;
      listening = true;
      status(t("speakingNow"));
      afterReply(ANSWER_MS);
    };
    awaiting = true;
    try {
      await execute(question, current.signal, listenDuringAnswer, expected);
    } finally {
      if (response === current) awaiting = false;
    }
    if (listening) return;
    if (!valid()) return;
    if (!continuous) return stop();
    if (speaking()) return listenDuringAnswer();
    resumeAfterAudio("answer");
  }
  // Question annexe (être reconnu, reprendre un trajet). Elle partage la carte
  // et les règles du oui/non, sans jamais passer par le moteur de demandes.
  function propose(custom) {
    if (!active() || pending || checking) return false;
    pending = { custom, expected: { lang: custom.lang }, explicit: true };
    correcting = false;
    failure = null;
    status("");
    drawCard(custom.text, custom.lang);
    $("checkHint").textContent = confirmHint();
    say(custom.text, custom.lang);
    afterReply();
    return true;
  }
  async function settle(answer) {
    const { custom } = pending;
    pause();
    hideCard();
    silence();
    if (answer !== "silent") interact();
    setPhase("answer");
    status(t("waiting"));
    try {
      await custom[answer]?.();
    } catch { /* Le module appelant affiche son propre message. */ }
    if (phase === "answer" && active()) resumeAfterAudio("answer");
  }
  function drawCard(prompt, language) {
    card.lang = language === "ma" ? "ary" : language;
    card.dir = ["ar", "ma"].includes(language) ? "rtl" : "ltr";
    $("checkYes").textContent = label("spokenYes", language);
    $("checkNo").textContent = label("spokenNo", language);
    $("intentTitle").textContent = prompt;
    card.hidden = false;
  }
  function decide(yes) {
    if (!active() || !pending) return;
    if (pending.custom) return settle(yes ? "yes" : "no");
    if (!yes) return correct();
    const { question, expected } = pending;
    // Une demande incertaine n'est retenue qu'après cet accord explicite.
    voiceUI.recognized?.(expected, question);
    pause();
    hideCard();
    silence();
    interact();
    const consent = voiceUI.consent?.(expected);
    const go = () => accept(question, expected);
    if (consent) {
      const then = answer => () => { consent.answer(answer); return go(); };
      return propose({ ...consent, yes: then(true), no: then(false), silent: then(false) });
    }
    return go();
  }
  async function result(text, included, { uncertain = false, gptLive = false } = {}) {
    if (discreet && phase === "guiding" && !stopped) return during(text, included, { uncertain, gptLive });
    if (!receiving() || !active()) return;
    const unseen = !!focus?.unseen();
    // Réutiliser uniquement le calcul sans effet de bord de ce tour. Une
    // correction, même d'un seul chiffre, invalide le calcul précédent.
    metric?.("final");
    const reuse = !pending && !included && !uncertain && candidate?.phrase === samePhrase(text) ? candidate : null;
    if (reuse) candidate = null;
    pause();
    resolving = reuse?.controller;
    interact();
    correcting = false;
    failure = null;
    text = text.trim();
    if (isNoise(text)) return fail("noSpeech");
    if (!pending && voiceUI.check?.(text)) {
      voiceUI.transcript(text, false, gptLive);
      return listen();
    }
    const decision = spokenDecision(text);
    if (interrupted && decision === "other" && isEcho(text, interrupted)) {
      falseInterruption(true);
      return repeatReply();
    }
    const cut = !!interrupted;
    interrupted = "";
    // Même une finale du décodeur peut être incomplète (« la salle de
    // prière ou la… »). Ne pas déduire l'accord du silence qui suit.
    if (decision === "other" && pauseHint(text) === "unfinished") uncertain = true;
    if (decision === "stop") { silence(); return stop("stop"); }
    // Ne pas afficher « Vous avez dit » pour une phrase que personne n'a articulée.
    if (!unseen && (!pending || decision === "other")) voiceUI.transcript(text, false, gptLive);
    const refusal = /^(?:non|no|لا)(?:[\s,.،!]|$)/iu.test(text);
    if (pending) {
      if (uncertain && decision === "yes") return fail("noSpeech");
      if (decision !== "other") return decide(decision === "yes");
      // Une réponse hors sujet n'annule pas le trajet déjà validé.
      if (pending.custom && !pending.custom.open &&
          !matchesEnding(requestEnding(text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, "")))) return decide(false);
      // « Non, la salle de prière » remplace la proposition, sans accepter la première.
      if (!/^(?:no\s+(?:quiero|necesito)\b|لا\s+(?:أريد|اريد|أحتاج|احتاج))/iu.test(text))
        text = text.replace(/^(?:non|no|لا)[\s,.،!]+/iu, "").trim();
      if (!text) return pending.custom ? decide(false) : correct();
    }
    const wasCorrection = !!pending && !pending.custom;
    const correctionLanguage = wasCorrection ? pending.expected.lang : undefined;
    const previousTitle = $("intentTitle").textContent;
    hideCard();
    interrupt();
    setPhase("checking");
    status(t("waiting"));
    checking = true;
    const id = turnID;
    try {
      let answer;
      if (reuse) {
        // Une prélecture lente ne doit pas bloquer toute la requête finale.
        const timeout = setTimeout(() => reuse.controller.abort(), 450);
        try { answer = await reuse.promise; } catch { /* Reprendre sur le texte final. */ }
        finally { clearTimeout(timeout); }
        if (id !== turnID || !active()) return;
        resolving = null;
        if (answer && !completeRequest(text, answer)) answer = null;
        if (answer) metric?.("reuse");
      }
      answer ??= await preview(text, cancel.signal, wasCorrection ? null : included, correctionLanguage);
      if (id !== turnID || !active()) return;
      checking = false;
      // Bouche immobile et rien de reconnu, ou télévision déjà repérée : se taire.
      if (unseen && !answer.assist && (focus.scene.endless || answer.approximate || !shortRequest(answer, windowState())))
        return fail(focus.scene.endless ? "background" : "noSpeech");
      if (unseen) voiceUI.transcript(text, false, gptLive);
      if (cut && ["blocked", "rephrase"].includes(answer.intent)) falseInterruption(false);
      else suspicious = 0;
      // Ne retenir la langue que sur une transcription acceptée, jamais
      // sur un fragment de préécoute périmé ou sur un oui/non.
      if (answer.intent === "rephrase") return correct(answer.lang);
      if (wasCorrection && !answer.assist && (answer.intent === "blocked" ||
          (answer.intent === "chat" && (refusal || /^(?:pas|non|euh|c.est pas|je (?:ne )?veux pas|no |لا)/iu.test(text)))))
        return correct();
      const title = shortRequest(answer, windowState());
      if (uncertain && !title && !answer.assist) return fail("noSpeech");
      const intro = !uncertain && !noisyTurn && voiceUI.recognized?.(answer, text);
      // Aide immédiate, questions imprécises, refus et salutations n'attendent pas un oui.
      if (!title) return accept(text);
      onRequest?.();
      // Un autre lieu ne peut pas être accepté par le seul silence.
      const alternative = answer.intent === "pharmacy" && answer.poi === "poi.help";
      pending = { question: text, expected: answer, explicit: uncertain || (unseen && focus.scene.foreign > .9) || noisyTurn || alternative || heardInGroup || focus?.active() };
      const prompt = alternative ? answer.message : (answer.lang === "es" ? "¿" : "") + title +
        (["ar", "ma"].includes(answer.lang) ? "؟" : answer.lang === "fr" ? " ?" : "?");
      if (wasCorrection && previousTitle === prompt && (refusal || /^(?:pas |je (?:ne )?veux pas)/iu.test(text)))
        return correct();
      status("");
      // Si la transcription est incertaine, traduire uniquement la carte
      // de confirmation en attendant que le passager valide sa demande.
      drawCard(prompt, answer.lang);
      $("checkHint").textContent = t("repeatConfirm");
      metric?.("card");
      measureWait();
      say(intro ? intro + " " + prompt : prompt, answer.lang);
      afterReply();
    } catch (error) {
      if (id === turnID && !stopped) fail(error.status === 410 ? "expired" : "offline");
    }
  }
  function start(greet, message, duringReply, question) {
    $("mic").dataset.conversation = "";
    if (question) {
      device();
      return propose(question);
    }
    if (duringReply) {
      status(t("speakingNow"));
      return afterReply(ANSWER_MS);
    }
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
    checking = correcting = false;
    failure = null;
    status(t("guideQuiet"));
    overhear(150);
  }
  function release() {
    if (stopped || phase !== "guiding") return;
    resumeAfterAudio("guiding");
  }
  function resumeAfterAudio(expectedPhase) {
    clearTimeout(resumeTimer);
    const deadline = performance.now() + 16000;
    // Les derniers paquets peuvent encore sortir du haut-parleur après
    // la dernière image. Une voix bloquée ne doit pas condamner le micro.
    let tail;
    function check() {
      if (stopped || phase !== expectedPhase) return;
      // La visite se termine au milieu de sa phrase : ne pas la perdre.
      if (discreet && overheard && focus?.scene.talked && performance.now() < deadline) {
        resumeTimer = setTimeout(check, 120);
        return;
      }
      if (speaking() && performance.now() < deadline) {
        tail = performance.now() + 180;
        resumeTimer = setTimeout(check, 80);
        return;
      }
      if (speaking()) silence();
      if (tail > performance.now()) {
        resumeTimer = setTimeout(check, 100);
        return;
      }
      if (!continuous) return stop();
      clearTimeout(overhearTimer);
      discreet = overheard = false;
      setPhase("held");
      resume();
    }
    resumeTimer = setTimeout(check, 180);
  }
  // Annoncer un virage entre deux questions, sans couper une dictée en cours.
  function guide(announce) {
    if (stopped || !["listening", "guiding"].includes(phase) || pending || checking || correcting || speaking()) return false;
    // Ne pas couvrir la voix du passager par une consigne.
    if (discreet && overheard && focus?.scene.talked) return false;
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
    if (!["listening", "reply", "answer", "guiding"].includes(phase) || checking || stopped) return false;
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
    if (speaking()) {
      status(t("speakingNow"));
      afterReply(ANSWER_MS);
    } else listen();
  }
  function farewell(text, done) {
    const release = input?.farewell?.(text, done);
    if (release) input = null;
    return release;
  }
  const ask = custom => phase === "listening" && !correcting && !speaking() && propose(custom);
  return { stop, start, decide, ask, guide, hold, resume, protect, release, farewell, held: () => phase === "held",
    speak: (text, fallback, language) => input?.speak?.(text, fallback, language),
    speaking: () => input?.speaking?.(),
    cancelSpeech: keepWaiting => input?.cancelSpeech?.(keepWaiting),
    prime: () => device().prime(), busy: () => checking || !!pending || phase === "answer" };
}
