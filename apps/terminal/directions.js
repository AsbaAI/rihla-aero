// Les façades et le balisage jaune appartiennent à la maquette de tour.js.
// Aucun repère fictif ne doit être annoncé pour une vidéo de l'exploitant.
const cues = {
  fr: {
    left: "Après le café, tournez à gauche vers",
    right: "Après le café, tournez à droite vers",
    straight: "Tout droit, suivez le panneau",
    arrival: "Fin du parcours",
  },
  en: {
    left: "After the café, turn left towards",
    right: "After the café, turn right towards",
    straight: "Keep straight and follow the sign",
    arrival: "End of route",
  },
  es: {
    left: "Después de la cafetería, gira a la izquierda hacia",
    right: "Después de la cafetería, gira a la derecha hacia",
    straight: "Sigue recto hasta el cartel",
    arrival: "Fin del recorrido",
  },
  ar: {
    left: "بعد المقهى، انعطف يساراً.",
    right: "بعد المقهى، انعطف يميناً.",
    straight: "تابع السير إلى الأمام باتجاه لوحة",
    arrival: "نهاية المسار",
  },
  ma: {
    left: "من بعد القهوة، دور على اليسر.",
    right: "من بعد القهوة، دور على الليمن.",
    straight: "كمّل نيشان وتبع البلاكة ديال",
    arrival: "نهاية الطريق",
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
  return (index, turn, playing) => {
    const changed = index !== previous || sign.dataset.turn !== turn;
    if (running && !playing) silence();
    sign.classList.toggle("playing", playing);
    running = playing;
    if (!changed) return;
    const target = name(steps[index].to);
    const message = labels[turn] + (turn === "arrival" ? " · " : " ") + "« " + target + " »";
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
