// Équivalent local du cadrage de services/vision/proximity.py. L'image carrée
// et les repères YuNet ne quittent pas le worker et sont oubliés à chaque tour.
const clipped = (n, low, high) => Math.min(high, Math.max(low, n));
const rounded = n => Math.round(n * 10000) / 10000;
const median = values => values.sort((a, b) => a - b)[values.length >> 1];

function covered(pixels, size, face) {
  const [x, y, w, h, , ly, , ry, , ny, , ml, , mr] = face;
  const row = value => Math.round((value - y) * 48 / h);
  const eyes = row((ly + ry) / 2), nose = row(ny), lips = row((ml + mr) / 2);
  if (Math.min(w, h) < 40 || eyes < 12 || eyes > 24 || nose < eyes + 4 ||
      nose > lips - 3 || lips < 29 || lips > 41 || y + h * (lips + 5) / 48 > size) return false;
  // Échantillonner seulement les bandes utiles, sur une grille de 48 × 48.
  // Luminance et deux composantes de chrominance, sans teinte de référence.
  const stride = 4 * size, step = Math.max(1, Math.round(h / 48));
  function sample(col, line) {
    const u = clipped(Math.floor(x + w * (col + .5) / 48), 0, size - 2);
    const v = clipped(Math.floor(y + h * (line + .5) / 48), 0, size - 2);
    const i = v * stride + u * 4, j = i + stride;
    // Lisser verticalement les plis réguliers d'un masque chirurgical.
    const up = i - Math.min(v, step) * stride, down = j + Math.min(size - 2 - v, step) * stride;
    const mean = c => (pixels[i+c] + pixels[i+4+c] + pixels[j+c] + pixels[j+4+c] +
      pixels[up+c] + pixels[up+4+c] + pixels[down+c] + pixels[down+4+c]) / 8;
    const r = mean(0), g = mean(1), b = mean(2);
    const light = .299 * r + .587 * g + .114 * b;
    return [light, 1.426 * (r - light), 1.128 * (b - light)];
  }
  function strip(line, left, width) {
    const average = [0, 0, 0];
    for (let col = left; col < left + width; col++) {
      const pixel = sample(col, line);
      for (let c = 0; c < 3; c++) average[c] += pixel[c] / width;
    }
    return average;
  }
  const region = [];
  for (let line = lips - 4; line <= lips + 4; line++)
    for (let col = 10; col < 38; col++) region.push(sample(col, line));
  const ref = [0, 1, 2].map(c => median(region.map(pixel => pixel[c])));
  const distance = p => Math.hypot(p[0] - ref[0], p[1] - ref[1], p[2] - ref[2]);
  // Lèvres, barbe, texture complexe ou nez découvert. Garder la synchronie
  // obligatoire chaque fois que la surface n'est pas clairement occultée.
  if (region.filter(p => distance(p) > 29).length > .15 * region.length ||
      distance(strip(nose, 21, 6)) > 28) return false;
  const brow = Math.max(eyes - 8, Math.ceil(-48 * y / h));
  if (brow >= eyes - 2) return false;
  const top = strip(brow, 14, 20);
  const chroma = (p, c) => 80 * p[c] / Math.max(60, p[0]);
  if (Math.hypot(chroma(top, 1) - chroma(ref, 1), chroma(top, 2) - chroma(ref, 2)) < 14) return false;
  const edges = [9, 21, 33].map(left => {
    let peak = 0;
    for (let line = eyes + 1; line < Math.min(nose, lips - 7); line++) {
      const after = distance(strip(line + 5, left, 6));
      if (after < 25) peak = Math.max(peak, distance(strip(line, left, 6)) - after);
    }
    return peak;
  });
  return Math.min(...edges) > 39 && median(edges) > 55;
}

