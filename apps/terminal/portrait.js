// Poses originales de NourIA Live. La voix, le capteur et la session restent
// ceux de la borne. Le portrait suit le passager pendant le guidage.
// Départs de syllabes et respirations du fichier original greet-fr.mp3.
// Ne pas appliquer cette chronologie à une autre voix ou à une traduction.
const bonjour = [
  [0, ""], [.09, "05"], [.27, "04"], [.36, "05"], [.54, ""],
  [.90, "05"], [1.04, "04"], [1.15, ""], [1.27, "04"], [1.45, "05"],
  [1.57, "06"], [1.74, "04"], [1.94, ""],
];
// Une seule enveloppe par réponse Realtime pour le portrait et la scène 3D.
// La source est la voix distante. Le calcul suit le temps écoulé, même à faible cadence.
export function mouthLevel(readLevel) {
  let last, peak = .02, envelope = 0;
  return () => {
    const now = performance.now();
    if (last !== undefined && now - last < 8) return envelope / peak;
    const elapsed = last === undefined ? 16 : now - last;
    last = now;
    const rms = readLevel();
    peak = Math.max(.02, rms, peak * Math.exp(-elapsed / 2000));
    envelope += (rms - envelope) * (1 - Math.exp(-elapsed / (rms > envelope ? 7 : 23)));
    return envelope / peak;
  };
}

