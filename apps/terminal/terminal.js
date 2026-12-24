import { createPortrait } from "./portrait.js";
import { languages, label } from "./labels.js";
import { icon } from "./icons.js";
import { api } from "./network.js";
import { renderMap } from "./map.js";
import { playFilm } from "./film.js";
import { openVideo } from "./scan.js";
import { watchFace } from "./welcome.js";

const $ = (id) => document.getElementById(id);
const kiosk = new URLSearchParams(location.search).get("kiosk") === "B02" ? "B02" : "B01";
const t = (key) => label(key, lang);
const locale = () => ({ fr: "fr-FR", en: "en-US", ar: "ar-MA" })[lang];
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
const mins = (n) => n + " " + t("min");
function byCode(code) {
  const matches = state?.flights.filter((f) => f.code === code);
  return matches?.length === 1 ? matches[0] : null;
}
const usable = (f) => f?.state === "PLANNED" && /^gate\.(A01|A03|B04)$/.test(f.gate_id);
const station = (id) => (id.startsWith("gate.") ? id.slice(5) : t(id));
const service = (id) => state?.pois?.find((p) => p.id === id)?.[lang] || station(id);
const modal = $("modal"),
  content = $("content");
let state = null,
  lang = "fr",
  sid = "",
  creating,
  generation = 0,
  turn = 0;
let choice,
  plan,
  coffee = false,
  detour = false,
  accessible = false;
let timeout,
  refresh,
  stopCamera,
  stopTour,
  stopFilm,
  currentView = "map",
  tourVersion = 0,
  dialogVersion = 0;
let audio = false,
  speech,
  listening = false,
  lastVersion = "";
let stopWelcome,
  hasOutfit = false,
  savedCode = "",
  expires;
