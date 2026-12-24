"use strict";
(() => {
  const panel = document.getElementById("host");
  if (!panel) return;
  const photo = document.getElementById("host-photo");
  const caption = document.getElementById("host-caption");
  const control = document.getElementById("host-play");
  const mode = document.getElementById("host-mode");
  const video = document.getElementById("host-video");
  const greeting = "Bonjour, je suis Rihla. Choisissez votre vol pour afficher le trajet jusqu’à votre porte.";
  const src = key => "/avatar/PNG/" + key + "_RIHLA_" +
    ({"01":"face","02":"bienvenue","04":"sourire","11":"ecoute"})[key] + ".png";
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  let clip = null;
  let cycle = 0;
  let timer;
  let intro = false;
  let idle = true;
  let imageFailed = false;

  // Un calcul ou un reset annule immédiatement la séquence en cours.
  function stop() {
    cycle++;
    clearTimeout(timer);
    intro = false;
    video.onended = video.onerror = video.onplaying = null;
    video.pause();
    video.hidden = true;
    if (video.hasAttribute("src")) {
      video.removeAttribute("src");
      video.load();
    }
  }
  function pose(state, key, text) {
    panel.dataset.state = state;
    if (!imageFailed && photo.getAttribute("src") !== src(key)) photo.src = src(key);
    caption.textContent = text;
    mode.textContent = imageFailed ? "Mode texte" : "Aperçu photo";
    control.hidden = !idle || (imageFailed && !clip);
    control.textContent = intro ? "Arrêter" : clip ? "Lire l’accueil" : "Simuler une présence · 4 s";
  }
  photo.onerror = () => {
    if (photo.getAttribute("src") !== src("01")) {
      photo.src = src("01");
      return;
    }
    imageFailed = true;
    photo.hidden = true;
    mode.textContent = "Mode texte";
    if (!clip) control.hidden = true;
  };
  if (photo.complete && !photo.naturalWidth) photo.onerror();
  function respond({state, gate, minutes, advice}) {
    stop();
    idle = state === "idle";
    if (idle) return pose("idle", "01", greeting);
    if (state === "pending") return pose("pending", "11", "Je vérifie votre trajet…");
    if (state === "guide") {
      const tight = advice === "TIGHT";
      const extra = tight ? " Rendez-vous directement à la porte." :
        advice === "DETOUR" ? " Le trajet évite le centre." :
        advice === "PAUSE_SELECTED" ? " Votre pause est incluse." : "";
      return pose("guide", tight ? "11" : "04", "Porte " + gate + " · " + minutes + " min." + extra);
    }
    pose("error", "11", "Je ne peux pas confirmer ce trajet. Veuillez consulter un agent.");
  }
  function simulate() {
    intro = true;
    const current = cycle;
    let left = 4;
    function tick() {
      if (cycle !== current) return;
      if (left > 0) {
        pose("waiting","01","Présence simulée. Accueil dans " + left-- + " s…");
        timer = setTimeout(tick, 1000);
      } else {
        pose("welcome","02",greeting);
        timer = setTimeout(() => {
          if (cycle !== current) return;
          if (!reduced.matches) pose("smile","04","Bienvenue à Casablanca !");
          timer = setTimeout(() => respond({state:"idle"}), 1800);
        }, 2300);
      }
    }
    tick();
  }
  function play() {
    intro = true;
    const current = cycle;
    pose("welcome", "02", greeting);
    const fail = () => {
      if (cycle !== current) return;
      stop();
      clip = null;
      pose("idle","01","Vidéo indisponible. Choisissez votre vol ou essayez l’accueil en photos.");
    };
    video.onerror = fail;
    video.onended = () => { if (current === cycle) respond({state:"idle"}); };
    video.onplaying = () => {
      if (cycle !== current) return;
      video.hidden = false;
      mode.textContent = "Accueil vidéo";
      clearTimeout(timer);
      timer = setTimeout(fail, 20000);
    };
    timer = setTimeout(fail, 5000);
    video.src = clip;
    video.play().catch(fail);
  }
  control.onclick = () => {
    if (!idle) return;
    if (intro) return respond({state:"idle"});
    if (clip) play();
    else simulate();
  };
  window.addEventListener("rihla:avatar", e => respond(e.detail));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && intro) respond({state:"idle"});
  });
  respond({state:"idle"});
  fetch("/v1/avatar/media", {cache:"no-store"}).then(r => r.json()).then(m => {
    if (m.accueil === "/avatar/media/accueil.mp4") {
      clip = m.accueil;
      if (idle && !intro) pose("idle","01",greeting);
    }
  }).catch(() => {}); // La borne reste utilisable sans catalogue de médias.
})();
