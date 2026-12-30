// Séquences du modèle articulé, calculées par tools/guidage/build_walker.py.
// 20 poses par angle. La gauche et la droite sont celles du passager, même en arabe.
function ease(a, b, value) {
  const u = Math.max(0, Math.min(1, (value - a) / (b - a)));
  return u * u * (3 - 2 * u);
}

export function walkingPose({ leg, camera, frame, arrival }, reduced = false) {
  const side = leg === "left" ? -1 : 1;
  const corner = leg !== "straight";
  const finish = arrival !== null;
  // Au virage la caméra rattrape le guide. Une fois de dos, il avance en
  // décalé du chemin central pour laisser voir les chevrons et le panneau.
  const crossed = camera > .5;
  const t = reduced ? (crossed ? .65 : .25) : camera;
  const sweep = ease(.06, .495, t);
  const follow = ease(.5, .605, t);
  const offset = corner ? side * (-.095 + .315 * sweep - .12 * follow) : -.10;
  const x = .5 + offset * (1 + .55 * ease(.79, .98, t));
  const height = .37 - .074 * ease(.04, .77, t) + .044 * ease(.79, .98, t);
  const foot = .974 - .066 * ease(.15, .82, t) - .044 * (sweep - follow);
  let view = 0;
  if (corner && !crossed) {
    const angle = t < .25 || t > .488 ? 1 : t < .34 || t > .463 ? 2 : 3;
    view = angle + (side < 0 ? 3 : 0);
  }
  if (finish) view = 7;
  const pose = finish ? (reduced ? 19 : Math.round(arrival * 19)) : (reduced ? 0 : frame % 20);
  return { x, height, foot, tile: view * 20 + pose };
}

let atlas;
export function prepareWalker() {
  if (atlas && (!atlas.complete || atlas.naturalWidth)) return;
  atlas = new Image();
  atlas.src = "/guide-walk.webp";
}

export function mountWalker(container, film) {
  prepareWalker();
  const layer = document.createElement("div");
  const sprite = document.createElement("div");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  layer.className = "walkLayer";
  layer.setAttribute("aria-hidden", "true");
  sprite.className = "walker";
  const track = document.createElement("div");
  track.className = "walkTrack";
  track.append(sprite);
  layer.append(track);
  sprite.hidden = true;
  container.append(layer);
  // La vidéo et les consignes restent disponibles si la feuille manque.
  atlas.decode().then(() => { sprite.hidden = false; }).catch(() => {});
  // Le nom est incrusté dans les anciens films de simulation (1152 × 648).
  // Recouvrir seulement le cartouche, sans toucher au trajet ou aux vidéos locales.
  const brand = film && !container.classList.contains("immersive") && document.createElement("canvas");
  if (brand) {
    brand.width = 240;
    brand.height = 100;
    brand.className = "filmBrand";
    brand.setAttribute("aria-hidden", "true");
    const ctx = brand.getContext("2d");
    ctx.fillStyle = "#10382e";
    ctx.fillRect(0, 0, 240, 100);
    ctx.font = "bold 46px Arial, sans-serif";
    ctx.fillStyle = "#9cecd2";
    ctx.fillText("NourIA", 44, 68, 182);
    container.append(brand);
  }
  // Le film est en object-fit:contain. Ne jamais marcher dans les bandes
  // latérales ni sur les bandeaux de texte, même après une rotation du téléphone.
  function fit() {
    const width = Math.min(container.clientWidth, container.clientHeight * 16 / 9);
    layer.style.width = width + "px";
    brand.style.width = width * 120 / 1152 + "px";
    brand.style.left = (container.clientWidth - width) / 2 + "px";
    brand.style.top = (container.clientHeight - width * 9 / 16) / 2 + "px";
  }
  const resize = brand ? new ResizeObserver(fit) : null;
  if (resize) {
    fit();
    resize.observe(container);
  }
  let previous, lastReduced;
  function draw(shot, turn) {
    if (previous === shot.frame && lastReduced === reduced.matches && sprite.dataset.turn === turn) return;
    previous = shot.frame;
    lastReduced = reduced.matches;
    const { x, foot, height, tile } = walkingPose(shot, lastReduced);
    sprite.dataset.turn = turn;
    sprite.dataset.tile = tile;
    sprite.style.left = x * 100 + "%";
    sprite.style.top = foot * 100 + "%";
    sprite.style.height = height * 100 + "%";
    sprite.style.backgroundPosition = (tile % 10) * 100 / 9 + "% " + Math.floor(tile / 10) * 100 / 15 + "%";
  }
  return { draw, stop() { resize?.disconnect(); layer.remove(); if (brand) brand.remove(); } };
}
