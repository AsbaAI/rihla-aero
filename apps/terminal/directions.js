// Les façades et le balisage jaune appartiennent à la maquette de tour.js.
// Aucun repère fictif ne doit être annoncé pour une vidéo de l'exploitant.
const cues = {
  fr: {
    left: "Tournez à gauche vers",
    right: "Tournez à droite vers",
    straight: "Tout droit, suivez le panneau",
    flight: "Bonne chance et bon voyage !",
    arrival: "Bonne continuation !",
    prayer: "Taqabbal Allah.",
  },
  en: {
    left: "Turn left towards",
    right: "Turn right towards",
    straight: "Keep straight and follow the sign",
    flight: "Good luck and have a great flight!",
    arrival: "Enjoy the rest of your trip!",
    prayer: "Taqabbal Allah.",
  },
  es: {
    left: "Gira a la izquierda hacia",
    right: "Gira a la derecha hacia",
    straight: "Sigue recto hasta el cartel",
    flight: "¡Buena suerte y buen viaje!",
    arrival: "¡Que tengas un buen día!",
    prayer: "Taqabbal Allah.",
  },
  ar: {
    left: "انعطف يساراً.",
    right: "انعطف يميناً.",
    straight: "تابع السير إلى الأمام باتجاه لوحة",
    flight: "بالتوفيق ورحلة سعيدة!",
    arrival: "نتمنى لكم يوماً سعيداً!",
    prayer: "تقبّل الله.",
  },
  ma: {
    left: "دور على اليسر.",
    right: "دور على الليمن.",
    straight: "كمّل نيشان وتبع البلاكة ديال",
    flight: "بالتوفيق وطريق السلامة!",
    arrival: "نهارك مبروك!",
    prayer: "تقبّل الله.",
  },
};

const $ = (id) => document.getElementById(id);

export function showDirections(steps, lang, name, announce, silence) {
  const sign = $("wayfinding");
  const labels = cues[lang] || cues.fr;
  const rows = $("steps").querySelectorAll("li:not(.pause)");
  let previous, running;
  sign.hidden = true;
  for (const row of rows) row.removeAttribute("aria-current");
  return (index, turn, playing, finished = false) => {
    const changed = index !== previous || sign.dataset.turn !== turn;
    if (!changed && running === playing) return;
    if (running && !playing && !finished) silence();
    sign.classList.toggle("playing", playing);
    running = playing;
    if (!changed) return;
    const { to } = steps[index];
    const target = "« " + name(to) + " »";
    const wish = to.startsWith("gate.") ? labels.flight : to === "poi.prayer" ? labels.prayer : labels.arrival;
    const message = turn === "arrival" ? target + " · " + wish : labels[turn] + " " + target;
    rows[previous]?.removeAttribute("aria-current");
    rows[index].setAttribute("aria-current", "step");
    sign.dataset.turn = turn;
    sign.hidden = false;
    $("guidanceText").textContent = message;
    $("stepCount").textContent = index + 1 + " / " + steps.length;
    // Le départ a déjà été annoncé pendant la flèche plein écran.
    // Après chaque virage, laisser finir la phrase avant de changer de tronçon.
    if (playing && (index > 0 && previous !== index || turn === "arrival"))
      announce(message, turn);
    previous = index;
  };
}
