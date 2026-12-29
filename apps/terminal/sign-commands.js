// Six raccourcis visuels propres à la borne. Les libellés MediaPipe ne
// décrivent ni une langue des signes ni l'intention d'un passager.
const commands = new Set(["Open_Palm", "Victory", "Pointing_Up", "Closed_Fist", "Thumb_Up", "Thumb_Down"]);
const HOLD_MS = 650, MIN_FRAMES = 5, GAP_MS = 360, RELEASE_MS = 250;
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

function pose(hand) {
  const { points: p, side, gesture, score } = hand || {};
  const thumb = gesture === "Thumb_Up" || gesture === "Thumb_Down";
  if (!commands.has(gesture) || !["Left", "Right"].includes(side) ||
      !Number.isFinite(score) || score < (thumb ? .63 : .65) || score > 1 || !Array.isArray(p) || p.length !== 21)
    return null;
  for (const point of p) {
    if (!point || !Number.isFinite(point.x) || !Number.isFinite(point.y) || !Number.isFinite(point.z) ||
        point.x < 0 || point.x > 1 || point.y < 0 || point.y > 1) return null;
  }
  // Mesures relatives à la paume, indépendantes du miroir et de la main.
  const size = Math.max(distance(p[0], p[9]), distance(p[5], p[17]));
  if (size < .045 || size > .6) return null;
  // Le haut de la vidéo est y = 0. Écarter une orientation contradictoire
  // même avec un score élevé, surtout pour les réponses oui et non.
  if (gesture === "Thumb_Up" && p[2].y - p[4].y < size * .2) return null;
  if (gesture === "Thumb_Down" && p[4].y - p[2].y < size * .2) return null;
  if (gesture === "Pointing_Up" && p[5].y - p[8].y < size * .25) return null;
  if (gesture === "Victory" && distance(p[8], p[12]) < size * .15) return null;
  const x = (p[0].x + p[5].x + p[9].x + p[17].x) / 4;
  const y = (p[0].y + p[5].y + p[9].y + p[17].y) / 4;
  // Ne conserver que des nombres indépendants des buffers du détecteur.
  // Le modèle donne un score plus faible sur le pouce même quand la
  // direction est nette. Conserver les exigences de délai et de stabilité.
  return { x, y, size, side, gesture, starts: score >= (thumb ? .67 : .75) };
}

function stable(a, b) {
  const span = Math.min(a.size, b.size);
  return a.side === b.side && Math.max(a.size, b.size) <= span * 1.45 &&
    distance(a, b) <= Math.max(.028, span * .45);
}

function result(status, command = null, progress = 0) {
  return { command, progress, accepted: status === "accepted", status };
}

export function createSignCommands() {
  let first, previous, since, frames, last, locked, absent;
  function reset() {
    first = previous = absent = null;
    last = -Infinity;
    locked = false;
  }
  reset();
  function sample(hands, now) {
    // Un délai seul, un onglet suspendu ou une image en double ne
    // peuvent ni achever la pose ni réarmer une commande déjà traitée.
    if (!Number.isFinite(now) || now < 0 || now <= last || !Array.isArray(hands)) {
      first = previous = absent = null;
      return result(locked ? "release" : "uncertain");
    }
    if (now - last > GAP_MS) first = previous = absent = null;
    last = now;
    if (locked) {
      absent = hands.length ? null : absent ?? now;
      if (absent === null || now - absent < RELEASE_MS) return result("release");
      locked = false;
      absent = null;
    }
    if (hands.length !== 1) {
      first = previous = null;
      return result(hands.length ? "multiple" : "empty");
    }
    const current = pose(hands[0]);
    // Comparer également à la première vue pour exclure un balayage lent.
    if (!current || (first && (!stable(previous, current) || !stable(first, current)))) {
      first = previous = null;
      return result("uncertain");
    }
    if (!first || first.gesture !== current.gesture) {
      first = previous = null;
      if (!current.starts) return result("uncertain");
      first = current;
      since = now;
      frames = 0;
    }
    previous = current;
    frames++;
    const progress = Math.min(1, (now - since) / HOLD_MS, (frames - 1) / (MIN_FRAMES - 1));
    if (progress < 1) return result("holding", current.gesture, progress);
    first = previous = null;
    locked = true;
    return result("accepted", current.gesture, 1);
  }
  return { reset, sample };
}
