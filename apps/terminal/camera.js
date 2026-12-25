/** Camera test for the private web demo. Each JPEG is sent only after the user opts in. */
const copy = {
  flow: ["Flux", "Flow", "Flujo", "التدفق", "الحركة"],
  ticket: ["Billet", "Boarding pass", "Tarjeta", "بطاقة الصعود", "التذكرة"],
  privacy: [
    "Jusqu’à deux images par seconde seront analysées sur le serveur privé, sans enregistrement. Cadrez uniquement des volontaires et des billets fictifs.",
    "Up to two images per second are processed on the private server and not saved. Only include consenting people and demo tickets.",
    "El servidor privado procesa hasta dos imágenes por segundo sin guardarlas. Enfoca solo a quienes den su consentimiento y usa billetes ficticios.",
    "يحلّل الخادم الخاص صورتين في الثانية كحد أقصى دون حفظهما. صوّر المتطوعين بموافقتهم فقط واستعمل تذاكر تجريبية.",
    "الخادم الخاص كيحلل حتى جوج تصاور فالثانية بلا تخزين. صوّر غير الناس اللي وافقو واستعمل غير تذاكر التجربة.",
  ],
  demos: [
    "Ouvrez un QR de test sur un autre écran.",
    "Open a test QR code on another screen.",
    "Abre un QR de prueba en otra pantalla.",
    "افتح رمزاً للتجربة على شاشة أخرى.",
    "حلّ رمز التجربة فشاشة أخرى.",
  ],
  start: [
    "Accepter et activer",
    "Accept and start",
    "Aceptar y activar",
    "موافقة وتشغيل",
    "موافق، شعل الكاميرا",
  ],
  close: ["Fermer", "Close", "Cerrar", "إغلاق", "سدّ"],
  wait: ["Connexion…", "Connecting…", "Conectando…", "جارٍ الاتصال…", "كنتاصلو…"],
  stop: ["Arrêter la caméra", "Stop camera", "Apagar cámara", "إيقاف الكاميرا", "طفي الكاميرا"],
  swap: ["Retourner", "Flip camera", "Girar cámara", "تبديل الكاميرا", "بدّل الكاميرا"],
  count: ["Personnes", "People", "Personas", "أشخاص", "الناس"],
  motion: ["Mouvements", "Motion", "Movimiento", "حركات", "الحركة"],
  cross: ["Passages", "Crossings", "Cruces", "عبور", "المرور"],
  steady: [
    "Fixez la caméra. Traversez lentement la ligne centrale.",
    "Keep the camera still. Slowly cross the centre line.",
    "Fija la cámara. Cruza despacio la línea central.",
    "ثبّت الكاميرا واعبر خط المنتصف ببطء.",
    "ثبّت الكاميرا ودوز بشوية من الخط فالوسط.",
  ],
  fallback: [
    "YOLO indisponible. OpenCV estime les mouvements, pas le nombre de personnes.",
    "YOLO unavailable. OpenCV estimates motion, not people.",
    "YOLO no disponible. OpenCV estima movimientos, no personas.",
    "تعذّر تشغيل YOLO. يرصد OpenCV الحركة ولا يحصي الأشخاص.",
    "YOLO ما خدامش. OpenCV كيرصد الحركة وما كيعدّش الناس.",
  ],
  frame: [
    "Placez le code du billet de test dans le cadre.",
    "Place the demo boarding pass code in the frame.",
    "Coloca el código de la tarjeta de prueba en el marco.",
    "ضع رمز التذكرة التجريبية داخل الإطار.",
    "حطّ رمز تذكرة التجربة فالخانة.",
  ],
  unknown: [
    "Vol inconnu. Essayez un billet de test.",
    "Unknown flight. Try a demo ticket.",
    "Vuelo desconocido. Prueba un billete de prueba.",
    "رحلة غير معروفة. جرّب بطاقة تجريبية.",
    "الرحلة ما معروفةش. جرّب تذكرة التجربة.",
  ],
  denied: [
    "Autorisez la caméra dans les réglages du navigateur ou continuez par écrit.",
    "Allow the camera in browser settings or continue typing.",
    "Permite la cámara en el navegador o escribe tu consulta.",
    "اسمح بالكاميرا في إعدادات المتصفح أو اكتب سؤالك.",
    "سمح للكاميرا من إعدادات المتصفح أو كتب السؤال.",
  ],
  failure: [
    "Caméra indisponible. Vérifiez les permissions, la connexion et l’accès HTTPS.",
    "Camera unavailable. Check permissions, connection and HTTPS.",
    "Cámara no disponible. Comprueba los permisos, la conexión y HTTPS.",
    "تعذّر تشغيل الكاميرا. تحقّق من الإذن والاتصال وHTTPS.",
    "ما خداماش الكاميرا. شوف الصلاحيات والاتصال وHTTPS.",
  ],
  expired: [
    "Session expirée. Recommencez.",
    "Session expired. Start again.",
    "Sesión caducada. Vuelve a empezar.",
    "انتهت الجلسة. أعد المحاولة.",
    "سالَت الجلسة، عاود جرّب.",
  ],
};

