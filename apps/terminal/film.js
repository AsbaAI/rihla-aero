// Le film illustre le parcours validé. Aucune destination n’est déduite d’un fichier.
export function playFilm(holder, film, title, fallback, control, t, resume, report, onPlayback) {
  const video = document.createElement("video");
  let active = true, restoringEnd = !!resume?.ended;
  let loading, callback;
  const nativeFrames = typeof video.requestVideoFrameCallback === "function";
  function cancelFrame() {
    if (callback === undefined) return;
    if (nativeFrames) video.cancelVideoFrameCallback(callback);
    else cancelAnimationFrame(callback);
    callback = undefined;
  }
  function stop() {
    active = false;
    cancelFrame();
    clearTimeout(loading);
    video.onloadedmetadata = video.onloadeddata = video.onerror = null;
    video.onplay = video.onpause = video.onended = null;
    video.ontimeupdate = video.onseeked = null;
    control.onclick = null;
    video.pause();
    video.removeAttribute("src");
    video.load();
    video.remove();
  }
  function fail() {
    if (!active) return;
    stop();
    fallback();
  }
  video.defaultMuted = video.muted = true;
  video.playsInline = true;
  // Les contrôles natifs cacheraient les directions incrustées dans le film.
  control.textContent = t("playFilm");
  // timeupdate peut descendre à 4 Hz. Les pas suivent l’image décodée,
  // y compris en cas de mise en mémoire tampon ou de changement de vitesse.
  function sync() {
    if (active && !video.seeking) report?.(video.currentTime, !video.paused);
  }
  function schedule() {
    if (!report || !active || video.paused || callback !== undefined) return;
    callback = nativeFrames ? video.requestVideoFrameCallback(frame) : requestAnimationFrame(frame);
  }
  function frame(now, metadata) {
    callback = undefined;
    if (!active || video.paused) return;
    if (!video.seeking) report(metadata?.mediaTime ?? video.currentTime, true);
    schedule();
  }
  video.onseeked = () => {
    cancelFrame();
    sync();
    schedule();
  };
  video.onplay = () => {
    onPlayback?.(true);
    restoringEnd = false;
    control.textContent = t("pauseFilm");
    sync();
    schedule();
  };
  video.onpause = () => {
    onPlayback?.(false);
    cancelFrame();
    control.textContent = t("playFilm");
    sync();
  };
  video.onended = () => {
    onPlayback?.(false);
    cancelFrame();
    sync();
    control.textContent = t("replay");
  };
  control.onclick = () => {
    if (restoringEnd) video.currentTime = 0;
    if (video.paused || video.ended) video.play().catch(fail);
    else video.pause();
  };
  video.disablePictureInPicture = true;
  video.setAttribute("controlslist", "nodownload noremoteplayback");
  video.setAttribute("aria-label", title);
  video.preload = "auto";
  video.onerror = fail;
  video.onloadedmetadata = () => {
    if (
      !(video.duration >= 7 && video.duration <= 45 &&
        Math.abs(video.duration - film.duration_s) < 0.2)
    ) return fail();
    if (restoringEnd) {
      // Restaurer la dernière image sans émettre un deuxième événement ended.
      video.currentTime = Math.max(0, video.duration - .02);
      control.textContent = t("replay");
    } else if (resume && resume.time < video.duration) video.currentTime = resume.time;
    sync();
  };
  video.onloadeddata = () => clearTimeout(loading);
  holder.append(video);
  loading = setTimeout(fail, 6000);
  video.src = film.url;
  if (!resume?.paused) video.play().catch((e) => {
    // Un navigateur qui refuse l’autoplay laisse la lecture manuelle disponible.
    if (!active) return;
    if (!["NotAllowedError", "AbortError"].includes(e.name)) fail();
    else if (video.paused) onPlayback?.(false);
  });
  return stop;
}
