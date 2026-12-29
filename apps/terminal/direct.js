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

export function directMedia({ ready, start, error, interact, translate, framing, lostCamera }) {
  function createPreview() {
    const video = document.createElement("video");
    video.id = "localVideo";
    video.muted = video.playsInline = video.autoplay = true;
    video.setAttribute("aria-hidden", "true");
    return video;
  }
  let preview = createPreview();
  const resume = document.getElementById("resumeAudio");
  const close = document.getElementById("stopVideo");
  const retry = document.getElementById("retryMedia");
  let version = 0, pending, context, device, opening = false, activating = false;
  let attempted = false, blockedPreview = false;

  function refresh() {
    retry.hidden = !attempted || opening || !!pending || !!borrow() || !ready();
    retry.disabled = opening;
    const key = preview.srcObject ? "restartMic" : "restartMedia";
    if (retry.dataset.t !== key) {
      retry.dataset.t = key;
      retry.textContent = translate(key);
    }
  }
  function previewVideo(stream) {
    const track = stream?.getVideoTracks()[0];
    if (!track || track.readyState !== "live" || document.hidden) return false;
    close.prepend(preview);
    preview.srcObject = stream;
    close.hidden = false;
    refresh();
    track.onended = () => {
      lostCamera();
      stopAudio();
      releaseVideo();
      error("mediaDenied");
    };
    framing()?.start(preview);
    playPreview();
    return true;
  }
  function playPreview() {
    const player = preview, stream = player.srcObject;
    if (!stream) return;
    player.play().then(() => {
      if (player !== preview || stream !== player.srcObject) return;
      blockedPreview = false;
      if (!pending) resume.hidden = true;
    }).catch(() => {
      if (player !== preview || stream !== player.srcObject || document.hidden) return;
      blockedPreview = true;
      resume.hidden = false;
    });
  }
  function releaseVideo(facing) {
    const stream = preview.srcObject;
    // Un transfert de caméra n'est pas un choix du mode audio seul.
    if (stream || !facing) framing()?.stop(facing && preview);
    preview.pause();
    blockedPreview = false;
    preview.srcObject = null;
    preview.remove();
    // WebKit peut garder un lecteur réutilisé à HAVE_NOTHING après
    // transfert, alors que la piste de la caméra est bien vivante.
    if (stream) preview = createPreview();
    close.hidden = true;
    if (!pending) resume.hidden = true;
    refresh();
    if (!stream) return;
    const track = stream.getVideoTracks()[0];
    track.onended = null;
    if (facing === "user" && track.readyState === "live") return stream;
    track.stop();
  }
  function cancel() {
    version++;
    opening = activating = false;
    resume.hidden = !blockedPreview;
    pending?.getTracks().forEach(t => t.stop());
    pending = null;
    context?.close().catch(() => {});
    context = null;
    refresh();
  }
  function borrow() {
    if (device?.stream.getAudioTracks()[0]?.readyState === "live") return device;
  }
  function stopAudio(keepOutput = false) {
    cancel();
    if (!device) return;
    device.stream.getTracks().forEach(track => track.stop());
    if (!keepOutput) device.context.close().catch(() => {});
    device = null;
    refresh();
  }
  function stop() {
    stopAudio();
    releaseVideo();
  }
  function finishTransfer() {
    // Changement d’objectif ou perte de la piste prêtée au lecteur.
    // Attendre une action explicite au lieu d'ouvrir l'audio sans filtre.
    if (framing()?.focus.mode() !== "paused") return;
    lostCamera();
    stopAudio();
    releaseVideo();
  }
  close.onclick = () => releaseVideo();

  function unlock() {
    const Audio = window.AudioContext || window.webkitAudioContext;
    context ??= new Audio();
    return context.resume().catch(() => {});
  }
  async function activate() {
    if (!pending || activating) return;
    if (!ready()) return cancel();
    const id = version;
    activating = true;
    try {
      // Sur iOS, resume() peut attendre un geste ou rester en suspens.
      const running = unlock();
      if (context.state !== "running") resume.hidden = false;
      await Promise.race([running, new Promise(resolve => setTimeout(resolve, 450))]);
      if (id !== version) return;
      if (!ready() || pending.getAudioTracks()[0]?.readyState !== "live") return cancel();
      if (context.state !== "running") {
        resume.hidden = false;
        return;
      }
      resume.hidden = !blockedPreview;
      device = { stream: pending, context, shared: true, continuous: true };
      context = pending = null;
      start(device);
    } catch {
      if (id !== version) return;
      stopAudio();
      error("voiceUnavailable");
    } finally {
      if (id === version) activating = false;
      refresh();
    }
  }
  resume.onclick = () => {
    if (document.hidden) return;
    resume.hidden = true;
    playPreview();
    if (activating) context?.resume().then(() => {
      if (pending && !activating) activate();
    }).catch(() => { if (pending) resume.hidden = false; });
    else if (pending) activate();
    else device?.context.resume().catch(() => { if (device) resume.hidden = false; });
  };
  retry.onclick = () => open(true);

  async function open(gesture = false) {
    if (opening || pending || borrow()) return;
    if (!ready()) {
      if (!gesture) attempted = true;
      refresh();
      return;
    }
    if (device) stopAudio();
    attempted = opening = true;
    const id = ++version;
    refresh();
    let media;
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        error("mediaBrowser");
        return;
      }
      // Déverrouiller la sortie AVANT toute attente dans le gestionnaire de clic.
      if (gesture) unlock();
      const reuse = preview.srcObject?.getVideoTracks()[0]?.readyState === "live";
      media = await navigator.mediaDevices.getUserMedia({
        audio: audioOptions,
        video: reuse ? false : { facingMode: { ideal: "user" }, width: { ideal: 960 }, height: { ideal: 540 } },
      });
      if (id !== version || !ready()) {
        media.getTracks().forEach(t => t.stop());
        if (id === version) cancel();
        return;
      }
      const audio = media.getAudioTracks()[0];
      const video = media.getVideoTracks()[0];
      if (audio?.readyState !== "live" || (!reuse && video?.readyState !== "live")) {
        media.getTracks().forEach(t => t.stop());
        cancel();
        error("mediaDenied");
        return;
      }
      interact();
      if (!reuse) previewVideo(new MediaStream([video]));
      pending = new MediaStream([audio]);
      await activate();
    } catch (failure) {
      media?.getTracks().forEach(t => t.stop());
      if (id === version) {
        cancel();
        error(failure?.name === "NotAllowedError" ? "mediaPermission" : "mediaDenied");
      }
    } finally {
      if (id === version) opening = false;
      refresh();
    }
  }
  return { open, cancel, stop, stopAudio, borrow, releaseVideo, previewVideo, finishTransfer, refresh };
}
