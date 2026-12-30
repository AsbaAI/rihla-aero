// Donner vie aux photos de NourIA sur le processeur graphique : lever continu,
// respiration, tête et regard jamais figés, lèvres progressives, main qui salue.
// Les images du document restent l'état de référence et le repli sans WebGL.
const FACE = new Set(["01", "04", "05", "06", "07"]);
const WIDE = new Set(["17", "18", "19", "20"]);
// Position de la tête (largeur, hauteur) et taille par rapport aux plans serrés.
const HEAD = { 17: [.5, .335, .44], 18: [.52, .277, .46], 19: [.5, .157, .46], 20: [.5, .195, .5] };
const CLOSE = [.51, .3, 1];
const TWEENS = { "17-18": 5, "18-19": 6, "19-20": 5, "01-02": 3, "01-03": 3, "01-12": 3, "01-13": 3 };
const MS = { "17-18": 280, "18-19": 330, "19-20": 300, "01-02": 330, "01-03": 300, "01-12": 340, "01-13": 340 };
export const RISE = [["18", 280], ["19", 330], ["20", 300], ["04", 480]];
export const RISE_MS = RISE.reduce((sum, [, ms]) => sum + ms, 0);

const vertex = "attribute vec2 p; varying vec2 uv; void main(){ uv=vec2(p.x,1.-p.y); gl_Position=vec4(p*2.-1.,0.,1.); }";
const fragment = `
  precision highp float;
  varying vec2 uv;
  uniform sampler2D a, b, l4, l5, l6, lids;
  uniform vec4 fromA, fromB;        // ancre source, ancre écran
  uniform vec2 zoom;
  uniform float mixing, blink, breath, wave;
  uniform vec3 head, lips, sway;    // tête, poids des lèvres, décalage et angle
  const vec2 ratio = vec2(.8, 1.);
  vec2 turn(vec2 p, vec2 pivot, float angle) {
    vec2 q = (p - pivot) * ratio;
    float c = cos(angle), s = sin(angle);
    return pivot + vec2(c*q.x - s*q.y, s*q.x + c*q.y) / ratio;
  }
  void main() {
    vec2 p = uv;
    // Poitrine et épaules : quelques pixels, amortis avant le décor.
    vec2 chest = (p - head.xy - vec2(0., .33) * head.z) / (vec2(.34, .27) * head.z);
    float body = exp(-dot(chest, chest) * 1.3);
    p.y += .0042 * breath * body * head.z;
    p.x -= (p.x - head.x) * .012 * breath * body;
    float skull = 1. - smoothstep(.7, 1.75, length((uv - head.xy) / (vec2(.165, .17) * head.z)));
    vec2 nod = turn(p, head.xy + vec2(0., .16) * head.z, sway.z) - sway.xy * head.z;
    p = mix(p, nod, skull);
    float hand = wave == 0. ? 0. : 1. - smoothstep(.65, 1.45, length((uv - vec2(.185, .43)) / vec2(.115, .19)));
    p = mix(p, turn(p, vec2(.155, .66), wave), hand);
    vec3 color = mix(texture2D(a, fromA.xy + (p - fromA.zw) / zoom.x).rgb,
                     texture2D(b, fromB.xy + (p - fromB.zw) / zoom.y).rgb, mixing);
    float mouth = 1. - smoothstep(.62, 1., length((p - vec2(.513, .345)) / vec2(.078, .0445)));
    color = mix(color, texture2D(l4, p).rgb, mouth * lips.x);
    color = mix(color, texture2D(l5, p).rgb, mouth * lips.y);
    color = mix(color, texture2D(l6, p).rgb, mouth * lips.z);
    float eyes = 1. - smoothstep(.64, 1., length((p - vec2(.505, .27)) / vec2(.123, .032)));
    color = mix(color, texture2D(lids, p).rgb, eyes * blink);
    gl_FragColor = vec4(color, 1.);
  }`;

