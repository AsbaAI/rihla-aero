// Une seule sortie à la fois. La piste du clip porte sa propre voix synchronisée.
export function createPortrait(frame) {
  const photo = frame.querySelector("img");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let sequence = 0, timer, clip, utterance;

  function pose(state, number = "01") {
    frame.dataset.state = state;
    if (photo.dataset.pose !== number) {
      photo.dataset.pose = number;
      photo.src = "/portrait/" + number + ".webp";
    }
  }
  photo.onerror = () => {
    if (photo.dataset.pose !== "01") pose("idle");
  };

  function release() {
    clearTimeout(timer);
    if (!clip) return;
    clip.onended = clip.onerror = clip.onplaying = null;
    clip.pause();
    clip.removeAttribute("src");
    clip.load();
    clip.remove();
    clip = null;
  }

  function stop(state = "idle") {
    sequence++;
    release();
    if (utterance) {
      utterance.onboundary = utterance.onstart = utterance.onend = utterance.onerror = null;
      utterance = null;
      window.speechSynthesis?.cancel();
    }
    pose(state, state === "listening" || state === "pending" ? "11" : "01");
  }

  function present({ text, locale, audio, greeting, movie, turn, stepIndex }) {
    stop();
    const id = sequence;
    const number = greeting ? "02" : turn === "left" ? "12" : turn === "right" ? "13" : "04";
    const current = () => sequence === id;
    function finish() {
      if (!current()) return;
      stop(greeting ? "listening" : "idle");
      if (!greeting) pose("ready", "04");
    }
    function fallback() {
      if (!current()) return;
      release();
      const speaking = audio && window.speechSynthesis;
      const initial = speaking && turn ? "04" : number;
      pose(greeting ? "greeting" : "reply", initial);
      timer = setTimeout(finish, 3000);
      if (!speaking) return;
      try {
        utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = locale;
        utterance.onstart = () => {
          if (!current()) return;
          clearTimeout(timer);
          pose("speaking", initial);
          timer = setTimeout(finish, 30000);
        };
        // Sans frontière de mot, rester neutre plutôt que pointer trop tôt.
        utterance.onboundary = (event) => {
          if (current() && event.charIndex >= stepIndex) pose("speaking", number);
        };
        utterance.onend = finish;
        utterance.onerror = () => {
          if (!current()) return;
          pose(greeting ? "greeting" : "reply", number);
          clearTimeout(timer);
          timer = setTimeout(finish, 3000);
        };
        speechSynthesis.speak(utterance);
      } catch {
        pose(greeting ? "greeting" : "reply", number);
      }
    }
    if (!greeting || !movie || !audio || reduced.matches) return fallback();

    const video = document.createElement("video");
    clip = video;
    video.playsInline = true;
    video.hidden = true;
    video.src = movie;
    frame.append(video);
    let started = false;
    function failed() {
      if (!current() || clip !== video) return;
      // Ne pas répéter un salut déjà entendu si le décodage s'interrompt.
      if (started) finish();
      else fallback();
    }
    video.onplaying = () => {
      if (clip !== video || started) return;
      started = true;
      clearTimeout(timer);
      video.hidden = false;
      frame.dataset.state = "video";
      timer = setTimeout(finish, 15000);
    };
    video.onended = finish;
    video.onerror = failed;
    timer = setTimeout(failed, 1800);
    video.play().catch(failed);
  }
  reduced.addEventListener("change", () => {
    if (reduced.matches && clip) stop();
  });
  return { stop, present };
}
