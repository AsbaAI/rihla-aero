// Deux usages de caméra éphémères (maillot et gestes). Aucune image n'est envoyée.
// Le bord de la zone échantillonnée suit le recadrage object-fit: cover de l'aperçu.
const width = 72,
  height = 40;
export function observeCamera(video, sample, finish, crop = 1) {
  let closed = false,
    pending,
    previous = -1,
    last = -Infinity;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d", { alpha: false, willReadFrequently: true });
  const byFrame = typeof video.requestVideoFrameCallback === "function";
  const timeout = setTimeout(() => end("timeout"), 15000);

  function stop() {
    if (closed) return;
    closed = true;
    clearTimeout(timeout);
    if (pending !== undefined) {
      if (byFrame) video.cancelVideoFrameCallback(pending);
      else cancelAnimationFrame(pending);
    }
    video.onerror = null;
    video.pause();
    video.srcObject?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    video.srcObject = null;
    canvas.width = 0;
  }
  function end(reason) {
    if (closed) return;
    stop();
    finish(reason);
  }
  function request() {
    pending = byFrame ? video.requestVideoFrameCallback(frame) : requestAnimationFrame(frame);
  }
  function frame(now, metadata) {
    if (closed) return;
    const stamp = metadata?.mediaTime ?? video.currentTime;
    if (stamp === previous || now - last < 95 || video.readyState < 2) return request();
    previous = stamp;
    last = now;
    const w = crop * Math.min(video.videoWidth, (video.videoHeight * 16) / 9);
    const h = (w * 9) / 16;
    let pixels;
    try {
      ctx.drawImage(
        video,
        (video.videoWidth - w) / 2,
        (video.videoHeight - h) / 2,
        w,
        h,
        0,
        0,
        width,
        height,
      );
      pixels = ctx.getImageData(0, 0, width, height).data;
    } catch {
      return end("unavailable");
    }
    const decision = sample(pixels, now);
    pixels.fill(0);
    if (decision !== null) return end(decision);
    if (!closed) request();
  }
  async function start() {
    try {
      // Le premier await laisse à l'appelant le temps de recevoir stop, y compris sans API caméra.
      await Promise.resolve();
      if (closed) return;
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 360 } },
        audio: false,
      });
      if (closed) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      video.onerror = () => end("unavailable");
      stream.getVideoTracks().forEach((t) => (t.onended = video.onerror));
      video.muted = video.playsInline = true;
      video.srcObject = stream;
      await video.play();
      if (!closed) request();
    } catch {
      end("unavailable");
    }
  }
  start();
  return stop;
}

const instructions = {
  fr: [
    "Choisissez en bougeant la main dans un cadre ou touchez votre choix. L’analyse se fait ici, sans envoi ni enregistrement d’image.",
    "Autoriser la caméra pour un geste",
    "Gardez les mains en bas un instant.",
    "Maintenez une main dans un seul cadre pendant une seconde.",
    "Arrêter la caméra",
    "Aucun geste détecté. Vous pouvez réessayer.",
    "Caméra indisponible. Touchez votre choix.",
  ],
  en: [
    "Move your hand into one box or tap a choice. Images are analysed here without being sent or saved.",
    "Allow camera for one gesture",
    "Keep your hands down for a moment.",
    "Hold one hand in a single box for one second.",
    "Stop camera",
    "No gesture detected. You can try again.",
    "Camera unavailable. Tap a choice.",
  ],
  ar: [
    "حرّك يدك داخل إطار واحد أو المس خيارك. تُحلّل الصور هنا دون إرسال أو تسجيل.",
    "السماح بالكاميرا لإشارة واحدة",
    "اترك يديك منخفضتين للحظة.",
    "ضع يداً واحدة داخل إطار واحد لمدة ثانية.",
    "إيقاف الكاميرا",
    "لم تُرصد إشارة. يمكنك إعادة المحاولة.",
    "الكاميرا غير متاحة. المس خيارك.",
  ],
  ma: [
    "دخل يدك فإطار واحد ولا اختار من الشاشة. الصور كيتعالجو هنا بلا تخزين ولا إرسال.",
    "نسمح بالكاميرا لإشارة وحدة",
    "خلّي يديك لتحت شوية.",
    "خلّي يد وحدة فإطار واحد لمدة ثانية.",
    "حبس الكاميرا",
    "ما باناش الإشارة. تقدر تعاود تجرّب.",
    "الكاميرا ما خداماش. اختار من الشاشة.",
  ],
  es: [
    "Mueve la mano a un recuadro o toca tu opción. Las imágenes se analizan aquí sin enviarlas ni guardarlas.",
    "Permitir la cámara para un gesto",
    "Mantén las manos abajo un momento.",
    "Deja una mano en un solo recuadro durante un segundo.",
    "Apagar la cámara",
    "No se detectó ningún gesto. Puedes volver a intentarlo.",
    "Cámara no disponible. Toca tu opción.",
  ],
};

