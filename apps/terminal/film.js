// Le film illustre le parcours validé. Aucune destination n’est déduite d’un fichier.
export function playFilm(holder, film, title, fallback, control, t, resume, report) {
  const video = document.createElement("video");
  let active = true;
  let loading;
  function stop() {
    active = false;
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
  // Utiliser le temps du média, y compris en cas de pause ou de recalcul.
  const sync = () => report?.(video.currentTime, !video.paused);
  video.ontimeupdate = video.onseeked = sync;
  video.onplay = () => {
    control.textContent = t("pauseFilm");
    sync();
  };
  video.onpause = () => {
    control.textContent = t("playFilm");
    sync();
  };
  video.onended = () => { control.textContent = t("replay"); };
  control.onclick = () => {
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
    if (resume && resume.time < video.duration) video.currentTime = resume.time;
    sync();
  };
  video.onloadeddata = () => clearTimeout(loading);
  holder.append(video);
  loading = setTimeout(fail, 6000);
  video.src = film.url;
  if (!resume?.paused) video.play().catch((e) => {
    // Un navigateur qui refuse l’autoplay laisse la lecture manuelle disponible.
    if (active && !["NotAllowedError", "AbortError"].includes(e.name)) fail();
  });
  return stop;
}
