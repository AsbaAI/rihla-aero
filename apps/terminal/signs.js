import { icon } from "./icons.js";
import { createSignCommands } from "./sign-commands.js";
import { recognizeSign } from "./sign-motion.js";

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
  [null, "poi.help", null, "Pointing_Up", "finger"],
];
const wordIcons = { wc: "restrooms", coffee: "cup", train: "train", prayer: "prayer", elevator: "elevator", help: "headset" };

export function openSigns({ t, lang, shared, pois, interact, onClose, select }) {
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
  let closed = false, quick = false, active = false, pending = null, library;
  let request, stopEngine, stream, watchdog, version = 0, started, seen, frames = [], release = false;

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
  function showChoices() {
    $("signQuick").setAttribute("aria-pressed", quick);
    $("signWords").setAttribute("aria-pressed", !quick);
    $("signHint").textContent = t(quick ? "signPoses" : "signIntro");
    $("signChoices").replaceChildren();
    for (const option of options) {
      if (!(quick ? option.gesture : option.word)) continue;
      const button = document.createElement("button");
      button.className = "minor";
      button.dataset.sign = option.id;
      button.append(icon(document.createElement("i"), quick ? option.symbol : wordIcons[option.word]));
      button.append(document.createTextNode(option.label));
      button.onclick = () => propose(option);
      $("signChoices").append(button);
    }
  }
  function clearChoice() {
    pending = null;
    check.hidden = true;
    $("signChoice").textContent = "";
    resetCapture();
    if (active) message(quick ? "signOne" : "signReady");
  }
  function propose(option, byCamera = false) {
    if (closed || !option) return;
    interact();
    resetCapture();
    pending = option;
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
    quick = value;
    clearChoice();
    showChoices();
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
    const ratio = video.videoHeight ? video.videoWidth / video.videoHeight : 1;
    overlay(canvas, hands, ratio);
    // Pour les raccourcis et les décisions, conserver toutes les mains
    // détectées afin qu'une seconde main invalide la commande.
    if (release || (!quick && !pending)) hands = hands.filter(inFrame);
    if (release) {
      if (hands.length) seen = now;
      if (hands.length || now - (seen ??= now) < 250) return message("signRelease");
      resetCapture();
      message(pending ? "signConfirm" : quick ? "signOne" : "signReady");
    }
    if (pending || quick) return shortcut(hands, now);
    if ((seen != null && now - seen > 450) || (started != null && now - started >= 4000)) {
      const match = recognizeSign(frames, library, ratio);
      resetCapture();
      const option = match && options.find(o => o.word === match.id);
      if (option) return propose(option, true);
      release = !!hands.length;
      return message("signUnsure");
    }
    if (hands.length) {
      started ??= now;
      seen = now;
      message("signSeen", (now - started) / 4000);
    }
    if (started != null) frames.push(hands);
  }
  function stop(key) {
    ++version;
    clearTimeout(watchdog);
    request?.abort();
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
    request = new AbortController();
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
      const [{ createSignEngine }, data] = await Promise.all([
        import("./sign-engine.js"),
        library || fetch("/vendor/signs/mosl.json", { signal: request.signal, mode: "same-origin" })
          .then(response => response.json()),
      ]);
      if (id !== version) return;
      clearTimeout(watchdog);
      if (data.version !== 1 || !data.signs?.length) throw Error("dictionary");
      library = data;
      stopEngine = createSignEngine(video, {
        onReady() {
          if (id !== version) return;
          active = true;
          message(pending ? "signConfirm" : quick ? "signOne" : "signReady");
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
  $("signWords").onclick = () => switchMode(false);
  $("signYes").onclick = confirm;
  $("signNo").onclick = clearChoice;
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
      library = null;
      $("signChoices").replaceChildren();
      for (const button of panel.querySelectorAll("button")) button.onclick = null;
      panel.oncancel = null;
    },
  };
}