// Variation relative à une référence fixe. L'aperçu est un miroir, d'où 1 - x.
// Un changement des deux côtés ou un déplacement de tout le corps est ambigu.
function motion(pixels, baseline, count) {
  const changed = [0, 0, 0];
  for (let y = 4; y < height - 4; y++) {
    for (let x = 0; x < width; x++) {
      const i = 4 * (y * width + x);
      const delta =
        Math.abs(pixels[i] - baseline[i]) +
        Math.abs(pixels[i + 1] - baseline[i + 1]) +
        Math.abs(pixels[i + 2] - baseline[i + 2]);
      if (delta < 115) continue;
      const left = width - 1 - x;
      if (left >= 3 && left < 25) changed[0]++;
      else if (left >= 47 && left < 69) changed[1]++;
      else if (left >= 25 && left < 47) changed[2]++;
    }
  }
  const cells = 22 * (height - 8);
  if (changed[2] > 0.15 * cells) return -1;
  for (let j = 0; j < count; j++) {
    if (changed[j] > 0.16 * cells && changed[1 - j] < 0.07 * cells) return j;
  }
  return -1;
}

export function openGestures({ content, lang, say, onSelect, options }) {
  if (!options?.length || options.length > 2)
    throw Error("Une ou deux options gestuelles sont nécessaires.");
  const [notice, allow, wait, hold, cancel, timeout, unavailable] =
    instructions[lang] || instructions.fr;
  function make(name, klass, text) {
    const el = document.createElement(name);
    el.className = klass;
    if (text) el.textContent = text;
    if (name === "button") el.type = "button";
    return el;
  }
  const info = make("p", "motionInfo", notice);
  const start = make("button", "major", allow);
  const panel = make("div", "motionPanel");
  const controls = make("div", "motionControls");
  const status = make("p", "motionStatus");
  status.setAttribute("role", "status");
  const video = make("video", "mirror");
  const view = make("figure", "motionView");
  const stopButton = make("button", "minor", cancel);
  view.append(video);
  panel.append(view, stopButton);
  panel.hidden = true;
  content.append(info, status, start, panel, controls);
  let closed = false,
    stop,
    baseline;
  const bars = options.map(({ id, label }) => {
    const btn = make("button", "minor", label);
    btn.dir = "auto";
    btn.onclick = () => select(id);
    controls.append(btn);
    const target = make("div", "motionTarget", label);
    target.dir = "auto";
    const bar = make("progress", "motionMeter");
    bar.max = 1;
    bar.value = 0;
    bar.setAttribute("aria-label", label);
    target.append(bar);
    view.append(target);
    return bar;
  });

  function release() {
    stop?.();
    stop = null;
    baseline?.fill(0);
    baseline = null;
    for (const bar of bars) bar.value = 0;
    panel.hidden = true;
    start.hidden = info.hidden = false;
  }
  function close() {
    closed = true;
    release();
  }
  function select(id) {
    if (closed) return;
    close();
    onSelect(id);
  }
  function respond(text) {
    status.textContent = text;
    say(text);
  }
  stopButton.onclick = () => {
    release();
    respond(notice);
    start.focus();
  };
  start.onclick = () => {
    if (closed || stop) return;
    start.hidden = info.hidden = true;
    panel.hidden = false;
    stopButton.focus();
    respond(wait);
    let first,
      previous,
      side = -1,
      begin,
      count = 0;
    stop = observeCamera(
      video,
      (pixels, now) => {
        first ??= now;
        if (!baseline) {
          if (now - first >= 850) {
            baseline = pixels.slice();
            respond(hold);
          }
          return null;
        }
        const current = motion(pixels, baseline, options.length);
        if (current === -1 || side !== current || now - previous > 480) {
          side = current;
          begin = now;
          count = 0;
        }
        previous = now;
        count++;
        const rate = Math.min((now - begin) / 1000, count / 5, 1);
        bars.forEach((bar, i) => (bar.value = i === side ? rate : 0));
        return side !== -1 && rate === 1 ? side : null;
      },
      (result) => {
        release();
        if (Number.isInteger(result)) select(options[result].id);
        else {
          respond(result === "timeout" ? timeout : unavailable);
          start.focus();
        }
      },
    );
  };
  say(notice, null, "", "preferences");
  return { close };
}
