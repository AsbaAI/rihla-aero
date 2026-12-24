// Angles horaires de l'orientation du passager face à chaque borne.
// Il n'y a qu'un départ physique à corriger. Chaque virage suivant est
// déjà exprimé par rapport au tronçon précédent dans le graphe local.
const compass = ["straight", "right", "backTurn", "left"];
const $ = (id) => document.getElementById(id);

export function orientPlan(plan, degrees = 0) {
  const first = plan.steps[0];
  const old = compass.indexOf(first.turn);
  if (old < 0 || ![0, 90, 180, 270].includes(degrees)) {
    throw Error("Invalid departure direction");
  }
  first.turn = compass[(old - degrees / 90 + 4) % 4];
  // Les panneaux sont imprimés dans l'image du film de démonstration.
  // Une rotation risquerait d'indiquer l'opposé du geste et de la consigne.
  if (degrees !== 0) plan.video = null;
}

function element(tag, name) {
  const item = document.createElement(tag);
  item.className = name;
  return item;
}

export function createGuideCue({ robot, t, say, view, canSpeak }) {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const stage = $("stage");
  const overlay = element("div", "turnCue");
  overlay.id = "turnCue";
  overlay.hidden = true;
  overlay.dir = "ltr";
  const sign = element("div", "turnSign");
  const arrow = element("div", "turnArrow");
  const heading = element("strong", "turnName");
  const detail = element("span", "turnDetail");
  sign.setAttribute("role", "status");
  sign.setAttribute("aria-atomic", "true");
  heading.dir = detail.dir = "auto";
  arrow.setAttribute("aria-hidden", "true");
  const dismiss = element("button", "turnSkip");
  dismiss.type = "button";
  const replay = element("button", "turnRepeat");
  replay.id = "repeatTurn";
  replay.type = "button";
  replay.innerHTML =
    '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 11a8 8 0 1 1 3 8M4 5v6h6"/></svg>';
  dismiss.textContent = "×";
  sign.append(arrow, heading, detail);
  overlay.append(sign, dismiss);
  document.body.append(overlay);
  $("firstTurn").append(replay);

  let timer, finish;
  function stop() {
    clearTimeout(timer);
    finish = undefined;
    $("map").classList.remove("tracing");
    if (overlay.hidden) return;
    if (stage.parentNode === overlay) {
      $("stageSlot").append(stage);
      robot.act("idle");
    }
    overlay.hidden = true;
    heading.textContent = detail.textContent = "";
  }
  overlay.onclick = () => finish?.();
  reduced.addEventListener("change", () => {
    if (reduced.matches) stop();
  });
  document.addEventListener("keydown", (e) => {
    if (!overlay.hidden && e.key === "Escape") finish?.();
  });
  // Une sélection tactile de carte, film ou visite 3D prime sur les délais.
  // view() et clearPlan() invoquent stop() pour toute transition, y compris
  // lors d'un changement de vol, de langue ou d'une actualisation de trajet.
  function start({ plan, preferred, resume, atShop, shop, seconds = 4, size = 100 }) {
    stop();
    const { turn } = plan.steps[0];
    const text = $("firstStep").textContent;
    replay.hidden = !!atShop;
    replay.setAttribute("aria-label", t("replay") + " · " + text);
    replay.dataset.short = t("replay");
    replay.title = replay.getAttribute("aria-label");
    const replayEnabled = () => !$("guide").hidden && !$("modal").open && !document.hidden;
    const staying = plan.advice === "STAY_SELECTED";
    const autoFilm = () => !plan.coupon && !shop && !staying && !!plan.video && !reduced.matches;
    const duration = Math.min(12, Math.max(0, seconds)) * 1000;
    const urgent = ["LATE", "TIGHT"].includes(plan.timing);

    function show(manual) {
      if (!replayEnabled()) return stop();
      if (stage.parentNode !== $("stageSlot")) return stop();
      $("map").classList.remove("tracing");
      overlay.dataset.turn = turn;
      overlay.style.setProperty("--arrow-scale", String(Math.min(125, Math.max(60, size)) / 100));
      dismiss.setAttribute("aria-label", t("close"));
      heading.textContent = t(turn);
      // L'intitulé contient aussi la station traduite et la durée du tronçon.
      detail.textContent = text.split(" · ").slice(1).join(" · ");
      overlay.hidden = false;
      overlay.append(stage);
      const minimum = duration || 4000;
      // La fin réelle de la voix prime sur le délai, y compris en débit lent.
      // Un moteur de synthèse sans événement de fin ne doit pas bloquer la borne.
      const started = performance.now();
      const limit = 18000;
      robot.act(turn === "left" || turn === "right" ? turn : "present", limit);
      finish = () => {
        stop();
        if (autoFilm() && replayEnabled()) view("film");
      };

      // Sur un vol, l’annonce complète contient déjà la première direction.
      // Pour un service, attendre la fin de l’introduction puis dire la direction.
      let pending = manual || plan.advice === "SERVICE";
      let until = started + minimum;
      function advance() {
        const now = performance.now();
        if (now >= started + limit) return finish();
        if (pending && (manual || canSpeak())) {
          pending = false;
          say(text);
          until = Math.max(until, now + minimum);
        }
        if (!pending && now >= until && canSpeak()) return finish();
        const nextCheck = !pending && now < until ? until - now : 120;
        timer = setTimeout(advance, Math.min(nextCheck, started + limit - now));
      }
      advance();
    }

    replay.onclick = () => {
      if (!replayEnabled()) return;
      view("map");
      show(true);
    };
    if (preferred || reduced.matches || atShop || !duration || staying) {
      view(preferred || (autoFilm() ? "film" : "map"), resume);
      return;
    }
    view("map");
    // Laisser le plan entier visible après le tracé, avant le geste.
    const delay = urgent ? 1800 : Math.min(7000, 4000 + 600 * (plan.steps.length - 1));
    const hold = urgent ? 700 : 1500;
    $("map").style.setProperty("--travel-time", delay - hold - 200 + "ms");
    $("map").classList.add("tracing");
    timer = setTimeout(() => show(false), delay);
  }
  return { start, stop };
}