const portrait = createPortrait(document.querySelector(".companion"));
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
  el.hidden = !text;
  el.classList.toggle("warning", warning);
}
function say(text, options = {}) {
  if (!text || listening) return;
  portrait.present({ text, locale: locale(), audio: audio && state?.voice, ...options });
}
function respond(message, options) {
  show("reply", message);
  say(message, options);
}
function stopSpeech(mode) {
  if (speech) {
    speech.onresult = speech.onend = speech.onerror = null;
    speech.abort();
  }
  speech = null;
  listening = false;
  $("mic").setAttribute("aria-pressed", "false");
  portrait.stop(mode);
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
  dialogVersion++;
  stopCamera?.();
  stopCamera = null;
  if (modal.open) modal.close();
  content.replaceChildren();
  show("modalNotice");
}
function dialog(key) {
  dismiss();
  stopSpeech();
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
function interact() {
  clearTimeout(timeout);
  timeout = setTimeout(reset, 90000);
  $("ad").hidden = true;
}
function session() {
  if (sid) return Promise.resolve(sid);
  if (!creating) {
    const epoch = generation;
    creating = api("session", { kiosk, lang })
      .then((data) => {
        if (epoch !== generation) {
          retire(data.session_id);
          throw Error("stale session");
        }
        sid = data.session_id;
        $("end").hidden = false;
        $("welcomeCam").hidden = !stopWelcome;
        return sid;
      })
      .finally(() => {
        if (epoch === generation) creating = null;
      });
  }
  return creating;
}
async function request(path, data = {}) {
  const session_id = await session();
  return api(path, { session_id, ...data });
}
function releaseFilm() {
  stopFilm?.();
  stopFilm = null;
  $("film").hidden = $("replay").hidden = true;
}
function clearPlan() {
  releaseFilm();
  clearTimeout(refresh);
  tourVersion++;
  stopTour?.();
  stopTour = null;
  plan = null;
  $("guide").hidden = true;
  $("home").hidden = false;
  for (const id of ["tour", "map", "steps", "stats", "code", "destination", "advice"])
    $(id).replaceChildren();
}
function reset() {
  finishWelcome();
  clearTimeout(expires);
  savedCode = "";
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
  retire(sid);
  sid = "";
  creating = null;
  choice = null;
  audio = accessible = detour = coffee = false;
  $("sound").setAttribute("aria-pressed", "false");
  $("end").hidden = true;
  $("question").value = "";
  $("send").disabled = false;
  document.documentElement.classList.remove("large");
  show("reply");
  show("error");
  translate("fr");
}
function problem(e, fallback = "offline") {
  if (e.status === 410) {
    reset();
    show("error", t("expired"), true);
  } else show(modal.open ? "modalNotice" : "error", t(fallback), true);
}
function translate(next) {
  lang = languages.includes(next) ? next : "fr";
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document
    .querySelectorAll("[data-lang]")
    .forEach((el) => el.setAttribute("aria-pressed", el.dataset.lang === lang));
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  for (const id of ["mic", "access", "help", "close", "send", "question"]) {
    const key = { mic: "speak", send: "ask", question: "ask" }[id] || id;
    $(id).setAttribute("aria-label", t(key));
  }
  $("terminal").textContent = t("kiosk") + " " + kiosk;
  const other = kiosk === "B01" ? "B02" : "B01";
  $("other").textContent = kiosk + " → " + t("kiosk") + " " + other;
  $("other").href = "/?kiosk=" + other;
  $("question").placeholder = t("question");
  $("resume").hidden = kiosk !== "B02";
  $("access").setAttribute(
    "aria-pressed",
    accessible || document.documentElement.classList.contains("large"),
  );
  lastVersion = "";
  if (state) renderStatus();
  if (plan) renderGuide(currentView);
}
function renderStatus() {
  $("source").textContent = t(state.source === "simulation" ? "source" : state.source);
  $("time").textContent = time(state.clock);
  show("flow", kiosk === "B01" && !accessible && (state.busy || detour) ? t("busy") : "");
  $("scan").disabled = !state.vision || !state.scan;
  $("welcomeCam").disabled = !state.vision;
  $("welcomeCam").hidden = !!sid && !stopWelcome;
  $("clips").disabled = !state.vision;
  $("sport").disabled = false;
  $("sport").hidden = !state.match;
  $("mic").hidden = $("sound").hidden = !state.voice;
  $("services").disabled = !state.pois?.length;
  show("ad", !timeout && !sid && !modal.open && !state.present && !state.alert ? state.ad : "");
  const version = JSON.stringify([state.source, state.flights]);
  if (version === lastVersion) return;
  lastVersion = version;
  const list = $("flights");
  list.replaceChildren();
  if (!state.flights.length || state.source === "unavailable") {
    list.append(element("p", t("missing"), "warning"));
    return;
  }
  const counts = new Map();
  for (const f of state.flights) counts.set(f.code, (counts.get(f.code) || 0) + 1);
  for (const f of state.flights) {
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
      element("bdi", time(f.boarding_at)),
      element("bdi", status, "gate"),
      icon(element("i"), "go"),
    );
    btn.onclick = () => navigate({ flight_code: f.code, flight_id: f.id });
    list.append(btn);
  }
}
async function update() {
  try {
    const next = await api("status?kiosk=" + kiosk);
    const prev = state;
    state = next;
    if (next.alert && next.alert !== prev?.alert) reset();
    $("help").disabled = $("access").disabled = !!next.alert;
    $("normal").hidden = !!next.alert;
    $("alert").hidden = !next.alert;
    $("alertText").textContent = next.alert || "";
    if (next.alert) return;
    if (!next.voice && (audio || listening)) {
      stopSpeech();
      audio = false;
      $("sound").setAttribute("aria-pressed", "false");
    }
    if (stopCamera && (!next.vision || (prev?.scan && !next.scan))) dismiss();
    // La présence brute du compteur de flux ne déclenche jamais la voix.
    if (stopWelcome && !next.attention) reset();
    if (!prev) show("error");
    const changed =
      prev &&
      (next.busy !== prev.busy ||
        next.revision[0] !== prev.revision[0] ||
        next.source !== prev.source ||
        JSON.stringify(next.flights) !== JSON.stringify(prev.flights));
    renderStatus();
    if (plan && changed) navigate(choice, coffee, true);
  } catch {
    if (state) {
      state = null;
      reset();
    }
    for (const id of ["scan", "clips", "services", "sport", "welcomeCam"]) $(id).disabled = true;
    $("flights").replaceChildren();
    show("error", t("offline"), true);
  } finally {
    setTimeout(update, 3000);
  }
}

