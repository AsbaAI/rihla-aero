// Les repères proviennent du même décor que l'image en cours. Aucun nom
// de commerce n'est déduit des données de vol ou des offres du passager.
const cues = {
  fr: {
    left: "Tournez à gauche vers {target}.",
    right: "Tournez à droite vers {target}.",
    straight: "Allez tout droit jusqu’au panneau {target}.",
    after: "Continuez tout droit.",
    cafe: "Au Café Atlas, ",
    crafts: "Tout droit vers {target}. À droite, Bab Fès expose l’artisanat marocain.",
    cross: "Tout droit vers {target}. À gauche, repérez le symbole de pharmacie du plan.",
    flight: "Bonne chance et bon voyage !",
    arrival: "Bonne continuation !",
    prayer: "Taqabbal Allah.",
  },
  en: {
    left: "Turn left towards {target}.",
    right: "Turn right towards {target}.",
    straight: "Go straight to the {target} sign.",
    after: "Keep going straight.",
    cafe: "At Café Atlas, ",
    crafts: "Straight towards {target}. Look right for Moroccan crafts at Bab Fès.",
    cross: "Straight towards {target}. Look for the map’s pharmacy symbol on your left.",
    flight: "Good luck and have a great flight!",
    arrival: "Enjoy the rest of your trip!",
    prayer: "Taqabbal Allah.",
  },
  es: {
    left: "Gira a la izquierda hacia {target}.",
    right: "Gira a la derecha hacia {target}.",
    straight: "Sigue recto hasta el cartel de {target}.",
    after: "Continúa recto.",
    cafe: "En el Café Atlas, ",
    crafts: "Recto hacia {target}. A la derecha, artesanía marroquí en Bab Fès.",
    cross: "Sigue recto hacia {target}. A la izquierda verás el símbolo de farmacia del plano.",
    flight: "¡Buena suerte y buen viaje!",
    arrival: "¡Que tengas un buen día!",
    prayer: "Taqabbal Allah.",
  },
  ar: {
    left: "انعطف يساراً باتجاه {target}.",
    right: "انعطف يميناً باتجاه {target}.",
    straight: "سر مباشرة حتى لوحة {target}.",
    after: "تابع السير مباشرة.",
    cafe: "عند مقهى الأطلس، ",
    crafts: "تابع السير نحو {target}. على يمينك متجر باب فاس للصناعات التقليدية المغربية.",
    cross: "سر مباشرة نحو {target}. على يسارك علامة الصيدلية المبيّنة على الخريطة.",
    flight: "بالتوفيق ورحلة سعيدة!",
    arrival: "نتمنى لكم يوماً سعيداً!",
    prayer: "تقبّل الله.",
  },
  ma: {
    left: "دور على اليسر فالاتجاه ديال {target}.",
    right: "دور على الليمن فالاتجاه ديال {target}.",
    straight: "سير نيشان حتى لبلاكة ديال {target}.",
    after: "كمّل نيشان.",
    cafe: "حدا قهوة الأطلس، ",
    crafts: "كمّل نيشان لجهة {target}. على ليمنك باب فاس ديال الصناعة التقليدية المغربية.",
    cross: "سير نيشان لجهة {target}. على يسارك غتلقى علامة الفرماسيان اللي فالخريطة.",
    flight: "بالتوفيق وطريق السلامة!",
    arrival: "نهارك مبروك!",
    prayer: "تقبّل الله.",
  },
};

const $ = (id) => document.getElementById(id);

function instruction(labels, target, step, turn, marker) {
  if (turn === "arrival") {
    const wish = step.to.startsWith("gate.") ? labels.flight : step.to === "poi.prayer" ? labels.prayer : labels.arrival;
    return target + " · " + wish;
  }
  const key = turn === "straight"
    ? (step.turn === "straight" ? marker || "straight" : "after")
    : turn;
  const message = labels[key].replace("{target}", target);
  return marker === "cafe" ? labels.cafe + message[0].toLowerCase() + message.slice(1) : message;
}

export function showDirections(steps, lang, name, announce, silence) {
  const sign = $("wayfinding");
  const labels = cues[lang] || cues.fr;
  const rows = $("steps").querySelectorAll("li:not(.pause)");
  let previous, running, message, pending;
  sign.hidden = true;
  for (const row of rows) row.removeAttribute("aria-current");
  return (index, turn, playing, finished = false, shot) => {
    const changed = index !== previous || sign.dataset.turn !== turn;
    if (running && !playing && !finished) silence();
    if (changed || running !== playing) {
      sign.classList.toggle("playing", playing);
      pending = playing;
      running = playing;
    }
    const step = steps[index];
    if (changed) {
      const target = "«" + (shot?.sign || name(step.to)) + "»";
      message = instruction(labels, target, step, turn, shot?.marker);
      rows[previous]?.removeAttribute("aria-current");
      rows[index].setAttribute("aria-current", "step");
      sign.dataset.turn = turn;
      sign.hidden = false;
      $("guidanceText").textContent = message;
      $("stepCount").textContent = index + 1 + " / " + steps.length;
      previous = index;
    }
    if (!pending) return;
    // Le premier commentaire complète la grande flèche. Attendre la fin de
    // sa voix uniquement tant que le repère est devant le passager, sans
    // conserver de minuterie après une pause ou un changement de trajet.
    const after = turn === "straight" && step.turn !== "straight";
    if (turn !== "arrival" && shot?.camera > (after ? .7 : .22)) pending = false;
    else if (announce(message, turn, after) !== false) pending = false;
  };
}
