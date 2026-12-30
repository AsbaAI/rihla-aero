// Comparaison d'un signe isolé, délimité par le passager, à des variantes
// de référence. Coordonnées des mains uniquement, sans image ni identifiant.
const SAMPLES = 24, MAX_FRAMES = 240, MIN_FRAMES = 7;
const MAX_DISTANCE = .26, MIN_MARGIN = .055;
const joints = [0, 5, 9, 17, 4, 6, 8, 10, 12, 14, 16, 18, 20];
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

function hand(points, aspect, reference) {
  if (!Array.isArray(points) || points.length !== 21) return null;
  const p = [];
  let valid = 0, height = 0;
  for (const point of points) {
    if (reference && point === null) {
      p.push(null);
      continue;
    }
    const x = reference ? point?.[0] : point?.x;
    const y = reference ? point?.[1] : point?.y;
    if (!Number.isFinite(x) || !Number.isFinite(y) || x < -.02 || y < -.02 || x > 1.02 || y > 1.02)
      return null;
    p.push([x * aspect, y]);
    height += y;
    valid++;
  }
  if (valid < 15 || !p[0] || !p[5] || !p[9] || !p[17]) return null;
  // Même zone utile que dans tools/export_signs.py. Une seconde main
  // au repos en bas du cadre ne doit pas compter comme main active.
  if (height / valid <= .08 || height / valid >= .86) return null;
  const palm = Math.max(distance(p[0], p[9]), distance(p[5], p[17]));
  if (palm < .035 * Math.min(aspect, 1) || palm > .55) return null;
  const x = (p[0][0] + p[5][0] + p[9][0] + p[17][0]) / 4;
  const y = (p[0][1] + p[5][1] + p[9][1] + p[17][1]) / 4;
  // La forme conserve l'orientation de chaque doigt par rapport à la paume.
  const shape = joints.map(i => p[i] && [(p[i][0] - x) / palm, (p[i][1] - y) / palm]);
  return { x, y, palm, shape };
}

// Comparer les paumes les plus proches limite les sauts lorsqu'une main
// masque l'autre. Mesure en largeurs de paume, indépendante du cadrage.
function meanMotion(path, step) {
  let total = 0;
  for (let i = step; i < path.length; i++) {
    let now = path[i], then = path[i - step];
    if (now.length > then.length) [now, then] = [then, now];
    let motion = 0;
    for (const a of now) {
      let nearest = 3;
      for (const b of then) nearest = Math.min(nearest, Math.hypot(a.x - b.x, a.y - b.y));
      // Une paume fixe ne doit pas annuler le déplacement de l'autre.
      motion = Math.max(motion, nearest);
    }
    total += motion;
  }
  return total / (path.length - step);
}

function sequence(frames, aspect, reference = false) {
  if (!Array.isArray(frames) || frames.length > MAX_FRAMES ||
      !Number.isFinite(aspect) || aspect < .25 || aspect > 4) return null;
  const visible = [], sizes = [];
  let x = 0, y = 0, two = 0, missing = 0, gap = 0;
  for (const frame of frames) {
    if (!Array.isArray(frame) || frame.length > 2) return null;
    const row = [];
    for (const item of frame) {
      const sample = hand(reference ? item : item?.points, aspect, reference);
      if (sample) row.push(sample);
    }
    if (!row.length) {
      if (visible.length) gap++;
      continue;
    }
    if (gap > 3) return null;
    missing += gap;
    gap = 0;
    if (row.length === 2) two++;
    for (const sample of row) {
      x += sample.x;
      y += sample.y;
      sizes.push(sample.palm);
    }
    visible.push(row);
  }
  if (visible.length < MIN_FRAMES || missing > visible.length * .4) return null;
  // Une origine et une échelle communes à tout le geste conservent le trajet
  // et l'écart entre les mains. Recentrer chaque image effacerait le geste.
  const scale = sizes.sort((a, b) => a - b)[sizes.length >> 1];
  for (const row of visible) for (const sample of row) {
    sample.x = (sample.x - x / sizes.length) / scale;
    sample.y = (sample.y - y / sizes.length) / scale;
  }
  const path = Array.from({ length: SAMPLES }, (_, i) =>
    visible[Math.round(i * (visible.length - 1) / (SAMPLES - 1))]);
  // Ne pas confondre une posture fixe (même avec des doigts dont les points
  // oscillent) et un mouvement. Les variantes retenues déplacent une paume.
  let movement = 0;
  for (let i = 3; i < path.length; i++) {
    if (path[i].some(a => path[i - 3].every(b => Math.hypot(a.x - b.x, a.y - b.y) > .19))) movement++;
  }
  if (movement < 3) return null;
  // Des sauts entre images aussi grands que le déplacement sur la moitié
  // du geste indiquent une perte de suivi ou une séquence incohérente.
  // Avec deux mains, le moulinet de « café » en LSF peut revenir exactement
  // à sa position initiale à mi-parcours. Comparer aussi les décalages voisins.
  const half = SAMPLES / 2;
  const span = two > visible.length * .75
    ? Math.max(meanMotion(path, half - 2), meanMotion(path, half), meanMotion(path, half + 2))
    : meanMotion(path, half);
  if (meanMotion(path, 1) > span * .75 + .05) return null;
  return { path, two: two / visible.length, span };
}