function framing(face, pixels, size, scale) {
  const [x, y, w, h, , , , , , , lx, ly, rx, ry, score] = face;
  const left = Math.max(0, x), top = Math.max(0, y);
  const width = Math.min(size, x + w) - left;
  const mid = (ly + ry) / 2;
  // Sur téléphone le front peut dépasser. Conserver suffisamment de menton
  // sans faire remonter les lèvres dans la zone de mesure des yeux.
  const height = Math.min(size, y + h, mid + (mid - top) * .55) - top;
  const frame = [left, top, width, height].map(n => rounded(n / size));
  const close = w * 1.10 >= scale;
  const distance = Math.round(Math.min(9.95, scale / w) * 20) / 20;
  const result = { frame, close, distance, covered: close && covered(pixels, size, face) };
  const span = rx - lx, cx = ((lx + rx) / 2 - left) / width, cy = (mid - top) / height;
  if (score >= .90 && span >= 7 && span >= width * .20 && span <= width * .52 &&
      Math.abs(ly - ry) <= .35 * span && cx >= .35 && cx <= .65 && cy >= .62 && cy <= .86) {
    const col = Math.round(20 * cx), row = Math.round(20 * cy);
    const columns = clipped(Math.round(20 * (span / width + .12)), 8, 12);
    result.mouth = [(2 * col - columns) / 40, (2 * row - 5) / 40, columns / 20, .25];
  }
  return result;
}

export function localFraming(faces, rgba, size, reference = .2) {
  const away = { zone: "away" };
  if (!Array.isArray(faces) || !faces.length || !Number.isInteger(size) || size < 32 ||
      !ArrayBuffer.isView(rgba) || rgba.length !== size * size * 4 ||
      !Number.isFinite(reference) || reference < .08 || reference > .50)
    return away;
  const scale = reference * size, nearby = [], frontal = [];
  for (const f of faces) {
    if (f?.length !== 15 || typeof f.every !== "function" || !f.every(Number.isFinite)) return away;
    const [x, y, w, h, lx, ly, rx, ry, nx, ny, ml, yl, mr, yr, score] = f;
    const cx = (x + w / 2) / size, cy = (y + h / 2) / size;
    if (w <= 0 || w > size * 1.25 || h <= 0 || h > size * 1.5 || cy < .10 || cy > .90) continue;
    if (w >= scale / 1.75 && cx >= .04 && cx <= .96) nearby.push({ cx, w });
    const eyes = (ly + ry) / 2, mouth = (yl + yr) / 2;
    if (w / h < .50 || w / h > 1.40 || cx < .27 || cx > .73 || score < .85 || score > 1 ||
        lx < Math.max(0, x) || rx > Math.min(size, x + w) || rx - lx < .26 * w || rx - lx > .70 * w ||
        Math.abs(ry - ly) > .25 * w || Math.abs((lx + rx) / 2 - x - w / 2) > .18 * w ||
        Math.abs(nx - (lx + rx) / 2) > .32 * (rx - lx) || Math.min(ly, ry) <= Math.max(0, y) ||
        !(eyes < ny && ny < mouth && mouth < y + h) || Math.max(yl, yr) + .09 * h > size ||
        ml < Math.max(0, x) || mr > Math.min(size, x + w) || ml >= mr) continue;
    frontal.push({ cx, w, f });
  }
  const describe = target => framing(target.f, rgba, size, scale);
  if (nearby.length > 1) {
    const central = frontal.filter(p => p.w >= scale / 1.5 && Math.abs(p.cx - .5) <= .11);
    const lateral = nearby.filter(p => Math.abs(p.cx - .5) >= .24);
    if (central.length === 1 && lateral.length === nearby.length - 1 &&
        lateral.every(p => p.w <= 1.10 * central[0].w)) {
      const principal = describe(central[0]);
      return { zone: "focus", ...principal, candidates: principal.close ? [principal] : [] };
    }
    const candidates = frontal.filter(p => p.w * 1.10 >= scale)
      .sort((a, b) => Math.abs(a.cx - .5) - Math.abs(b.cx - .5)).slice(0, 3)
      .sort((a, b) => a.cx - b.cx).map(describe);
    return { zone: "group", candidates };
  }
  const target = frontal.find(p => p.w >= scale / 1.5);
  return target ? { zone: "near", ...describe(target) } : away;
}
