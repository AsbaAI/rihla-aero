// Démarrage personnel sur la démo protégée. L'aperçu n'envoie aucune image.
// Une piste a un seul propriétaire. Le micro et le moniteur reprennent chacun
// leur piste sans rouvrir le périphérique, notamment sur Safari mobile.
export const audioOptions = {
  channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true,
  // Option facultative. Safari ignore les contraintes qu’il ne connaît pas.
  voiceIsolation: { ideal: true },
};

// WebKit peut laisser play() en attente sans première image quand la vidéo
// est détachée du document. L'indicateur d'accueil reste dans l'interface.
export function attachCameraSensor(video, stream) {
  video.className = "cameraSensor";
  video.setAttribute("aria-hidden", "true");
  video.playsInline = video.muted = true;
  document.body.append(video);
  video.srcObject = stream;
}

export function directMedia({ ready, start, error, interact }) {
  const preview = document.createElement("video");
  preview.id = "localVideo";
  preview.muted = preview.playsInline = preview.autoplay = true;
  preview.setAttribute("aria-hidden", "true");
  const resume = document.getElementById("resumeAudio");
  const close = document.getElementById("stopVideo");
  let version = 0, pending, context, activation;

  function releaseVideo(facing) {
    const stream = preview.srcObject;
    preview.pause();
    preview.srcObject = null;
    preview.remove();
    close.hidden = true;
    if (!stream) return;
    const track = stream.getVideoTracks()[0];
    track.onended = null;
    if (facing === "user" && track.readyState === "live") return stream;
    track.stop();
  }
  function cancel() {
    version++;
    resume.hidden = true;
    pending?.getTracks().forEach(t => t.stop());
    pending = null;
    context?.close().catch(() => {});
    context = null;
    activation = null;
  }
  function stop() {
    cancel();
    releaseVideo();
  }
  close.onclick = () => releaseVideo();
  async function activate() {
    if (!pending || activation || !ready()) return;
    const id = version;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      context ??= new Audio();
      // resume() peut rester en attente jusqu'au premier toucher.
      activation = context.resume();
      if (context.state !== "running") resume.hidden = false;
      await Promise.race([activation, new Promise(resolve => setTimeout(resolve, 450))]);
      if (id !== version) return;
      if (!ready() || pending.getAudioTracks()[0].readyState !== "live") return cancel();
      if (context.state !== "running") {
        resume.hidden = false;
        return;
      }
      resume.hidden = true;
      const device = { stream: pending, context };
      start(device);
      context = pending = null;
    } catch {
      if (id !== version) return;
      cancel();
      error("voiceUnavailable");
    } finally {
      if (id === version) activation = null;
    }
  }
  resume.onclick = () => {
    // Sur iOS le geste ne vaut que pendant le gestionnaire de toucher.
    if (activation) context?.resume().catch(() => {});
    else activate();
  };
  async function open() {
    if (!ready()) return;
    if (!navigator.mediaDevices?.getUserMedia) return error("mediaDenied");
    const id = ++version;
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: audioOptions,
        video: { facingMode: { ideal: "user" }, width: { ideal: 960 }, height: { ideal: 540 } },
      });
      if (id !== version || !ready()) return media.getTracks().forEach(t => t.stop());
      const video = media.getVideoTracks()[0];
      const audio = media.getAudioTracks()[0];
      if (!video || !audio) {
        media.getTracks().forEach(t => t.stop());
        return error("mediaDenied");
      }
      interact();
      close.prepend(preview);
      preview.srcObject = new MediaStream([video]);
      close.hidden = false;
      video.onended = () => releaseVideo();
      preview.play().catch(() => {});
      pending = new MediaStream([audio]);
      await activate();
    } catch {
      if (id === version) {
        stop();
        error("mediaDenied");
      }
    }
  }
  return { open, cancel, stop, releaseVideo };
}
