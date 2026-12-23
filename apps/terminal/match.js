import { observeCamera } from "./gestures.js";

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
function compare(pixels, match) {
  const reference = (hex) =>
    colour(
      ...hex
        .slice(1)
        .match(/../g)
        .map((v) => parseInt(v, 16)),
    );
  const first = reference(match.team_color);
  const second = reference(match.opponent_color);
  let a = 0,
    b = 0;
  for (let i = 0; i < pixels.length; i += 4) {
    // Une image bouchée ou brûlée n'est pas une preuve de maillot noir ou blanc.
    if (
      Math.max(pixels[i], pixels[i + 1], pixels[i + 2]) < 15 ||
      Math.min(pixels[i], pixels[i + 1], pixels[i + 2]) > 246
    )
      continue;
    const sample = colour(pixels[i], pixels[i + 1], pixels[i + 2]);
    const da = distance(sample, first);
    const db = distance(sample, second);
    if (da < 0.38 && da + 0.25 < db) a++;
    if (db < 0.38 && db + 0.25 < da) b++;
  }
  const minimum = (pixels.length / 4) * 0.72;
  return a >= minimum ? "team" : b >= minimum ? "opponent" : null;
}

function reaction(match, side) {
  if (!side && match.phase !== "finished") return "support";
  const { phase, team_score, opponent_score } = match;
  if (phase === "finished" && team_score === opponent_score) return "draw";
  if (!side || side === "neutral") return phase === "finished" ? "fairPlay" : "match";
  if (phase === "upcoming") return "cheer";
  if (phase === "live") return "cheerLive";
  const winner = team_score > opponent_score ? "team" : "opponent";
  return side === winner ? "win" : "loss";
}

// Supporter preferences and camera state live only as long as this dialog.
export function openMatch({ state, scanned, t, element, content, say, act = () => {} }) {
  let match = state.match;
  let allowJersey = state.vision && match.jersey;
  let selected = null;
  let stopCamera;
  const panel = element("section", undefined, "matchPanel");
  const heading = element("div", undefined, "matchBoard");
  const message = element("p", undefined, "matchMessage");
  message.setAttribute("role", "status");
  const choices = element("div", undefined, "matchChoices");
  const prompt = element("div", undefined, "jerseyPrompt");
  const preview = element("div", undefined, "jerseyPreview");
  const manual = element("p", t("manualTeam"), "matchManual");
  panel.append(heading, message, prompt, preview, manual, choices);
  content.append(panel);

  function button(text, run, style = "minor") {
    const el = element("button", text, style);
    el.type = "button";
    el.onclick = run;
    return el;
  }

  function close() {
    stopCamera?.();
    stopCamera = null;
    preview.replaceChildren();
    prompt.hidden = !allowJersey || !!selected;
    choices.hidden = manual.hidden = false;
  }

  function line(key, side) {
    return t(key).replace("{team}", () => match[side]);
  }

  function pose(key) {
    act({ win: "clap", loss: "heart", cheer: "cheer", cheerLive: "cheer" }[key] || "present");
  }

  function startCamera() {
    if (stopCamera || !allowJersey || selected) return;
    const video = element("video", undefined, "mirror");
    const frame = element("figure", undefined, "jerseyFrame");
    const meter = element("progress", undefined, "jerseyMeter");
    meter.max = 1;
    meter.value = 0;
    meter.setAttribute("aria-label", t("jerseyFrame"));
    frame.append(video);
    const cancel = button(t("jerseyCancel"), () => {
      close();
      message.textContent = t(reaction(match, null));
      say(message.textContent);
      prompt.querySelector("button").focus();
    });
    prompt.hidden = choices.hidden = manual.hidden = true;
    preview.append(frame, meter, cancel);
    message.textContent = t("jerseyFrame");
    say(message.textContent);
    cancel.focus();
    let candidate,
      since,
      previous,
      samples = 0,
      first;
    stopCamera = observeCamera(
      video,
      (pixels, now) => {
        first ??= now;
        const side = compare(pixels, match);
        if (side !== candidate || previous === undefined || now - previous > 700) {
          candidate = side;
          since = now;
          samples = 0;
        }
        previous = now;
        samples++;
        meter.value = side ? Math.min((now - since) / 960, samples / 5, 1) : 0;
        if (meter.value === 1) return side;
        // Laisser le temps de cadrer. Un tissu ambigu ne désigne aucune équipe.
        if (!side && now - first >= 4300 && now - since >= 2100) return "uncertain";
        return null;
      },
      (result) => {
        close();
        if (result === "team" || result === "opponent") {
          choose(result, true);
          choices.querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
        } else {
          const key = result === "unavailable" ? "jerseyError" : "jerseyUnclear";
          message.textContent = t(key) + " " + t(reaction(match, null));
          say(message.textContent);
          prompt.querySelector("button").focus({ preventScroll: true });
        }
      },
      0.4,
    );
  }
  function choose(side, detected = false) {
    close();
    selected = side;
    prompt.hidden = true;
    manual.textContent = t("correctTeam");
    for (const item of choices.children)
      item.setAttribute("aria-pressed", item.dataset.side === side);
    const key = reaction(match, selected);
    const intro = detected ? line("jerseyHint", side) + " " : "";
    message.textContent = intro + line(key, side);
    pose(key);
    const fallback = detected && key === "cheer" && match[side] === "Atlas" ? "atlas" : key;
    say(message.textContent, null, "", fallback);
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
      prompt.append(
        element("p", t("jerseyPrivacy")),
        button(t("jerseyAllow"), startCamera, "major"),
      );
    const key = reaction(match, selected);
    manual.textContent = t(selected ? "correctTeam" : "manualTeam");
    message.textContent = line(key, selected);
    pose(key);
    const narration = [stage.textContent, ...spoken, detail, message.textContent].join(". ");
    say(
      prompt.hidden ? narration : narration + " " + t("jerseyInvite"),
      null,
      "",
      !prompt.hidden && key === "support" ? "matchIntro" : key,
    );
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