function handCost(a, b, mirror) {
  let squares = 0, count = 0;
  for (let i = 0; i < joints.length; i++) {
    const p = a.shape[i], q = b.shape[i];
    if (!p || !q) continue;
    const dx = p[0] - mirror * q[0], dy = p[1] - q[1];
    squares += Math.min(2.5, dx * dx + dy * dy);
    count++;
  }
  if (count < 8) return 1;
  const travel = Math.hypot(a.x - mirror * b.x, a.y - b.y);
  return .65 * Math.sqrt(squares / count) + .20 * Math.min(2, travel);
}

function frameCost([a, b], [c, d], mirror) {
  // MediaPipe peut modifier l'ordre des mains lorsque les poignets se croisent.
  const ac = handCost(a, c, mirror);
  if (b && d) return Math.min(ac + handCost(b, d, mirror),
    handCost(a, d, mirror) + handCost(b, c, mirror)) / 2;
  if (b || d) return .15 + Math.min(ac, handCost(b || a, d || c, mirror));
  return ac;
}

// DTW à bande bornée. Un rythme différent est toléré sans réordonner les
// mouvements. La même réflexion horizontale vaut pour toute la séquence.
function dtw(a, b, mirror, lenient) {
  const twoHands = a.some(f => f.length === 2) && b.some(f => f.length === 2);
  let missed = 0;
  let old = new Float64Array(SAMPLES + 1).fill(Infinity);
  let row = new Float64Array(SAMPLES + 1);
  old[0] = 0;
  for (let i = 1; i <= SAMPLES; i++) {
    row.fill(Infinity);
    let nearest = Infinity;
    for (let j = Math.max(1, i - 6); j <= Math.min(SAMPLES, i + 6); j++) {
      const raw = frameCost(a[i - 1], b[j - 1], mirror);
      nearest = Math.min(nearest, raw);
      // Aux extrémités, la première main visible peut changer. Limiter
      // la pénalité des occlusions brèves pour les gestes à deux mains.
      const edge = i + j <= 6 || i + j >= 2 * SAMPLES - 4;
      const cost = twoHands ? Math.min(edge ? .20 : .56, raw) : raw;
      row[j] = cost + Math.min(old[j - 1] + cost, Math.min(row[j - 1], old[j]) + .03);
    }
    // Au-delà d'un quart des images sans voisin plausible avant écrêtage,
    // le fragment commun est insuffisant.
    if (!lenient && nearest > .45 && ++missed > SAMPLES / 4) return 1;
    [old, row] = [row, old];
  }
  return old[SAMPLES] / (2 * SAMPLES);
}

// Ressemblance de 0 à 1. 80 % correspond à la distance maximale acceptée sans
// hésiter. Ce n'est pas une probabilité : seuls des essais réels la donnent.
const similarity = distance => Math.max(0, 1 - distance * .2 / MAX_DISTANCE);
const NEAR = .6;

export function usableSign({ frames, width, height }) {
  return !!sequence(frames, width / height, true);
}

// En mode souple (choix au toucher), une main ou une amplitude différente
// éloigne la référence sans l'exclure.
function distances(frames, library, aspect, lenient = false) {
  if (library?.version !== 1 || !Array.isArray(library.signs) || library.signs.length > 100) return null;
  const input = sequence(frames, aspect);
  if (!input) return null;
  const scores = new Map();
  for (const sign of library.signs) {
    if (typeof sign?.id !== "string" || !/^[a-z][a-z0-9._-]{0,47}$/.test(sign.id)) continue;
    const ref = sequence(sign.frames, sign.width / sign.height, true);
    if (!ref) continue;
    const hands = Math.abs(input.two - ref.two) > .3;
    const amplitude = Math.max(input.span, ref.span) > 2.25 * Math.min(input.span, ref.span) + .05;
    if (!lenient && (hands || amplitude)) continue;
    const score = Math.min(dtw(input.path, ref.path, 1, lenient), dtw(input.path, ref.path, -1, lenient)) +
      (amplitude ? .05 : 0);
    if (score < (scores.get(sign.id) ?? Infinity)) scores.set(sign.id, score);
  }
  return [...scores].sort((a, b) => a[1] - b[1]);
}

// Les demandes les plus proches quand aucune n'est assez nette.
export function nearSigns(frames, library, aspect = 1) {
  return (distances(frames, library, aspect, true) || [])
    .map(([id, distance]) => ({ id, similarity: similarity(distance) }))
    .filter(sign => sign.similarity >= NEAR).slice(0, 3);
}

export function recognizeSign(frames, library, aspect = 1) {
  const ranked = distances(frames, library, aspect);
  if (!ranked) return null;
  // Comparer des sens distincts, même si deux variantes du même signe
  // arrivent en tête. La marge exprime un écart de distance, pas un taux.
  const [first, second] = ranked;
  if (!first || first[1] > MAX_DISTANCE) return null;
  const [id, distance] = first, margin = (second?.[1] ?? 1) - distance;
  if (margin < Math.max(MIN_MARGIN, distance * .25)) return null;
  return { id, distance, margin };
}