async function view(mode) {
  if (!plan) return;
  const film = plan.video;
  if (mode === "film" && !film) mode = "map";
  currentView = mode;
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
  if (mode === "film") {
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
    );
    return;
  }
  if (!open) return;
  try {
    const { mountTour } = await import("/tour/tour.js");
    if (stamp === tourVersion && plan) stopTour = mountTour($("tour"), plan, lang);
  } catch {
    if (stamp === tourVersion) {
      view("map");
      show("error", t("noTour"), true);
    }
  }
}
function renderGuide(preferred) {
  const p = plan,
    f = byCode(choice.flight_code);
  $("home").hidden = true;
  $("guide").hidden = false;
  $("code").textContent = f ? t(f.city) + " · " + f.code : t("services");
  $("destination").textContent = f
    ? t("gate") + " " + station(p.gate_id)
    : p.gate_id.startsWith("gate.")
      ? t("gate") + " " + station(p.gate_id)
      : service(p.gate_id);
  const fields = [
    ["duration", mins(p.duration_min)],
    ["arrival", time(p.arrival_at)],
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
      value.dir = "ltr";
      dd.append(value);
      line.append(element("dt", t(key)), dd);
      return line;
    }),
  );
  show(
    "advice",
    t(p.advice) + (f ? " " + t("reserve") + " · " + mins(p.reserve_min) : ""),
    p.advice === "TIGHT",
  );
  $("move").hidden = kiosk === "B02" || (!f && (!choice.poi || choice.poi === "node.checkin"));
  $("coffee").hidden = !["PAUSE_OPTION", "PAUSE_SELECTED"].includes(p.advice);
  $("coffee").querySelector("span").textContent = t(coffee ? "removeCoffee" : "addCoffee");
  renderMap($("map"), p, station, kiosk);
  $("steps").replaceChildren(
    ...p.steps.map((s) =>
      element("li", t(s.turn) + " · " + station(s.to) + " · " + mins(s.minutes)),
    ),
  );
  $("filmTab").hidden = !p.video;
  $("seconds").textContent = p.video ? p.video.duration_s + " s" : "";
  view(preferred || (p.video ? "film" : "map"));
}
function announceGuide() {
  const intro = [$("destination").textContent, mins(plan.duration_min), t(plan.advice)].join(". ");
  const step = $("steps").firstChild.textContent;
  respond(intro + " " + step, { turn: plan.steps[0].turn, stepIndex: intro.length + 1 });
}

