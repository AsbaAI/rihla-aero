import { icon } from "./icons.js";
import { createSignCommands } from "./sign-commands.js";
import { createLessons, LESSONS } from "./sign-lessons.js";
import { nearSigns, recognizeSign } from "./sign-motion.js";

const $ = id => document.getElementById(id);
const stopTracks = stream => stream?.getTracks().forEach(track => track.stop());
const fingers = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 10, 11, 12],
  [9, 13, 14, 15, 16], [13, 17, 18, 19, 20], [17, 0]];

// Même fenêtre que tools/export_signs.py. Une main baissée peut rester
// visible sans faire démarrer le signe suivant ni empêcher la validation.
function inFrame({ points }) {
  if (points?.length !== 21) return false;
  const y = points.reduce((sum, p) => sum + p.y, 0) / 21;
  return y > .08 && y < .86 &&
    points.every(p => p.x >= -.02 && p.x <= 1.02 && p.y >= -.02 && p.y <= 1.02);
}

// Seuls les repères sont dessinés. La vidéo reste affichée par le navigateur.
function overlay(canvas, hands, aspect) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  if (canvas.width !== Math.round(480 * aspect) || canvas.height !== 480) {
    canvas.width = Math.round(480 * aspect);
    canvas.height = 480;
  }
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#97ffe3";
  ctx.lineWidth = 2;
  ctx.lineJoin = "round";
  ctx.fillStyle = "#fff2ac";
  ctx.shadowColor = "#04211d";
  ctx.shadowBlur = 3;
  for (const { points } of hands) {
    ctx.beginPath();
    for (const finger of fingers) {
      for (const [i, index] of finger.entries()) {
        const { x, y } = points[index];
        ctx[i ? "lineTo" : "moveTo"](x * canvas.width, y * canvas.height);
      }
    }
    ctx.stroke();
    for (const index of [4, 8, 12, 16, 20]) {
      const { x, y } = points[index];
      ctx.beginPath();
      ctx.arc(x * canvas.width, y * canvas.height, 4, 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}

const actions = [
  ["wc", "poi.wc", null, "Victory", "two"],
  ["coffee", "poi.cafe", "signCafe", "Closed_Fist", "fist"],
  ["train", "poi.train", "signTrain"],
  ["prayer", "poi.prayer", "signPrayer"],
  ["elevator", "elevator", "signElevator"],
  ["help", "help", "signHelp", "Open_Palm", "palm"],
  ["advice", "poi.help", null, "Pointing_Up", "finger"],
  ["flight", "flights", "signFlight"],
];
const wordIcons = { wc: "restrooms", coffee: "cup", train: "train", prayer: "prayer", elevator: "elevator", help: "headset", advice: "pin", flight: "flight" };
// Le vocabulaire tactile reste accessible si l'autorisation vidéo est refusée.
const vocabularies = {
  mosl: ["wc", "coffee", "train", "prayer", "elevator", "help"],
  lsf: ["wc", "coffee", "train", "elevator", "advice"],
  asl: ["wc", "coffee", "train", "help"],
};

// Proposé au toucher tant qu'aucun exemple n'a été enseigné.
const extras = ["flight"];

export function openSigns({ t, lang, language, setLanguage, shared, pois, interact, onClose, select }) {
  const panel = $("signDialog"), canvas = $("signOverlay");
  const video = document.createElement("video");
  video.id = "signVideo";
  video.muted = video.autoplay = video.playsInline = true;
  video.setAttribute("aria-hidden", "true");
  const check = $("signCheck"), status = $("signStatus"), meter = $("signMeter").firstElementChild;
  const commands = createSignCommands();
  const options = actions.flatMap(([word, id, key, gesture, symbol]) => {
    const poi = pois.find(p => p.id === id);
    if (!poi && id.startsWith("poi.")) return [];
    return [{ word, id, gesture, symbol, label: key ? t(key) : poi[lang], name: poi?.[lang] || t(key) }];
  });
  const languages = $("signLanguages").querySelectorAll("[data-sign-lang]");
  const libraries = new Map();
  // Réservé à l'équipe : ouvrir la borne avec ?signes=apprendre.
  const teaching = new URLSearchParams(location.search).get("signes") === "apprendre";
  const lessons = createLessons();
  let lesson = null;
  const near = $("signNear");
  function library() {
    const taught = lessons.list(language), base = libraries.get(language)?.signs;
    return base || taught.length ? { version: 1, signs: [...taught, ...(base || [])] } : null;
  }
  function clearNear() {
    near.hidden = true;
    near.replaceChildren();
  }
  let closed = false, quick = false, active = false, pending = null, loading, after = 0;
  let stopEngine, stream, watchdog, version = 0, started, seen, frames = [], release = false;

  function message(key, progress = 0) {
    if (status.dataset.state !== key) {
      status.dataset.state = key;
      status.textContent = t(key);
    }
    meter.style.transform = "scaleX(" + progress + ")";
  }
  function resetCapture() {
    frames = [];
    started = seen = null;
    commands.reset();
    release = false;
  }
  function ready() {
    if (!active) return;
    if (pending || quick) return message(pending ? "signConfirm" : "signOne");
    if (!near.hidden) return message("signNear");
    if (lesson) return message("signShow");
    message(library() ? "signReady" : loading ? "signModel" : "signFailed");
  }
  async function loadLibrary() {
    loading?.abort();
    loading = null;
    if (quick || !stream || libraries.has(language)) return ready();
    const code = language;
    const controller = loading = new AbortController();
    ready();
    const timeout = setTimeout(() => controller.abort(), 12000);
    try {
      const response = await fetch("/vendor/signs/" + code + ".json", {
        signal: controller.signal, mode: "same-origin",
      });
      if (!response.ok) return;
      const data = await response.json();
      const words = vocabularies[code];
      if (loading !== controller || data.version !== 1 || (data.language ?? "mosl") !== code ||
          !Array.isArray(data.signs) || !data.signs.every(s => words.includes(s.id) && Array.isArray(s.frames)) ||
          !words.every(id => data.signs.some(s => s.id === id))) return;
      libraries.set(code, data);
    } catch {
      // Aucun repli sur une autre langue. Conserver la saisie et les raccourcis.
    } finally {
      clearTimeout(timeout);
      if (loading === controller) {
        loading = null;
        ready();
      }
    }
  }
  function showChoices() {
    for (const button of languages)
      button.setAttribute("aria-pressed", !quick && button.dataset.signLang === language);
    $("signQuick").setAttribute("aria-pressed", quick);
    $("signWords").setAttribute("aria-pressed", !quick);
    $("signHint").textContent = t(quick ? "signPoses" : teaching ? "signTeach" : "signIntro");
    $("signLesson").hidden = quick || !teaching;
    $("signForget").disabled = !lesson || !lessons.count(language, lesson);
    $("signChoices").replaceChildren();
    for (const option of options) {
      if (!(quick ? option.gesture : teaching || vocabularies[language].includes(option.word) ||
          extras.includes(option.word) || lessons.count(language, option.word))) continue;
      const button = document.createElement("button");
      button.className = "minor";
      button.dataset.sign = option.id;
      button.append(icon(document.createElement("i"), quick ? option.symbol : wordIcons[option.word]));
      let label = option.label;
      if (!quick && option.word === "advice") label = t("signAdvice");
      if (!quick && option.word === "train" && language === "lsf") label = option.name;
      if (!quick && option.word === "train" && language === "asl") label = t("signFastTrain");
      button.append(document.createTextNode(label));
      if (!quick && (teaching || extras.includes(option.word))) {
        const count = lessons.count(language, option.word);
        const detail = teaching ? count + "/" + LESSONS : count ? "" : t("signTap");
        if (detail) button.append(document.createElement("small"));
        if (detail) button.lastChild.textContent = detail;
      }
      if (teaching && !quick) button.setAttribute("aria-pressed", lesson === option.word);
      button.onclick = () => {
        if (!teaching || quick) return propose(option);
        interact();
        lesson = lesson === option.word ? null : option.word;
        resetCapture();
        clearNear();
        showChoices();
        ready();
      };
      $("signChoices").append(button);
    }
  }
  function clearChoice() {
    pending = null;
    check.hidden = true;
    clearNear();
    $("signChoice").textContent = "";
    resetCapture();
    ready();
  }
  function propose(option, byCamera = false) {
    if (closed || !option) return;
    interact();
    resetCapture();
    pending = option;
    clearNear();
    release = byCamera || !!stream;
    check.hidden = false;
    const punctuation = ["ar", "ma"].includes(lang) ? "؟" : lang === "fr" ? " ?" : "?";
    $("signChoice").textContent = (lang === "es" ? "¿" : "") + option.name + punctuation;
    message(active ? "signConfirm" : "signTouch");
    check.scrollIntoView({ block: "nearest" });
  }
  function confirm() {
    if (closed || !pending) return;
    interact();
    select(pending.id);
  }
  function switchMode(value) {
    after = performance.now();
    quick = value;
    lesson = null;
    clearChoice();
    showChoices();
    loadLibrary();
  }
  // Entre 60 et 80 % de ressemblance, ou deux sens trop proches : laisser la
  // personne choisir au toucher plutôt que deviner ou répondre non reconnu.
  function suggest(found) {
    clearNear();
    for (const { id, similarity } of found) {
      const option = options.find(o => o.word === id);
      if (!option) continue;
      const button = document.createElement("button");
      button.className = "minor";
      button.dataset.near = option.id;
      button.append(icon(document.createElement("i"), wordIcons[id]), document.createTextNode(option.name));
      const rate = document.createElement("small");
      rate.textContent = Math.round(similarity * 100) + " %";
      button.append(rate);
      button.onclick = () => propose(option);
      near.append(button);
    }
    near.hidden = !near.childElementCount;
    message(near.hidden ? "signUnsure" : "signNear");
  }
  function shortcut(hands, now) {
    const { command, status, progress, accepted } = commands.sample(hands, now);
    const option = options.find(o => o.gesture === command);
    const decision = command === "Thumb_Up" || command === "Thumb_Down";
    if (accepted && pending && decision) {
      if (command === "Thumb_Up") confirm();
      else {
        clearChoice();
        release = true;
      }
    } else if (accepted && !pending && option) propose(option, true);
    else if (status === "holding" && (pending ? decision : option)) message("signHold", progress);
    else if (status === "release") message("signRelease");
    else message(pending ? "signConfirm" : "signOne");
  }
  function frame(hands, now) {
    if (now < after) return; // Image en cours de traitement avant un changement de langue.
    const ratio = video.videoHeight ? video.videoWidth / video.videoHeight : 1;
    overlay(canvas, hands, ratio);
    // Pour les raccourcis et les décisions, conserver toutes les mains
    // détectées afin qu'une seconde main invalide la commande.
    if (release || (!quick && !pending)) hands = hands.filter(inFrame);
    if (release) {
      if (hands.length) seen = now;
      if (hands.length || now - (seen ??= now) < 250) return message("signRelease");
      resetCapture();
      ready();
    }
    if (pending || quick) return shortcut(hands, now);
    const references = library();
    if (!references && !lesson) return;
    if ((seen != null && now - seen > 450) || (started != null && now - started >= 4000)) {
      const captured = frames;
      resetCapture();
      if (lesson) {
        const saved = lessons.add(language, lesson, captured, ratio);
        release = !!hands.length;
        showChoices();
        return message(saved ? "signLearned" : "signRetake");
      }
      const match = recognizeSign(captured, references, ratio);
      const option = match && options.find(o => o.word === match.id);
      if (option) return propose(option, true);
      release = !!hands.length;
      return suggest(nearSigns(captured, references, ratio));
    }
    if (hands.length) {
      if (started == null) clearNear();
      started ??= now;
      seen = now;
      message("signSeen", (now - started) / 4000);
    }
    if (started != null) frames.push(hands);
  }
  function stop(key) {
    ++version;
    clearTimeout(watchdog);
    loading?.abort();
    loading = null;
    stopEngine?.();
    stopEngine = null;
    active = false;
    resetCapture();
    if (stream) {
      stream.getVideoTracks().forEach(track => { track.onended = null; });
      stopTracks(stream);
      stream = null;
    }
    video.pause();
    video.srcObject = null;
    video.remove();
    canvas.width = 0;
    $("signPause").hidden = true;
    $("signRetry").hidden = false;
    panel.classList.add("signOffline");
    if (key) message(key);
  }
  async function start(borrowed) {
    if (closed) return stopTracks(borrowed);
    stop();
    const id = version;
    panel.classList.remove("signOffline");
    $("signRetry").hidden = true;
    $("signPause").hidden = false;
    message("signLoading");
    try {
      const media = borrowed || await navigator.mediaDevices.getUserMedia({
        audio: false, video: { facingMode: { ideal: "user" }, width: { ideal: 720 }, frameRate: { ideal: 24 } },
      });
      if (id !== version) return stopTracks(media);
      stream = media;
      media.getAudioTracks().forEach(track => track.stop());
      const track = media.getVideoTracks()[0];
      if (track?.readyState !== "live") return stop("signDenied");
      track.onended = () => { if (id === version) stop("signDenied"); };
      canvas.before(video);
      video.srcObject = media;
      watchdog = setTimeout(() => stop("signDenied"), 8000);
      await video.play();
      if (id !== version) return;
      message("signModel");
      clearTimeout(watchdog);
      watchdog = setTimeout(() => stop("signFailed"), 30000);
      loadLibrary();
      const { createSignEngine } = await import("./sign-engine.js");
      if (id !== version) return;
      clearTimeout(watchdog);
      stopEngine = createSignEngine(video, {
        onReady() {
          if (id !== version) return;
          active = true;
          ready();
        },
        onFrame(hands, now) {
          if (id === version && active && !document.hidden) frame(hands, now);
        },
        onError() { if (id === version) stop("signFailed"); },
      });
    } catch {
      if (id === version) stop(stream ? "signFailed" : "signDenied");
    }
  }
  $("signClose").setAttribute("aria-label", t("close"));
  $("signClose").onclick = onClose;
  panel.oncancel = event => {
    event.preventDefault();
    onClose();
  };
  $("signPause").textContent = t("signStop");
  $("signPause").onclick = () => stop("signTouch");
  $("signRetry").onclick = () => start();
  $("signQuick").onclick = () => switchMode(true);
  for (const button of languages) button.onclick = () => {
    const code = button.dataset.signLang;
    if (!Object.hasOwn(vocabularies, code)) return;
    interact();
    language = code;
    setLanguage(code);
    switchMode(false);
  };
  $("signWords").onclick = () => switchMode(false);
  $("signYes").onclick = confirm;
  $("signNo").onclick = clearChoice;
  $("signForget").onclick = () => {
    if (!lesson) return;
    lessons.clear(language, lesson);
    showChoices();
  };
  $("signExport").onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([lessons.export()], { type: "application/json" }));
    link.download = "rihla-signes.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  $("signImport").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file || file.size > 6e6) return;
    try {
      lessons.import(await file.text());
      if (!closed) message("signLearned");
    } catch {
      if (!closed) message("signFailed");
    }
    if (!closed) showChoices();
  };
  $("signText").onclick = () => select("write");
  $("signServices").onclick = () => select("services");
  switchMode(false);
  panel.showModal();
  panel.scrollTop = 0;
  start(shared);
  return {
    close() {
      closed = true;
      stop();
      clearChoice();
      libraries.clear();
      $("signChoices").replaceChildren();
      for (const button of panel.querySelectorAll("button")) button.onclick = null;
      panel.oncancel = null;
    },
  };
}
