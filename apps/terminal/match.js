// Compare only the central patch shown to the passenger. Discard dim or
// desaturated samples rather than assigning the nearest team by default.
function colour(r, g, b) {
  const low = Math.min(r, g, b);
  const high = Math.max(r, g, b);
  const range = high - low;
  if (range < 26 && high < 56) return "black";
  if (range < 35 && low > 188) return "white";
  if (high < 62 || range < 38 || range / high < 0.28) return null;
  return [r, g, b].map((value) => (value - low) / range);
}
function distance(a, b) {
  if (!a || !b) return Infinity;
  if (typeof a === "string" || typeof b === "string") return a === b ? 0 : Infinity;
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}
function compare(video, match) {
  const canvas = document.createElement("canvas");
  canvas.width = 40;
  canvas.height = 24;
  const ctx = canvas.getContext("2d", { alpha: false });
  // The preview uses object-fit:cover at 16:9. Its central 40% stays
  // unchanged by mirroring, including for portrait and 4:3 cameras.
  const width = 0.4 * Math.min(video.videoWidth, (video.videoHeight * 16) / 9);
  const height = (width * 9) / 16;
  const x = (video.videoWidth - width) / 2;
  const y = (video.videoHeight - height) / 2;
  const reference = (hex) =>
    colour(
      ...hex
        .slice(1)
        .match(/../g)
        .map((v) => parseInt(v, 16)),
    );
  const first = reference(match.team_color);
  const second = reference(match.opponent_color);
  let pixels;
  try {
    ctx.drawImage(video, x, y, width, height, 0, 0, canvas.width, canvas.height);
    pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  } finally {
    canvas.width = 0;
  }
  let a = 0,
    b = 0;
  for (let i = 0; i < pixels.length; i += 4) {
    const sample = colour(pixels[i], pixels[i + 1], pixels[i + 2]);
    const da = distance(sample, first);
    const db = distance(sample, second);
    if (da < 0.38 && da + 0.25 < db) a++;
    if (db < 0.38 && db + 0.25 < da) b++;
  }
  const minimum = (pixels.length / 4) * 0.6;
  pixels.fill(0);
  return a >= minimum ? "team" : b >= minimum ? "opponent" : null;
}

function reaction(match, side) {
  if (!side) return "support";
  const { phase, team_score, opponent_score } = match;
  if (phase === "finished" && team_score === opponent_score) return "draw";
  if (side === "neutral") return phase === "finished" ? "fairPlay" : "match";
  if (phase === "upcoming") return "cheer";
  if (phase === "live") return "cheerLive";
  const winner = team_score > opponent_score ? "team" : "opponent";
  return side === winner ? "win" : "loss";
}

// Supporter preferences and camera state live only as long as this dialog.
export function openMatch({ state, scanned, t, element, content, say }) {
  let match = state.match;
  let allowJersey = state.vision && match.jersey;
  let selected = null;
  let camera, timer;
  const panel = element("section", undefined, "matchPanel");
  const heading = element("div", undefined, "matchBoard");
  const message = element("p", undefined, "matchMessage");
  message.setAttribute("role", "status");
  const choices = element("div", undefined, "matchChoices");
  const prompt = element("div", undefined, "jerseyPrompt");
  const preview = element("div", undefined, "jerseyPreview");
  panel.append(heading, message, choices, prompt, preview);
  content.append(panel);

  function button(text, run, style = "minor") {
    const el = element("button", text, style);
    el.type = "button";
    el.onclick = run;
    return el;
  }

  function close() {
    clearTimeout(timer);
    if (!camera) return;
    const video = camera;
    camera = null;
    video.pause();
    video.srcObject?.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
    preview.replaceChildren();
    prompt.hidden = !allowJersey || !!selected;
  }

  function respond(key, side) {
    const text = t(key).replace("{team}", () => match[side]);
    message.textContent = text;
    say(text);
  }

  async function startCamera() {
    if (camera || !allowJersey || selected) return;
    const video = element("video", undefined, "mirror");
    camera = video;
    video.muted = video.playsInline = true;
    const frame = element("figure", undefined, "jerseyFrame");
    frame.append(video);
    function finish(key, side) {
      if (camera !== video) return;
      close();
      respond(key, side);
      choices.querySelector("button").focus();
    }
    const fail = () => finish("jerseyError");
    const capture = button(
      t("jerseyCompare"),
      () => {
        if (camera !== video) return;
        try {
          const side = compare(video, match);
          finish(side ? "jerseyHint" : "jerseyUnclear", side);
        } catch {
          fail();
        }
      },
      "major",
    );
    capture.disabled = true;
    const cancel = button(t("jerseyCancel"), () => finish("support"));
    prompt.hidden = true;
    preview.append(frame, capture, cancel);
    respond("jerseyFrame");
    cancel.focus();
    timer = setTimeout(() => finish("jerseyUnclear"), 15000);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 360 } },
        audio: false,
      });
      if (camera !== video) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      stream.getVideoTracks().forEach((track) => (track.onended = fail));
      video.onerror = fail;
      video.srcObject = stream;
      await video.play();
      if (camera === video) capture.disabled = false;
    } catch {
      fail();
    }
  }

  function choose(side) {
    close();
    selected = side;
    prompt.hidden = true;
    for (const item of choices.children)
      item.setAttribute("aria-pressed", item.dataset.side === side);
    respond(reaction(match, selected), selected);
  }

  function render() {
    const phase = t(match.phase);
    const score = match.phase !== "upcoming" && match.team_score !== null;
    const stage = element("strong", t("demoMatch") + " · " + phase);
    const teams = element("h2", undefined, "matchTeams");
    const detail = [match.stadium, match.city, match.time].join(" · ");
    const spoken = [];
    for (const side of ["team", "opponent"]) {
      const name = element("bdi", match[side]);
      const points = score ? " " + match[side + "_score"] : "";
      const team = element("span");
      team.append(name);
      if (score) team.append(element("b", points));
      teams.append(team);
      spoken.push(match[side] + points);
    }
    heading.replaceChildren(stage, teams, element("p", detail));
    if (scanned) heading.append(element("small", t("demoTicket")));
    choices.replaceChildren();
    for (const side of ["team", "opponent", "neutral"]) {
      const name = side === "neutral" ? t("neutral") : match[side];
      const item = button(name, () => choose(side));
      item.dataset.side = side;
      item.setAttribute("aria-pressed", side === selected);
      if (side !== "neutral") {
        const dot = element("span", undefined, "teamColour");
        dot.style.backgroundColor = match[side + "_color"];
        item.prepend(dot);
      }
      choices.append(item);
    }
    prompt.hidden = !allowJersey || !!selected;
    if (allowJersey && !prompt.childElementCount)
      prompt.append(element("p", t("jerseyPrivacy")), button(t("jerseyAllow"), startCamera));
    const key = reaction(match, selected);
    message.textContent = t(key).replace("{team}", () => match[selected]);
    const line = [stage.textContent, ...spoken, detail, message.textContent].join(". ");
    say(prompt.hidden ? line : line + " " + t("jerseyInvite"));
  }

  render();
  return {
    close,
    update(next) {
      const event = next.match;
      if (!event || ["event_id", "team", "opponent"].some((k) => event[k] !== match[k]))
        return false;
      const allowed = next.vision && event.jersey;
      if (allowJersey !== allowed || JSON.stringify(event) !== JSON.stringify(match)) {
        close();
        allowJersey = allowed;
        match = event;
        render();
      }
      return true;
    },
  };
}
