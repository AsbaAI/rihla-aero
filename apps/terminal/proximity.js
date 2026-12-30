import { createVoiceFocus, validFrame } from "./voice-focus.js";
import { attachCameraSensor } from "./direct.js";

/** Veille volontaire. Les vignettes restent indépendantes des sessions et du comptage. */
const errors = {
  denied: [
    "Autorisez la caméra pour activer l’accueil automatique.",
    "Allow camera access to enable automatic greeting.",
    "Permite el acceso a la cámara para activar el saludo automático.",
    "اسمح للكاميرا بالعمل لتفعيل الترحيب التلقائي.",
    "سمح للكاميرا باش يخدم الترحيب التلقائي.",
  ],
  failed: [
    "Accueil automatique interrompu. Vérifiez la caméra et la connexion, puis réessayez.",
    "Automatic greeting stopped. Check the camera and your connection, then try again.",
    "El saludo automático se detuvo. Comprueba la cámara y la conexión y vuelve a intentarlo.",
    "توقف الترحيب التلقائي. تحقق من الكاميرا والاتصال ثم أعد المحاولة.",
    "توقّف الترحيب التلقائي. تأكد من الكاميرا والاتصال وعاود جرّب.",
  ],
};

const PERIOD = 520;
const FRESH = 1600;
const SIDE = 448;

