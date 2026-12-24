// Poses originales de RIHLA Live. La voix, le capteur et la session restent
// ceux de la borne. Le portrait n’est affiché que dans la scène d’accueil.
// Départs de syllabes et respirations du fichier original greet-fr.mp3.
// Ne pas appliquer cette chronologie à une autre voix ou à une traduction.
const bonjour = [
  [0, ""], [.09, "05"], [.27, "04"], [.36, "05"], [.54, ""],
  [.90, "05"], [1.04, "04"], [1.15, ""], [1.27, "04"], [1.45, "05"],
  [1.57, "06"], [1.74, "04"], [1.94, ""],
];
export function welcomePortrait(stage) {
  const holder = stage.querySelector(".portrait");
  const main = holder.querySelector("img");
  const photos = new Map([["01", main]]);
  let current = "01", wanted = "01", gesture, interval, blink, lastZone;
  let voice, cursor, cues, elapsed;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const active = () => !document.hidden && !reduced.matches && !!stage.closest("#home") &&
    !stage.classList.contains("docked");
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
  }
  function prepare() {
    if (!main.naturalWidth) {
      stage.dataset.portrait = "unavailable";
      return;
    }
    display("01");
    for (const number of ["02", "03", "04", "11", "05", "06", "07", "08", "09", "10",
                          "12", "13", "17", "18", "19", "20"]) {
      const picture = new Image();
      picture.alt = "";
      picture.dataset.frame = number;
      picture.decoding = "async";
      picture.onload = () => { if (number === wanted) display(number); };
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
      blink = setTimeout(expression, 125);
    }, 2600 + Math.random() * 2600);
  }
  function update() {
    clearTimeout(gesture);
    const { approach, pose } = stage.dataset;
    const entering = lastZone !== approach;
    lastZone = approach;
    const move = (...frames) => {
      const [number, delay] = frames.shift();
      display(number);
      expression();
      if (frames.length && active()) gesture = setTimeout(() => move(...frames), delay);
    };
    if (stage.classList.contains("speaking") && voice && active()) {
      // Le visage du salut est décalé. Revenir à la pose de face dans
      // la pause après « bonjour », sans superposer deux bouches.
      if (pose === "wave") return move(["03", 555], ["01"]);
      if (pose === "heart") return move(["02", 420], ["01"]);
      return move(["01"]);
    }
    if (pose === "listen" || pose === "think") return move(["11"]);
    if (pose === "wave") {
      if (active() && !approach) return move(["03", 720], ["02"]);
      return move([approach === "far" ? "03" : "02"]);
    }
    if (pose === "heart") return move(["02"]);
    if (pose === "left" || pose === "right") {
      const left = pose === "left";
      return move([left ? "08" : "09", 350], [left ? "12" : "13"]);
    }
    if (stage.classList.contains("speaking")) return move(["04"]);
    if (active() && approach === "away") return move(["17"]);
    if (active() && entering && approach === "middle")
      return move(["18", 350], ["19", 430], ["20", 540], ["04"]);
    if (active() && pose === "present") return move(["13", 1150], ["04"]);
    if (active() && current === "11") return move(["10", 285], ["04"]);
    move([approach === "middle" || approach === "near" ? "04" : "01"]);
  }
  function speak(info) {
    clearInterval(interval);
    delete holder.dataset.mouth;
    voice = info;
    update();
    if (!voice || !active()) return;
    cues = articulation(voice.text);
    cursor = 0;
    elapsed = performance.now();
    let envelope = 0;
    function lips(shape) {
      if (shape && shape !== "01" && current === "01") {
        if (holder.dataset.mouth !== shape) holder.dataset.mouth = shape;
      } else if (holder.dataset.mouth) delete holder.dataset.mouth;
    }
    interval = setInterval(() => {
      if (!active()) return lips();
      // WebRTC transmet du son avant que la phrase complète soit connue.
      // Utiliser la sortie distante, jamais le micro. Respecter les silences.
      if (voice.level) {
        const rms = voice.level();
        envelope = Math.max(rms, envelope * .55);
        if (envelope < .012) return lips();
        return lips(envelope > .135 ? "06" : envelope > .064 ? "05" : "04");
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
    }, 40);
  }
  function boundary(index) {
    const next = cues?.findIndex(c => c.index >= index);
    if (!voice || !(next >= 0)) return;
    cursor = next;
    elapsed = performance.now();
  }
  reduced.addEventListener?.("change", update);
  document.addEventListener("visibilitychange", update);
  if (main.complete) prepare();
  else main.onload = main.onerror = prepare;
  return { update, speak, boundary };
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