async function navigate(target, pause = false, automatic = false) {
  stopSpeech("pending");
  const ticket = ++turn;
  const priorGate = automatic && plan?.gate_id;
  const priorVideo = automatic && plan?.video?.url;
  const priorView = currentView;
  const started = performance.now();
  clearPlan();
  show("error");
  show("reply");
  if (!automatic) {
    dismiss();
  }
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
      coffee: pause,
      accessible,
    });
    if (ticket !== turn) return;
    const p = data.payload;
    const from = kiosk === "B01" ? "node.b01" : "node.checkin";
    const flight = byCode(target.flight_code);
    const expected = target.poi || flight?.gate_id;
    let refreshIn = 55000;
    if (target.flight_code && data.source === "fids") {
      const validity = Date.parse(data.valid_until) - Date.parse(data.as_of);
      refreshIn = Math.min(refreshIn, validity - (performance.now() - started));
      if (!Number.isFinite(refreshIn) || refreshIn <= 0) throw Error("expired");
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
      !Number.isSafeInteger(p.duration_min) ||
      p.duration_min <= 0 ||
      !p.steps?.length ||
      p.node_ids[0] !== from ||
      p.node_ids.at(-1) !== expected ||
      p.steps.length !== p.node_ids.length - 1 ||
      !p.steps.every(
        (s, i) =>
          s.from === p.node_ids[i] &&
          s.to === p.node_ids[i + 1] &&
          ["straight", "left", "right"].includes(s.turn) &&
          (!accessible || s.step_free),
      )
    ) {
      throw Error("invalid guidance");
    }
    plan = p;
    choice = target;
    coffee = p.advice === "PAUSE_SELECTED";
    // À trajet inchangé, ne pas relancer la vidéo à chaque actualisation périodique.
    const samePath = automatic && priorGate === p.gate_id && priorVideo === p.video?.url;
    renderGuide(samePath ? (priorView === "film" ? "map" : priorView) : undefined);
    portrait.stop();
    if (priorGate && priorGate !== p.gate_id) respond(t("gateChanged"));
    if (!automatic) {
      $("destination").focus();
      announceGuide();
    }
    refresh = setTimeout(() => navigate(choice, coffee, true), refreshIn);
  } catch (e) {
    if (ticket !== turn) return;
    clearPlan();
    choice = null;
    portrait.stop("error");
    problem(e, "blocked");
  }
}
function assist(kind, message) {
  dialog("help");
  if (message) content.append(element("p", message));
  content.append(element("p", t("assist")));
  for (const item of kind ? [kind] : ["lost_child", "medical", "staff"]) {
    action(t(item), async (e) => {
      const version = dialogVersion;
      e.currentTarget.disabled = true;
      try {
        const out = await request("assist", { kind: item });
        if (version !== dialogVersion) return;
        content.replaceChildren(
          element("p", t("sent") + " · " + out.reference),
          element("p", t("notSent"), "warning"),
          element("p", t("assist")),
        );
      } catch (err) {
        if (version === dialogVersion) problem(err);
      }
    });
  }
}
async function ask(text) {
  if (!text) return;
  stopSpeech("pending");
  const ticket = ++turn;
  show("error");
  show("reply");
  $("question").value = "";
  $("send").disabled = true;
  try {
    const answer = await request("ask", { text, lang });
    if (ticket !== turn) return;
    if (answer.lang !== lang) translate(answer.lang);
    if (answer.assist) {
      clearPlan();
      assist(answer.assist, answer.message);
      return;
    }
    if (answer.flight_code || answer.poi) {
      // Le sous-titre, comme la parole, provient du trajet validé.
      await navigate(answer.poi ? { poi: answer.poi } : { flight_code: answer.flight_code });
    } else {
      if (answer.agent === "flight" || answer.intent === "already_here") {
        clearPlan();
        choice = null;
      }
      respond(answer.message);
    }
  } catch (e) {
    if (ticket === turn) {
      portrait.stop("error");
      problem(e);
    }
  } finally {
    if (ticket === turn) $("send").disabled = false;
  }
}
$("ask").onsubmit = (e) => {
  e.preventDefault();
  ask($("question").value.trim());
};
$("mic").onclick = () => {
  if (listening) {
    stopSpeech();
    show("reply");
    return;
  }
  if (!Recognition) {
    respond(t("voiceUnavailable"));
    return;
  }
  dialog("speak");
  content.append(element("p", t("voiceNotice")));
  action(
    t("listen"),
    () => {
      dismiss();
      try {
        stopSpeech("listening");
        speech = new Recognition();
        speech.lang = locale();
        speech.interimResults = false;
        speech.continuous = false;
        speech.onresult = (e) => {
          const question = e.results[0][0].transcript;
          stopSpeech();
          show("reply");
          ask(question);
        };
        speech.onerror = speech.onend = () => {
          stopSpeech();
          show("reply", t("voiceUnavailable"));
        };
        speech.start();
        listening = true;
        $("mic").setAttribute("aria-pressed", "true");
        show("reply", t("listening"));
      } catch {
        stopSpeech();
        respond(t("voiceUnavailable"));
      }
    },
    "major",
  );
};
$("sound").onclick = () => {
  if (!audio && !window.speechSynthesis) {
    show("reply", t("voiceUnavailable"));
    return;
  }
  audio = !audio;
  stopSpeech();
  $("sound").setAttribute("aria-pressed", audio);
  if (!audio) return;
  if (plan) announceGuide();
  else respond($("reply").textContent || t("hello") + " " + t("subtitle"));
};
$("help").onclick = () => assist();
$("access").onclick = () => {
  dialog("access");
  const large = document.documentElement.classList.contains("large");
  const options = {};
  for (const [key, value] of [
    ["large", large],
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
      accessible = options.accessible.checked;
      document.documentElement.classList.toggle("large", options.large.checked);
      $("access").setAttribute("aria-pressed", accessible || options.large.checked);
      if (state) renderStatus();
      if (plan) navigate(choice, coffee);
    },
    "major",
  );
};
$("services").onclick = () => {
  dialog("services");
  for (const p of state.pois) action(p[lang], () => navigate({ poi: p.id }));
};
$("sport").onclick = () => {
  const m = state.match;
  if (!m) return;
  dialog("sport");
  content.append(
    element("h2", m.team + " · " + m.opponent),
    element("p", [m.stadium, m.city, m.time].join(" · ")),
    element("p", t("match")),
  );
};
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
  stopWelcome?.();
  stopWelcome = null;
  $("welcomeCam").setAttribute("aria-pressed", "false");
  $("attentionPanel").hidden = true;
  $("hold").value = 0;
  $("welcomeCam").hidden = !!sid;
}
$("welcomeCam").onclick = () => {
  if (stopWelcome) return reset();
  if (sid || !state?.vision) return;
  dialog("welcomeCam");
  if (!state.attention) {
    notice("noModel", true);
    return;
  }
  content.append(element("p", t("privacyCam")));
  const canSpeak = window.speechSynthesis || state.greetings?.includes(lang);
  const speak = state.voice && canSpeak && option("camAudio", "voiceCam", true);
  const colors = option("camOutfit", "outfit");
  action(
    t("startCam"),
    () => {
      if (!state?.attention || state.alert) return dismiss();
      dismiss();
      clearTimeout(timeout);
      show("error");
      show("reply");
      $("ad").hidden = true;
      $("welcomeCam").setAttribute("aria-pressed", "true");
      $("attentionPanel").hidden = false;
      $("attentionState").textContent = t("faceWait");
      portrait.stop("presence");
      document.querySelector(".dialogue").scrollIntoView({ block: "nearest" });
      stopWelcome = watchFace({
        session,
        outfit: colors.checked,
        progress: ({ state: pose, elapsed_ms }) => {
          $("hold").value = elapsed_ms;
          $("attentionState").textContent =
            pose === "waiting"
              ? t("faceHold") + " · " + Math.floor(elapsed_ms / 1000) + " / 4 s"
              : t(pose === "multiple" ? "faceMany" : "faceWait");
        },
        ready: ({ hint, outfit }) => {
          finishWelcome();
          if (!sid || !state?.attention || document.hidden || modal.open || state.alert)
            return reset();
          interact();
          hasOutfit = outfit;
          audio = !!(speak?.checked && state.voice);
          $("sound").setAttribute("aria-pressed", audio);
          $("resume").classList.toggle("suggest", hint);
          respond(t(hint ? "suggest" : "greet"), {
            greeting: true,
            movie: !hint && state.greetings?.includes(lang) && "/portrait/greet-" + lang + ".mp4",
          });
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
  const serviceOnly = !!choice?.poi;
  if (!serviceOnly) content.append(element("p", t("code")));
  const remember = option("remember", "remember");
  const attach = hasOutfit && option("attach", "attach");
  const syncChoice = () => {
    if (attach) {
      attach.disabled = !remember.checked;
      if (attach.disabled) attach.checked = false;
    }
    confirm.disabled = serviceOnly && !remember.checked;
  };
  const confirm = action(
    t("yes"),
    async (e) => {
      const epoch = generation;
      const version = dialogVersion;
      e.currentTarget.disabled = true;
      try {
        const result = await request("transfer", {
          lang,
          remember: remember.checked,
          outfit: !!attach?.checked,
          large: document.documentElement.classList.contains("large"),
          audio,
        });
        if (epoch !== generation) return;
        const display = version === dialogVersion;
        const previous = lang;
        sid = "";
        reset();
        if (!display) return;
        interact();
        translate(previous);
        dialog("move");
        const code = element("output", result.code);
        code.dir = "ltr";
        const reusable = result.expires_in === 43200;
        if (reusable) code.className = "longCode";
        content.append(element("p", t(reusable ? "longCode" : "code")), code);
        action(t("end"), reset, "major");
        if (reusable) action(t("forget"), () => forget(result.code), "minor");
        const link = element("a", t("kiosk") + " B02");
        link.href = "/?kiosk=B02";
        content.append(link);
      } catch (err) {
        if (version === dialogVersion) {
          confirm.disabled = false;
          problem(err, err.status === 429 ? "full" : "blocked");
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
  const submit = element("button", t("yes"), "major");
  form.append(field, submit);
  content.append(form);
  field.focus();
  form.onsubmit = async (e) => {
    e.preventDefault();
    const version = dialogVersion;
    submit.disabled = true;
    try {
      const code = field.value;
      field.value = "";
      const start = performance.now();
      const data = await api("resume", { kiosk, code });
      if (version !== dialogVersion) {
        retire(data.session_id);
        return;
      }
      reset();
      interact();
      sid = data.session_id;
      accessible = data.accessible;
      if (data.remember) {
        const remaining = data.remaining_ms - (performance.now() - start);
        if (remaining <= 0) return reset();
        savedCode = code;
        $("forget").hidden = false;
        expires = setTimeout(reset, remaining);
        audio = !!(state?.voice && data.audio);
        $("sound").setAttribute("aria-pressed", audio);
        document.documentElement.classList.toggle("large", data.large);
      }
      $("end").hidden = false;
      translate(data.lang);
      navigate(
        data.poi ? { poi: data.poi } : { flight_code: data.flight_code, flight_id: data.flight_id },
      );
    } catch {
      if (version === dialogVersion) {
        notice("invalid", true);
        submit.disabled = false;
      }
    }
  };
};
async function video(clip) {
  dialog(clip || "scan");
  const version = dialogVersion;
  try {
    const id = await session();
    if (version !== dialogVersion) return;
    stopCamera = openVideo({
      clip,
      sid: id,
      holder: content,
      notice,
      settings: () => state,
      onRead: (code) => {
        const flight = byCode(code);
        dialog("confirm");
        if (!usable(flight)) {
          notice("blocked", true);
          return;
        }
        content.append(element("h2", code + " · " + t(flight.city)));
        action(t("yes"), () => navigate({ flight_code: code, flight_id: flight.id }), "major");
        action(t("no"), dismiss, "minor");
      },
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
  } catch (e) {
    if (version === dialogVersion) problem(e, "cameraError");
  }
}
function passLink() {
  const link = element("a", t("demoPass"));
  link.href = "/tickets/";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  content.append(link);
}
$("scan").onclick = () => {
  dialog("scan");
  content.append(element("p", t("cameraPrivacy")));
  action(t("start"), () => video(null), "major");
  passLink();
};
$("clips").onclick = () => {
  dialog("clips");
  for (const n of ["01", "02", "03"]) {
    action(t(n), () => video(n)).disabled = n === "02" && !state.scan;
  }
  passLink();
};
$("end").onclick = reset;
$("back").onclick = () => {
  stopSpeech();
  turn++;
  $("send").disabled = false;
  choice = null;
  coffee = detour = false;
  clearPlan();
  show("reply");
  renderStatus();
};
$("coffee").onclick = () => navigate(choice, !coffee);
$("planTab").onclick = () => view("map");
$("tourTab").onclick = () => view("tour");
$("filmTab").onclick = () => view("film");
document.querySelectorAll("[data-i]").forEach((el) => icon(el, el.dataset.i));
document.querySelectorAll("[data-lang]").forEach(
  (el) =>
    (el.onclick = () => {
      stopSpeech();
      show("reply");
      translate(el.dataset.lang);
    }),
);
window.addEventListener("pagehide", reset);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) reset();
});
// Le tactile et le clavier gardent la priorité sur un accueil en attente.
function manual(e) {
  if (stopWelcome && !e.target.closest?.("#welcomeCam")) {
    finishWelcome();
    portrait.stop();
    if (sid) api("vision/reset", { session_id: sid }).catch(() => {});
  }
  interact();
}
document.addEventListener("click", manual, true);
document.addEventListener("keydown", (event) => {
  manual(event);
  if (event.key === "Escape") stopSpeech();
});
$("clips").disabled = $("scan").disabled = $("services").disabled = true;
translate(lang);
update();