function node(tag, className, parent, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (tag === "button") el.type = "button";
  if (text) el.textContent = text;
  parent.append(el);
  return el;
}

export function createCamera({
  button,
  api,
  session,
  lang,
  flights,
  onPresence,
  onTicket,
  beforeActivate,
  returnPreview,
  hasPreview,
  afterStop,
  onError,
}) {
  const t = (key) => copy[key][{ fr: 0, en: 1, es: 2, ar: 3, ma: 4 }[lang()] ?? 0];
  const panel = document.createElement("section");
  panel.id = "cameraPanel";
  panel.hidden = true;
  document.getElementById("ask").before(panel);
  button.setAttribute("aria-controls", panel.id);
  button.setAttribute("aria-expanded", "false");

  let scanAllowed = true, updateScan;
  function allowScan(allowed) {
    scanAllowed = allowed;
    updateScan?.();
  }
  let release,
    reset = Promise.resolve();
  function stop() {
    const wasOpen = !!release;
    release?.();
    release = updateScan = null;
    panel.hidden = true;
    panel.replaceChildren();
    button.setAttribute("aria-expanded", "false");
    if (wasOpen) afterStop?.();
  }
  function open(scan = false) {
    if (document.hidden || (scan && !scanAllowed)) return;
    stop();
    panel.hidden = false;
    button.setAttribute("aria-expanded", "true");
    const modes = node("div", "cameraModes", panel);
    const flow = node("button", "", modes, t("flow"));
    const ticket = node("button", "", modes, t("ticket"));
    updateScan = () => {
      ticket.hidden = !scanAllowed;
      if (scan && !scanAllowed) stop();
    };
    updateScan();
    const privacy = node("p", "cameraPrivacy", panel, t("privacy"));
    const demos = node("div", "cameraSamples", panel);
    node("p", "", demos, t("demos"));
    for (const code of ["RX101", "RX102", "RX103"]) {
      const link = node("a", "minor", demos, code);
      link.href = "/v2/ticket/" + code + ".png";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }

    const monitor = node("div", "cameraMonitor", panel);
    monitor.hidden = true;
    const view = node("div", "cameraView", monitor);
    const video = node("video", "", view);
    video.muted = video.playsInline = true;
    const model = node("bdi", "cameraModel", view);
    const stats = node("div", "cameraStats", monitor);
    const label = node("span", "", stats, t("count"));
    const persons = node("strong", "", stats);
    node("span", "", stats, t("cross"));
    const passes = node("bdi", "", stats);
    passes.dir = "ltr";
    const instruction = node("p", "", monitor);
    instruction.role = "status";
    const actions = node("div", "cameraActions", panel);
    const start = node("button", "major", actions, t("start"));
    const swap = node("button", "minor", actions, t("swap"));
    swap.hidden = true;
    const close = node("button", "minor", actions, t("close"));
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", { alpha: false, willReadFrequently: true });
    let generation = 0,
      timer,
      watchdog,
      sid,
      running = false,
      greeted = false;
    let facing, borrowed;
    let entries = 0,
      exits = 0,
      last = -1,
      engine,
      retries = 0;

    function clear(restore = false) {
      generation++;
      clearTimeout(timer);
      clearTimeout(watchdog);
      video.onerror = null;
      const stream = video.srcObject;
      stream?.getVideoTracks().forEach(track => { track.onended = null; });
      video.pause();
      video.srcObject = null;
      // La fermeture du lecteur met fin à l’analyse. La caméra déjà
      // autorisée peut revenir au miroir local sans nouvelle acquisition.
      if (!restore || !borrowed || !returnPreview?.(stream))
        stream?.getTracks().forEach(track => {
          track.onended = null;
          track.stop();
        });
      borrowed = false;
      canvas.width = 0;
      if (sid) {
        reset = api("vision/reset", { session_id: sid }).catch(() => {});
        sid = null;
      }
    }
    // Keep a stop button reachable when the preview is outside the viewport.
    const quickStop = node("button", "cameraQuickStop major", document.body, t("stop"));
    quickStop.hidden = true;
    // A native microphone permission dialog makes the rest of the page inert.
    const dialog = document.querySelector("#modal .modalBody");
    const dialogStop = dialog && node("button", "cameraDialogStop minor", dialog, t("stop"));
    if (dialogStop) {
      dialogStop.hidden = true;
      dialogStop.onclick = stop;
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        quickStop.classList.toggle("inView", entry.intersectionRatio >= 0.9);
      },
      { threshold: 0.9, rootMargin: "-120px 0px 0px" },
    );
    release = () => {
      running = false;
      clear(true);
      observer.disconnect();
      quickStop.remove();
      dialogStop?.remove();
    };
    function fail(error) {
      stop();
      const key =
        error?.status === 410
          ? "expired"
          : error?.name === "NotAllowedError"
            ? "denied"
            : "failure";
      onError(t(key));
    }
    function mode(scanTicket) {
      scan = scanTicket;
      flow.setAttribute("aria-pressed", !scan);
      ticket.setAttribute("aria-pressed", scan);
      demos.hidden = !scan || running;
      stats.hidden = scan;
      monitor.classList.toggle("ticketMode", scan);
      instruction.textContent = t(scan ? "frame" : "steady");
      if (!running) facing = scan && !hasPreview?.() ? "environment" : "user";
    }
    function update(result) {
      if (scan) {
        model.textContent = "OpenCV · QR";
        if (!result.flight_code) return;
        if (!(flights?.() ?? []).some((f) => f.code === result.flight_code)) {
          instruction.textContent = t("unknown");
          return;
        }
        stop();
        onTicket(result.flight_code);
        return;
      }
      const yolo = result.model === "yolo";
      if (engine !== result.model) {
        engine = result.model;
        entries = exits = 0;
        model.textContent = yolo ? "OpenCV · YOLO" : "OpenCV";
        instruction.textContent = t(yolo ? "steady" : "fallback");
        label.textContent = t(yolo ? "count" : "motion");
      }
      entries += result.entries;
      exits += result.exits;
      persons.textContent = result.count;
      passes.textContent = "→ " + entries + "   ← " + exits;
      if (yolo && result.present && !greeted) {
        greeted = true;
        onPresence();
      }
    }
    async function sample(id) {
      if (id !== generation) return;
      let begin = performance.now();
      try {
        if (video.readyState >= 2 && video.currentTime > last) {
          clearTimeout(watchdog);
          watchdog = setTimeout(fail, 9000);
          last = video.currentTime;
          const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
          canvas.width = Math.round(scale * video.videoWidth);
          canvas.height = Math.round(scale * video.videoHeight);
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
          if (id !== generation) return;
          if (!blob || !blob.size || blob.size > 512 * 1024) throw Error("JPEG");
          // Un encodage JPEG lent ne doit pas rapprocher deux envois au serveur.
          begin = performance.now();
          const result = await api("vision/frame?role=kiosk&scan=" + scan, blob, sid);
          if (id !== generation) return;
          retries = 0;
          update(result);
        }
      } catch (error) {
        if (id !== generation) return;
        // A previous frame can still be processing just after a camera switch.
        if (error.status !== 429 || ++retries > 3) return fail(error);
      }
      if (id === generation)
        timer = setTimeout(() => sample(id), Math.max(30, 520 - (performance.now() - begin)));
    }
    async function activate() {
      const shared = beforeActivate?.(facing);
      clear();
      const id = generation;
      running = true;
      mode(scan);
      monitor.hidden = false;
      privacy.hidden = start.hidden = swap.hidden = modes.hidden = true;
      close.className = "major";
      close.textContent = t("stop");
      engine = null;
      model.textContent = t("wait");
      passes.textContent = persons.textContent = "—";
      last = -1;
      retries = 0;
      close.focus({ preventScroll: true });
      quickStop.hidden = false;
      if (dialogStop) dialogStop.hidden = false;
      observer.observe(close);
      try {
        if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) throw Error("HTTPS");
        const stream = shared || await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { width: { ideal: 960 }, height: { ideal: 540 }, facingMode: { ideal: facing } },
        });
        if (id !== generation) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        borrowed = !!shared;
        video.srcObject = stream;
        video.onerror = () => id === generation && fail();
        stream.getVideoTracks().forEach((track) => {
          track.onended = video.onerror;
        });
        watchdog = setTimeout(fail, 10000);
        await video.play();
        if (id !== generation) return;
        const current = await session();
        if (id !== generation) return;
        sid = current;
        await reset;
        if (id !== generation) return;
        await api("vision/reset", { session_id: sid });
        if (id !== generation) return;
        navigator.mediaDevices
          .enumerateDevices?.()
          .then((devices) => {
            if (id === generation)
              swap.hidden = devices.filter((d) => d.kind === "videoinput").length < 2;
          })
          .catch(() => {});
        sample(id);
      } catch (error) {
        if (id === generation) fail(error);
      }
    }
    flow.onclick = () => mode(false);
    ticket.onclick = () => scanAllowed && mode(true);
    swap.onclick = () => {
      facing = facing === "user" ? "environment" : "user";
      activate();
    };
    close.onclick = quickStop.onclick = () => {
      stop();
      if (!button.hidden) button.focus({ preventScroll: true });
    };
    start.onclick = activate;
    mode(scan);
    start.focus({ preventScroll: true });
    panel.scrollIntoView({ block: "nearest" });
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  window.addEventListener("pagehide", stop);
  return { open, stop, allowScan, active: () => !panel.hidden };
}
