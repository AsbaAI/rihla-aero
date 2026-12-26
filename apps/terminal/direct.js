// Démarrage personnel sur la démo protégée. L'aperçu n'envoie aucune image.
// Une piste a un seul propriétaire. Le micro et le moniteur reprennent chacun
// leur piste sans rouvrir le périphérique, notamment sur Safari mobile.
export const audioOptions = {
  channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true,
  // Option facultative. Safari ignore les contraintes qu’il ne connaît pas.
  voiceIsolation: { ideal: true },
};

export function captureOptions(paired) {
  if (!paired) return audioOptions;
  return { ...audioOptions, channelCount: { ideal: 2 }, autoGainControl: { ideal: false },
    voiceIsolation: { ideal: false } };
}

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
  let version = 0, pending, context, activation, device;

  function previewVideo(stream) {
    const track = stream?.getVideoTracks()[0];
    if (!track || track.readyState !== "live" || document.hidden) return false;
    close.prepend(preview);
    preview.srcObject = stream;
    close.hidden = false;
    track.onended = () => releaseVideo();
    preview.play().catch(() => {});
    return true;
  }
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
  // Les tours ne possèdent ni la piste d'origine ni l'AudioContext iOS.
  function borrow() {
    if (device?.stream.getAudioTracks()[0].readyState === "live") return device;
  }
  function stopAudio(keepOutput = false) {
    cancel();
    if (!device) return;
    device.stream.getTracks().forEach(track => track.stop());
    if (!keepOutput) device.context.close().catch(() => {});
    device = null;
  }
  function stop() {
    stopAudio();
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
      device = { stream: pending, context, shared: true, continuous: true };
      context = pending = null;
      start(device);
    } catch {
      if (id !== version) return;
      stopAudio();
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
      previewVideo(new MediaStream([video]));
      pending = new MediaStream([audio]);
      await activate();
    } catch {
      if (id === version) {
        stop();
        error("mediaDenied");
      }
    }
  }
  return { open, cancel, stop, stopAudio, borrow, releaseVideo, previewVideo };
}
