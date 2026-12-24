import { api } from "./network.js";
import { attachCameraSensor } from "./direct.js";

// Une seule requête à la fois. Aucun micro ni persistance sur le poste.
export function watchFace({ session, outfit, ageOptIn, progress, ready, error }) {
  const video = document.createElement("video");
  const canvas = document.createElement("canvas");
  let closed = false,
    timer,
    last = -1,
    id,
    lastTick;
  function stop() {
    if (closed) return;
    closed = true;
    clearTimeout(timer);
    video.onerror = null;
    video.pause();
    video.srcObject?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    video.srcObject = null;
    video.remove();
    canvas.width = 0;
  }
  function fail(e) {
    if (closed) return;
    stop();
    error(e);
  }
  async function sample() {
    if (closed) return;
    const tick = performance.now();
    try {
      if (video.readyState >= 2 && video.currentTime > last) {
        last = video.currentTime;
        lastTick = tick;
        const scale = Math.min(1, 640 / video.videoWidth, 480 / video.videoHeight);
        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);
        canvas
          .getContext("2d", { alpha: false })
          .drawImage(video, 0, 0, canvas.width, canvas.height);
        const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
        if (closed) return;
        if (!jpeg) throw Error("JPEG");
        const data = await api(
          "vision/frame?attention=true&outfit=" + outfit + (ageOptIn ? "&age_opt_in=true" : ""),
          jpeg,
          id,
        );
        if (closed) return;
        if (data.ready) {
          stop();
          ready(data);
          return;
        }
        progress(data);
      } else if (tick - lastTick > 5000) {
        throw Error("Stalled camera");
      }
      timer = setTimeout(sample, Math.max(0, 250 - (performance.now() - tick)));
    } catch (e) {
      fail(e);
    }
  }
  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      if (closed) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      attachCameraSensor(video, stream);
      stream.getTracks().forEach((track) => (track.onended = fail));
      video.onerror = fail;
      await video.play();
      if (closed) return;
      id = await session();
      lastTick = performance.now();
      if (!closed) await sample();
    } catch (e) {
      fail(e);
    }
  }
  start();
  return stop;
}
