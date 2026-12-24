import { api } from "./network.js";

// One camera at a time. There is no queue of captured frames or previous images.
export function openVideo({
  clip,
  sid,
  holder,
  notice,
  settings,
  onRead,
  onMatch,
  onBusy,
  onExpired,
}) {
  const figure = document.createElement("figure");
  const video = document.createElement("video");
  const live = !clip,
    scan = live || clip === "02",
    role = clip === "03" ? "corridor" : "kiosk";
  video.muted = video.playsInline = true;
  video.classList.toggle("mirror", live);
  figure.classList.toggle("scanner", scan);
  figure.append(video);
  holder.append(figure);
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 360;
  const context = canvas.getContext("2d", { alpha: false, willReadFrequently: !live });
  let timer,
    active = true,
    occupied = false,
    started = false,
    answered = false;
  let lastFrame = -1;
  function stop() {
    if (!active) return;
    active = false;
    clearTimeout(timer);
    video.onloadeddata = video.onseeked = null;
    video.pause();
    video.srcObject?.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
    video.removeAttribute("src");
    video.load();
    canvas.width = 0;
    figure.remove();
    api("vision/reset", { session_id: sid }).catch(() => {});
  }
  function fail(e) {
    if (!active) return;
    stop();
    if (e?.status === 410) onExpired();
    else notice("cameraError", true);
  }
  async function sample() {
    if (!active) return;
    const start = performance.now();
    try {
      // Un rendu lent peut laisser défiler tout un clip entre deux analyses.
      // Revenir à une image intermédiaire et attendre son décodage réel.
      if (clip && !answered && !occupied && lastFrame >= 0 && video.currentTime > lastFrame + 1.6) {
        video.pause();
        video.onseeked = () => {
          video.onseeked = null;
          sample();
        };
        video.currentTime = lastFrame + 1.5;
        return;
      }
      if (video.ended) {
        stop();
        if (!occupied && !answered) notice(scan ? "cameraError" : "done", scan);
        return;
      }
      if (video.readyState >= 2 && video.currentTime > lastFrame) {
        lastFrame = video.currentTime;
        // Contain the whole sensor image. Only the preview is mirrored.
        const scale = Math.min(640 / video.videoWidth, 360 / video.videoHeight);
        const w = scale * video.videoWidth,
          h = scale * video.videoHeight;
        context.fillStyle = "#111";
        context.fillRect(0, 0, 640, 360);
        context.drawImage(video, (640 - w) / 2, (360 - h) / 2, w, h);
        if (clip && video.paused) video.play().catch(fail);
        const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
        if (!active) return;
        if (!jpeg) throw Error("JPEG");
        const event = await api("vision/frame?role=" + role + "&scan=" + scan, jpeg, sid);
        if (!active) return;
        started = !!event.present;
        if (started && !answered && role === "kiosk" && !scan) {
          answered = true;
          notice("present");
        }
        if (event.busy && role === "corridor" && !occupied) {
          occupied = true;
          notice("busy");
          onBusy();
        }
        if (scan && Object.hasOwn(event, "match_id")) {
          stop();
          onMatch(event.match_id);
          return;
        }
        // Une lecture transitoire inconnue ne doit pas couper la capture.
        // Le lecteur USB, qui reçoit une seule ligne, a son propre repli.
        if (
          scan &&
          event.flight_code &&
          settings().flights.some((f) => f.code === event.flight_code)
        ) {
          stop();
          onRead(event.flight_code);
          return;
        }
      }
      const config = settings();
      const activeMode = scan || started || role === "corridor";
      const interval = 1000 / (activeMode ? config.active_fps : config.idle_fps);
      timer = setTimeout(sample, Math.max(0, interval - (performance.now() - start)));
    } catch (e) {
      fail(e);
    }
  }
  async function start() {
    try {
      notice(scan ? (settings().match ? "bothTickets" : "ticket") : "wait");
      await api("vision/reset", { session_id: sid });
      if (!active) return;
      if (live) {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
          audio: false,
        });
        if (!active) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        video.srcObject = stream;
        stream.getTracks().forEach((track) => (track.onended = fail));
      } else {
        // Le fond de référence doit être la première image, avant toute lecture.
        video.preload = "auto";
        video.onerror = fail;
        video.onloadeddata = () => {
          video.onloadeddata = null;
          sample();
        };
        video.src = "/clips/" + clip + ".mp4";
        return;
      }
      video.onerror = fail;
      await video.play();
      await sample();
    } catch (e) {
      fail(e);
    }
  }
  start();
  return stop;
}
