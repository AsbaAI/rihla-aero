import { api } from "./network.js";

// Le QR de reprise ne contient qu'un titre opaque. Une seule image en cours,
// arrêt à la fermeture, sur perte de visibilité ou après 20 secondes.
export function scanJourney({ holder, shared, restore, onCode, onFailure }) {
  const video = document.createElement("video");
  video.muted = video.playsInline = true;
  video.className = "journeyCamera";
  holder.prepend(video);
  const canvas = document.createElement("canvas");
  const controller = new AbortController();
  const { signal } = controller;
  let stream = shared, detector, timer;
  const deadline = setTimeout(fail, 20000);

  function stop() {
    if (signal.aborted) return;
    controller.abort();
    clearTimeout(timer);
    clearTimeout(deadline);
    video.pause();
    video.srcObject = null;
    video.remove();
    canvas.width = 0;
    if (shared) restore(shared);
    else {
      stream?.getTracks().forEach(track => track.stop());
      restore();
    }
  }
  function fail() {
    if (signal.aborted) return;
    stop();
    onFailure();
  }
  async function read() {
    if (detector) {
      try {
        const codes = await detector.detect(video);
        return codes.length === 1 ? codes[0].rawValue : null;
      } catch {
        detector = null;
      }
    }
    if (signal.aborted) return;
    const scale = Math.min(1, 720 / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const jpeg = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.85));
    if (!jpeg || signal.aborted) return;
    const result = await api("resume-qr", jpeg, null, signal);
    return result.code;
  }
  async function sample() {
    if (signal.aborted) return;
    try {
      if (video.readyState >= 2 && video.videoWidth) {
        const code = await read();
        if (signal.aborted) return;
        if (/^NOURIA1:[A-Za-z0-9_-]{32}$/.test(code)) {
          stop();
          onCode(code);
          return;
        }
      }
      timer = setTimeout(sample, 360);
    } catch {
      fail();
    }
  }
  async function start() {
    stream ??= await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 960 } }, audio: false,
    });
    if (signal.aborted) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    video.srcObject = stream;
    await video.play();
    if (signal.aborted) return;
    try {
      if (window.BarcodeDetector) detector = new BarcodeDetector({ formats: ["qr_code"] });
    } catch { /* Format indisponible sur ce navigateur. */ }
    sample();
  }
  start().catch(fail);
  return stop;
}