// Le moteur animé est facultatif : la présentation hors ligne s'en passe.
export function welcomePortrait(stage, engine, missing) {
  const holder = stage.querySelector(".portrait");
  const main = holder.querySelector("img");
  const photos = new Map([["01", main]]);
  let current = "01", wanted = "01", gesture, interval, blink, lastZone;
  let voice, cursor, cues, elapsed;
  let live, rising = false, idleTimer;
  const seated = zone => ["away", "far", "middle"].includes(zone);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const active = () => !document.hidden && !reduced.matches;
  function display(number) {
    wanted = number;
    const next = photos.get(number);
    if (!main.complete || !main.naturalWidth || !next?.complete) return;
    if (!next.naturalWidth) return display("01");
    stage.dataset.portrait = "ready";
    holder.dataset.pose = number;
    if (current === number) return;
    holder.querySelector(".previous")?.classList.remove("previous");
    photos.get(current).classList.replace("front", "previous");
    next.classList.add("front");
    current = number;
    live?.show(number);
  }
  // Démarrer quand toutes les poses sont là, et s'arrêter si la personne
  // demande moins d'animations.
  function animate() {
    if (!engine || live || reduced.matches || ![...photos.values()].every(p => p.complete)) return;
    live = engine.createLivePortrait(holder, photos);
    if (!live) return engine = null;
    live.show(current);
    holder.dataset.live = "";
  }
  function prepare() {
    if (!main.naturalWidth) {
      stage.dataset.portrait = "unavailable";
      return missing?.();
    }
    display("01");
    for (const number of ["02", "03", "04", "11", "05", "06", "07", "08", "09", "10",
                          "12", "13", "17", "18", "19", "20"]) {
      const picture = new Image();
      picture.alt = "";
      picture.dataset.frame = number;
      picture.decoding = "async";
      picture.onload = () => {
        if (number === wanted) display(number);
        animate();
      };
      picture.onerror = () => { if (number === wanted) display("01"); };
      photos.set(number, picture);
      holder.append(picture);
      picture.src = "/portrait/" + number + ".webp";
    }
    // Les prises de face sont sur le même axe. Le reste du corps reste stable.
    for (const number of ["04", "05", "06", "07"]) {
      const overlay = photos.get(number).cloneNode();
      overlay.className = number === "07" ? "eyelids" : "lips";
      holder.append(overlay);
    }
    update();
  }
  function expression() {
    clearTimeout(blink);
    delete holder.dataset.blink;
    if (!active() || !["01", "04"].includes(current)) return;
    blink = setTimeout(() => {
      if (!active() || !["01", "04"].includes(current)) return;
      holder.dataset.blink = "";
      live?.blink();
      blink = setTimeout(expression, 125);
    }, 2600 + Math.random() * 2600);
  }
  // Entre deux échanges, de petits signes d'attention à intervalles irréguliers.
  function idle() {
    clearTimeout(idleTimer);
    if (!live || !active()) return;
    idleTimer = setTimeout(() => {
      const { pose, approach } = stage.dataset;
      if (live && active() && !voice && !rising && (!pose || pose === "idle") && !seated(approach) &&
          ["01", "04"].includes(current)) {
        const rest = current;
        display(rest === "01" ? "04" : Math.random() < .3 ? "11" : "01");
        gesture = setTimeout(() => { display(rest); expression(); }, 1900);
      }
      idle();
    }, 7000 + Math.random() * 6000);
  }
  function update() {
    const guiding = ["point", "left", "right"].includes(stage.dataset.pose);
    // Aucun ordre ne coupe le lever à mi-hauteur, sauf une direction à donner.
    if (rising && !guiding && !seated(stage.dataset.approach)) return;
    rising = false;
    clearTimeout(gesture);
    const { approach, pose } = stage.dataset;
    live?.listen(pose === "listen");
    const wasSeated = current === "17" && seated(lastZone);
    lastZone = approach;
    const move = (...frames) => {
      const [number, delay] = frames.shift();
      display(number);
      expression();
      if (!frames.length) idle();
      if (frames.length && active()) gesture = setTimeout(() => move(...frames), delay);
    };
    if (active() && wasSeated && approach === "near" && !guiding) {
      rising = true;
      const steps = live ? engine.RISE : [["18", 350], ["19", 430], ["20", 540], ["04", 200]];
      const stand = ([number, delay], ...rest) => {
        display(number);
        gesture = setTimeout(() => {
          if (rest.length) return stand(...rest);
          rising = false;
          update();
        }, delay);
      };
      return stand(...steps);
    }
    // Une indication conserve le geste du bon côté, même pendant la lecture.
    if (pose === "point") return move(["13", 1450], ["04"]);
    if (pose === "left" || pose === "right") {
      const left = pose === "left";
      if (!active()) return move([left ? "12" : "13"]);
      return move([left ? "08" : "09", 290], [left ? "12" : "13", 1250], ["01"]);
    }
    if (stage.classList.contains("speaking") && voice && active()) {
      // Le salut décalé ne peut pas porter les lèvres de face. Seul le
      // clip d’origine possède une pause calée après « bonjour ».
      if (pose === "wave" && !voice.greeting) return live ? move(["03", 1150], ["01"]) : move(["01"]);
      if (pose === "wave") return move(["03", 555], ["01"]);
      if (pose === "heart") return move(["02", 420], ["01"]);
      return move(["01"]);
    }
    if (active() && seated(approach) && (!pose || ["idle", "wave"].includes(pose))) return move(["17"]);
    if (pose === "listen") return move(["11", 2450], ["04", 1880], ["01"]);
    if (pose === "think") return move(["10", 370], ["11"]);
    if (pose === "wave") {
      if (active() && !approach) return move(["03", 720], ["02"]);
      if (active() && approach === "near") return move(["03", 1250], ["04", 1500], ["01"]);
      return move([approach === "far" ? "03" : "02"]);
    }
    if (pose === "heart") return move(["02"]);
    if (stage.classList.contains("speaking")) return move(["04"]);
    if (active() && pose === "present") return move(["13", 1150], ["04"]);
    if (active() && current === "11") return move(["10", 285], ["04"]);
    move([approach === "middle" || approach === "near" ? "04" : "01"]);
  }
  function speak(info) {
    clearInterval(interval);
    delete holder.dataset.mouth;
    live?.voice(info?.mouth || null);
    voice = info;
    update();
    if (!voice || !active()) return;
    cues = articulation(voice.text);
    cursor = 0;
    elapsed = performance.now();
    let previousShape = "", lastChange = 0;
    function lips(shape) {
      if (shape && shape !== "01" && current === "01") {
        if (holder.dataset.mouth !== shape) holder.dataset.mouth = shape;
      } else if (holder.dataset.mouth) delete holder.dataset.mouth;
      live?.lips(holder.dataset.mouth);
    }
    interval = setInterval(() => {
      if (!active()) return lips();
      // WebRTC transmet du son avant que la phrase complète soit connue.
      // Utiliser la sortie distante, jamais le micro. Respecter les silences.
      if (voice.mouth) {
        const opening = voice.mouth();
        const shape = opening < .2 ? "" : opening > .72 ? "06" : opening > .45 ? "05" : "04";
        const now = performance.now();
        // Ouvrir dès l’attaque. Stabiliser les changements de voyelles, sauf silence.
        if (shape !== previousShape && (!shape || shape > previousShape || now - lastChange >= 90)) {
          previousShape = shape;
          lastChange = now;
        }
        return lips(previousShape);
      }
      const audio = voice.media;
      let phase = (performance.now() - elapsed) * voice.rate;
      if (audio && Number.isFinite(audio.duration) && audio.duration > 0) {
        if (audio.paused || audio.ended) return lips();
        const seconds = audio.currentTime;
        if (voice.greeting && voice.language === "fr")
          return lips(bonjour.findLast(([at]) => seconds >= at)?.[1]);
        phase = seconds / audio.duration * cues.reduce((n, cue) => n + cue.duration, 0);
        cursor = 0;
      }
      let index = cursor;
      while (index < cues.length && phase >= cues[index].duration) phase -= cues[index++].duration;
      lips(cues[index]?.shape);
    }, voice.mouth ? 16 : 40);
  }
  function boundary(index) {
    const next = cues?.findIndex(c => c.index >= index);
    if (!voice || !(next >= 0)) return;
    cursor = next;
    elapsed = performance.now();
  }
  reduced.addEventListener?.("change", () => {
    if (reduced.matches) {
      live?.dispose();
      live = null;
      delete holder.dataset.live;
    } else animate();
    rising = false;
    update();
  });
  document.addEventListener("visibilitychange", update);
  if (main.complete) prepare();
  else main.onload = main.onerror = prepare;
  return { update, speak, boundary,
    // Temps restant avant que la personne debout puisse dire bonjour.
    standing: () => rising ? live ? engine.RISE_MS : 1520 : 0 };
}

// Approximation par groupes de voyelles, recalée à chaque frontière de mot.
function articulation(text) {
  const plain = text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
  const cues = [];
  for (const word of plain.matchAll(/[\p{L}\p{N}]+|[.,!?؟،]/gu)) {
    const sounds = word[0].match(/eau|ou|au|oi|[aeiouyويا]/gu);
    const shapes = sounds?.map(s => /[ouو]/.test(s) ? "05" : /[aiا]/.test(s) ? "06" : "04");
    for (const shape of shapes || [/\p{L}/u.test(word[0]) ? "04" : "01"])
      cues.push({ index: word.index, shape, duration: shape === "01" ? 220 : 148 });
  }
  return cues;
}