const ease = t => t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2;
const smooth = (low, high, t) => { t = Math.max(0, Math.min(1, (t - low) / (high - low))); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;

// Étapes d'une pose à l'autre. Une pose de face remplace « 01 » dans les gestes.
export function route(from, to) {
  if (from === to) return [];
  for (const [start, end, reversed] of [[from, to, false], [to, from, true]]) {
    const key = (FACE.has(start) ? "01" : start) + "-" + end;
    if (!TWEENS[key] || (FACE.has(start) && WIDE.has(end))) continue;
    const middle = Array.from({ length: TWEENS[key] }, (_, i) => key + "-" + (i + 1));
    return [{ frames: [from, ...(reversed ? middle.reverse() : middle), to], ms: MS[key] }];
  }
  // S'asseoir : reculer la caméra, puis rejouer le lever à l'envers.
  if (to === "17") return [...(WIDE.has(from) ? [] : [{ zoom: true, frames: [from, "19"], ms: 520 }]),
    ...(from === "18" ? [] : from === "20" ? [...route("20", "19"), ...route("19", "18")] : route("19", "18")), ...route("18", "17")];
  if (WIDE.has(from) !== WIDE.has(to)) return [{ zoom: true, frames: [from, to], ms: 480 }];
  // Deux gestes successifs passent par la position de repos, comme un vrai bras.
  if (["02", "03", "12", "13"].includes(from) && ["02", "03", "12", "13"].includes(to))
    return [...route(from, "01"), ...route("01", to)];
  return [{ frames: [from, to], ms: FACE.has(from) && FACE.has(to) ? 190 : 260 }];
}

export function createLivePortrait(holder, photos) {
  const canvas = document.createElement("canvas");
  canvas.className = "livePortrait";
  // Net sur une grande borne, léger sur un téléphone ou dans une petite vignette.
  let size = 0;
  function fit() {
    const wanted = holder.clientWidth * Math.min(2, devicePixelRatio || 1) > 520 ? 800 : 480;
    if (wanted === size) return;
    size = wanted;
    canvas.width = size;
    canvas.height = size * 1.25;
    gl?.viewport(0, 0, canvas.width, canvas.height);
  }
  let gl;
  fit();
  gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });
  if (!gl) return null;
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  // Un rendu logiciel prendrait le temps de la caméra et de la voix.
  if (info && /swiftshader|llvmpipe|software rasterizer|microsoft basic render/i.test(
    gl.getParameter(info.UNMASKED_RENDERER_WEBGL))) return null;
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.bindAttribLocation(program, 0, "p");
  gl.vertexAttribPointer(gl.getAttribLocation(program, "p"), 2, gl.FLOAT, false, 0, 0);
  const at = Object.fromEntries(["a", "b", "l4", "l5", "l6", "lids", "fromA", "fromB", "zoom", "mixing",
    "blink", "breath", "wave", "head", "lips", "sway"].map(name => [name, gl.getUniformLocation(program, name)]));
  ["a", "b", "l4", "l5", "l6", "lids"].forEach((name, i) => gl.uniform1i(at[name], i));

  const between = new Map(), textures = new Map();
  const picture = name => photos.get(name) || between.get(name);
  const loaded = name => !!(picture(name)?.complete && picture(name).naturalWidth);
  // Les intermédiaires arrivent après les poses, sans retarder l'accueil.
  function preload() {
    for (const [key, count] of Object.entries(TWEENS)) for (let i = 1; i <= count; i++) {
      const image = new Image();
      image.decoding = "async";
      image.src = "/portrait/" + key + "-" + i + ".webp";
      between.set(key + "-" + i, image);
    }
  }
  function bind(unit, name) {
    gl.activeTexture(gl.TEXTURE0 + unit);
    let texture = textures.get(name);
    if (texture) {
      textures.delete(name); // Garder en fin de liste les images récentes.
    } else {
      texture = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, picture(name));
      for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
      for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, filter, gl.LINEAR);
      if (textures.size >= 34) {
        const [old, unused] = textures.entries().next().value;
        gl.deleteTexture(unused);
        textures.delete(old);
      }
    }
    textures.set(name, texture);
    gl.bindTexture(gl.TEXTURE_2D, texture);
  }

  let current = "01", queue = [], startedAt = 0, frame, last = 0, visible = true, closed = false;
  let opening = null, shape = "", nod = 0, listening = 0, blinkAt = -1e9, waveFrom = 0;
  const lips = [0, 0, 0];
  const headOf = name => HEAD[name.split("-")[0]] || CLOSE;

  function draw(now) {
    if (closed) return;
    frame = requestAnimationFrame(draw);
    // Trente images par seconde suffisent et laissent respirer le téléphone.
    if (now - last < 30) return;
    fit();
    const dt = Math.min(.12, (now - last) / 1000), t = now / 1000;
    last = now;
    while (queue.length && now - startedAt >= queue[0].ms) {
      startedAt += queue[0].ms;
      current = queue.shift().frames.at(-1);
    }
    let a = current, b = current, mixing = 0, head = headOf(current);
    let za = 1, zb = 1, placeA = [0, 0, 0, 0], placeB = [0, 0, 0, 0];
    const step = queue[0];
    if (step) {
      const progress = Math.max(0, (now - startedAt) / step.ms);
      const frames = step.frames.filter(loaded);
      const first = headOf(step.frames[0]), end = headOf(step.frames.at(-1)), p = ease(progress);
      head = first.map((v, i) => lerp(v, end[i], p));
      if (step.zoom) {
        // Travelling : le plan large s'agrandit autour du visage jusqu'au plan
        // serré, qui prend le relais quand les deux têtes coïncident.
        const inward = WIDE.has(step.frames[0]), q = inward ? p : 1 - p;
        const wide = inward ? first : end, close = inward ? end : first;
        // Aligner les têtes avant le fondu, sinon deux visages se superposent.
        const near = Math.min(1, q / .86);
        const place = [wide[0], wide[1], lerp(wide[0], close[0], near), lerp(wide[1], close[1], near)];
        const zoom = lerp(1, close[2] / wide[2], near), shown = smooth(.82, 1, q);
        [a, b] = step.frames;
        if (inward) { za = zoom; placeA = place; mixing = shown; }
        else { zb = zoom; placeB = place; mixing = 1 - shown; }
      } else {
        const position = p * (frames.length - 1), i = Math.min(frames.length - 2, Math.floor(position));
        if (frames.length > 1) {
          [a, b] = [frames[i], frames[i + 1]];
          mixing = position - i;
        }
      }
    }
    if (!loaded(a) || !loaded(b)) return;
    // Lèvres : le niveau de la voix ouvre la bouche en continu, sans palier.
    const face = !step && FACE.has(current);
    const level = opening ? Math.max(0, Math.min(1, opening())) : 0;
    const wanted = !face || current !== "01" ? [0, 0, 0] : opening
      ? [smooth(.12, .3, level) * .85, smooth(.34, .62, level) * .8, smooth(.66, .95, level) * .75]
      : ["04", "05", "06"].map(name => name === shape ? .8 : 0);
    for (let i = 0; i < 3; i++) lips[i] += (wanted[i] - lips[i]) * (1 - Math.exp(-dt / (wanted[i] > lips[i] ? .028 : .06)));
    const voice = Math.max(level, shape ? .5 : 0);
    nod += (voice - nod) * (1 - Math.exp(-dt / .16));
    const age = (now - blinkAt) / 1000;
    const blink = (face && current !== "07") ? smooth(0, .07, age) * (1 - smooth(.1, .22, age)) : 0;
    // Des périodes sans multiple commun : le mouvement ne se répète jamais.
    const drift = Math.sin(t * .53) * .55 + Math.sin(t * .91 + 1.7) * .3 + Math.sin(t * 1.63 + .4) * .15;
    const rise = Math.sin(t * .47 + 2.1) * .6 + Math.sin(t * 1.17) * .4;
    const attentive = listening * smooth(.55, 1, Math.sin(t * 1.35));
    const inhale = Math.sin(t * 1.45);
    const waving = !step && current === "03" ? 1 : 0;
    if (!waving) waveFrom = now;
    const swing = waving * Math.sin((now - waveFrom) / 1000 * 8.6) * .13 * smooth(0, .18, (now - waveFrom) / 1000);

    bind(0, a);
    bind(1, b);
    ["04", "05", "06", "07"].forEach((name, i) => bind(2 + i, loaded(name) ? name : a));
    gl.uniform4fv(at.fromA, placeA);
    gl.uniform4fv(at.fromB, placeB);
    gl.uniform2f(at.zoom, za, zb);
    gl.uniform1f(at.mixing, mixing);
    gl.uniform3fv(at.head, head);
    gl.uniform3fv(at.lips, lips);
    gl.uniform1f(at.blink, loaded("07") ? blink : 0);
    gl.uniform1f(at.breath, inhale);
    gl.uniform1f(at.wave, swing);
    gl.uniform3f(at.sway, .0052 * drift * (1 + .5 * nod), .0024 * rise + .0075 * nod + .008 * attentive,
      .017 * drift + .012 * nod * Math.sin(t * 2.3) + .03 * listening);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    if (!canvas.isConnected) holder.append(canvas);
  }
  function schedule() {
    cancelAnimationFrame(frame);
    if (!closed && visible && !document.hidden) frame = requestAnimationFrame(draw);
  }
  const watcher = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  });
  function dispose() {
    if (closed) return;
    closed = true;
    cancelAnimationFrame(frame);
    watcher.disconnect();
    document.removeEventListener("visibilitychange", schedule);
    canvas.remove();
    gl.getExtension("WEBGL_lose_context")?.loseContext();
  }
  canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    dispose();
  });
  watcher.observe(holder);
  document.addEventListener("visibilitychange", schedule);
  preload();
  schedule();
  return {
    // Reprendre depuis la dernière pose atteinte si un geste en remplace un autre.
    show(next) {
      // Pas plus de quelques étapes d'avance : rester en phase avec la voix.
      if (queue.length > 4) queue.length = 1;
      const target = queue.at(-1)?.frames.at(-1) || current;
      if (target === next) return;
      if (!queue.length) startedAt = performance.now();
      queue.push(...route(target, next));
    },
    voice(level) { opening = level; if (!level) shape = ""; },
    lips(next) { shape = next || ""; },
    listen(active) { listening = active ? 1 : 0; },
    blink() { blinkAt = performance.now(); },
    dispose,
  };
}