export function createProximity({ api, lang, onZone, onError, onStop, onFocus }) {
  const focus = createVoiceFocus(onFocus);
  let current, sensor;
  function stop() {
    if (!current) return;
    const release = current;
    current = null;
    release();
    onStop();
    focus.reset();
  }
  // Transférer la piste sans redemander la caméra sur Safari. L’analyse
  // et toute requête en vol sont arrêtées avant le changement de lecteur.
  function take() {
    const release = current;
    current = null;
    const stream = release?.(true);
    focus.reset();
    return stream;
  }
  async function start(shared, kits = "") {
    if (current || document.hidden) return false;
    const video = document.createElement("video");
    // Chrome peut attendre une période d’inactivité avant d’encoder un canvas
    // DOM. Le tampon hors écran évite cette attente lorsque la 3D est active.
    const canvas = typeof OffscreenCanvas !== "undefined" && OffscreenCanvas.prototype.convertToBlob
      ? new OffscreenCanvas(SIDE, SIDE)
      : document.createElement("canvas");
    canvas.width = canvas.height = SIDE;
    const ctx = canvas.getContext("2d", { alpha: false, willReadFrequently: true });
    let timer, expire, watchdog, lastFrame = -1, failures = 0, zone = "away";
    let track, interrupted = 0;
    const request = new AbortController();
    function release(transfer = false) {
      clearTimeout(timer);
      clearTimeout(expire);
      clearTimeout(watchdog);
      request.abort();
      video.onerror = null;
      const stream = transfer && track?.readyState === "live" ? video.srcObject : null;
      video.srcObject?.getTracks().forEach((track) => {
        track.onended = track.onmute = null;
        if (!stream) track.stop();
      });
      video.pause();
      video.srcObject = null;
      video.remove();
      canvas.width = 0;
      return stream;
    }
    current = release;
    const live = () => current === release;
    function fail(error) {
      if (!live()) return;
      stop();
      const key = error?.name === "NotAllowedError" ? "denied" : "failed";
      onError(errors[key][{ fr: 0, en: 1, es: 2, ar: 3, ma: 4 }[lang()] ?? 0]);
    }
    let lastSide, streak = 0, nearFrames = 0, missing = 0;
    function report(next, side, framing = {}, lost = false) {
      if (!live()) return;
      // L'accueil et l'écoute commencent à la même distance, environ 1 m.
      if (next === "near" && framing.close === false && !(zone === "near" && framing.distance <= 1.25)) next = "middle";
      const single = next === "focus" && validFrame(framing.frame);
      const several = next === "group" && framing.candidates?.some(t => t.close && validFrame(t.frame, false));
      if (next === "near" || single || several) {
        focus.observe(video, framing);
        if (single || several) side = null;
        next = "near";
      } else {
        if (next === "focus") next = "group";
        if (zone === "near") focus.observe(video, { zone: "away" });
      }
      // Une seule détection ne doit jamais ouvrir le micro.
      // Un visage toujours visible peut osciller d'une seule image autour
      // du seuil. En cas d'absence, de coupure ou d'éloignement, arrêt immédiat.
      const vote = kits && next === "near" && ["team", "opponent"].includes(side) ? side : null;
      streak = vote ? (lastSide === vote ? streak + 1 : 1) : 0;
      lastSide = vote;
      nearFrames = next === "near" ? nearFrames + 1 : 0;
      // Une tête tournée fait rater une ou deux images. Attendre la troisième
      // (environ 1,5 s) avant de conclure au départ. Une panne de caméra ou de
      // réseau coupe toujours immédiatement.
      missing = next === "near" ? 0 : missing + 1;
      if (zone === "near" && next !== "near" && !lost && missing < 3) return;
      // Après un groupe, attendre trois vues consécutives d’un seul interlocuteur.
      const stable = (next !== "near" || nearFrames >= (zone === "group" ? 3 : 2)) &&
        (zone !== "near" || next !== "middle" || missing >= 3);
      // Si les deux premiers indices concordent, attendre une seule image de plus.
      // Ne jamais retarder l’ouverture lorsque les couleurs sont absentes ou ambiguës.
      if (zone !== "near" && streak === 2) return;
      if (stable && next !== zone) {
        zone = next;
        onZone(zone, streak >= 3 ? vote : null);
      }
      // Fermer la piste avant de retirer le filtre, y compris sur perte
      // du flux. Une première image "middle" ne suffit pas à le retirer.
      if (zone !== "near" && next !== "near") focus.reset();
    }
    async function sample() {
      if (!live()) return;
      const begin = performance.now();
      let sentAt = begin;
      const epoch = interrupted;
      try {
        if (!track.muted && video.readyState >= 2 && video.currentTime > lastFrame) {
          lastFrame = video.currentTime;
          clearTimeout(watchdog);
          watchdog = setTimeout(fail, 8000);
          // Cadrage central pour limiter le champ transmis et garder à la même
          // échelle les petits visages à distance, même en mode portrait.
          const w = video.videoWidth, h = video.videoHeight;
          const edge = Math.floor(Math.max(w, h) / 2);
          if (edge < 32) throw Error("CAMERA_SIZE");
          ctx.drawImage(video, (w - edge) / 2, (h - edge) / 2, edge, edge, 0, 0, SIDE, SIDE);
          const jpeg = await (canvas.convertToBlob
            ? canvas.convertToBlob({ type: "image/jpeg", quality: 0.76 })
            : new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.76)));
          ctx.clearRect(0, 0, SIDE, SIDE);
          if (!live()) return;
          if (epoch !== interrupted || track.muted) throw Error("INTERRUPTED");
          if (!jpeg?.size || jpeg.size > 131072) throw Error("JPEG");
          sentAt = performance.now();
          const path = "vision/proximity?framing=1" + (kits ? "&kits=" + encodeURIComponent(kits) : "");
          const framing = await api(path, jpeg, "", request.signal);
          const { zone: next, side } = framing;
          if (!live()) return;
          if (!["away", "far", "middle", "near", "group", "focus"].includes(next)) throw Error("ZONE");
          failures = 0;
          // Une réponse retardée, une image figée ou un réseau coupé doivent
          // refermer le micro, y compris si fetch n'a pas encore échoué.
          const validFor = FRESH - (performance.now() - begin);
          clearTimeout(expire);
          if (validFor > 0) expire = setTimeout(() => report("away", null, {}, true), validFor);
          const usable = validFor > 0 && epoch === interrupted && !track.muted;
          report(usable ? next : "away", side, framing, !usable);
        }
      } catch (error) {
        if (!live()) return;
        report("away", null, {}, true);
        if ((error.status && error.status !== 429) || ++failures >= 3) return fail(error);
      }
      if (live()) timer = setTimeout(sample, Math.max(30, PERIOD - (performance.now() - sentAt)));
    }
    try {
      const stream = shared || await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: "user" }, width: { ideal: 960 }, height: { ideal: 540 },
          // Cadence locale des lèvres. L'envoi de vignettes garde sa période de 520 ms.
          frameRate: { ideal: 20 },
        },
      });
      if (!live()) {
        stream.getTracks().forEach((track) => track.stop());
        return false;
      }
      attachCameraSensor(video, stream);
      sensor = video;
      video.onerror = fail;
      track = stream.getVideoTracks()[0];
      track.onended = fail;
      track.onmute = () => {
        interrupted++;
        report("away", null, {}, true);
      };
      watchdog = setTimeout(fail, 8000);
      await video.play();
      if (!live()) return false;
      sample();
      return true;
    } catch (error) {
      fail(error);
      return false;
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  window.addEventListener("pagehide", stop);
  return { start, stop, take, focus, active: () => !!current, video: () => current ? sensor : null };
}
