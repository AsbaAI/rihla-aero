// La caméra d’accueil reste indépendante du dialogue. Seuls le match et le
// côté suggéré arrivent ici, sans image ni état d’une caméra du navigateur.
const sides = ["team", "opponent"];

function reaction(match, side) {
  const { phase, team_score, opponent_score } = match;
  if (!side && phase !== "finished") return "support";
  if (phase === "finished" && team_score === opponent_score) return "draw";
  if (!side || side === "neutral") return phase === "finished" ? "fairPlay" : "match";
  if (phase === "upcoming") return "cheer";
  if (phase === "live") return "cheerLive";
  const winner = team_score > opponent_score ? "team" : "opponent";
  return side === winner ? "win" : "loss";
}

function greeting(match, side, t, detected) {
  const key = reaction(match, side);
  const line = (name) => t(name).replace("{team}", () => match[side]);
  const pose = { win: "clap", loss: "heart", cheer: "cheer", cheerLive: "cheer" }[key] || "present";
  const message = (detected ? line("jerseyHint") + " " : "") + line(key);
  const fallback = detected && key === "cheer" && match[side] === "Atlas" ? "atlas" : key;
  return { message, pose, fallback };
}

export function jerseyGreeting(match, side, t) {
  const valid = match.jersey && sides.includes(side);
  return greeting(match, valid ? side : null, t, valid);
}

function suggestedSide(state, hint) {
  const match = state.match;
  if (!state.vision || !match.jersey || !match.event_id || hint?.event_id !== match.event_id)
    return null;
  return sides.includes(hint.side) ? hint.side : null;
}

export function openMatch({
  state,
  jerseyHint = state.jerseyHint,
  scanned,
  t,
  element,
  content,
  say,
  act = () => {},
  correctedSide = null,
  onCorrection = () => {},
}) {
  let match = state.match;
  let detected = suggestedSide(state, jerseyHint);
  let correction = correctedSide;
  let closed = false;
  const panel = element("section", undefined, "matchPanel");
  const heading = element("div", undefined, "matchBoard");
  const message = element("p", undefined, "matchMessage");
  message.setAttribute("role", "status");
  const manual = element("p", t("correctTeam"), "matchManual");
  const choices = element("div", undefined, "matchChoices");
  panel.append(heading, message, manual, choices);
  content.append(panel);

  for (const side of [...sides, "neutral"]) {
    const item = element("button", side === "neutral" ? t("neutral") : match[side], "minor");
    item.type = "button";
    item.dataset.side = side;
    if (side !== "neutral") item.prepend(element("span", undefined, "teamColour"));
    item.onclick = () => {
      if (closed) return;
      correction = side;
      onCorrection(side);
      respond();
    };
    choices.append(item);
  }

  function respond(details = "") {
    // Une correction explicite, y compris le choix neutre, a toujours priorité.
    const selected = correction ?? detected;
    manual.hidden = !selected;
    for (const item of choices.children)
      item.setAttribute("aria-pressed", item.dataset.side === selected);
    const result = correction
      ? greeting(match, correction, t, false)
      : jerseyGreeting(match, detected, t);
    message.textContent = result.message;
    act(result.pose);
    say(result.message + details, null, "", result.fallback);
  }

  function render() {
    const score = match.phase !== "upcoming" && match.team_score != null;
    const stage = element("strong", t("demoMatch") + " · " + t(match.phase));
    const teams = element("h2", undefined, "matchTeams");
    const detail = [match.stadium, match.city, match.time].join(" · ");
    const spoken = [];
    for (const side of sides) {
      const name = element("bdi", match[side]);
      const points = score ? " " + match[side + "_score"] : "";
      const team = element("span");
      team.append(name);
      if (score) team.append(element("b", points));
      teams.append(team);
      spoken.push(match[side] + points);
      choices.querySelector('[data-side="' + side + '"] .teamColour').style.backgroundColor =
        match[side + "_color"];
    }
    heading.replaceChildren(stage, teams, element("p", detail));
    if (scanned) heading.append(element("small", t("demoTicket")));
    respond(" " + [stage.textContent, ...spoken, detail].join(". "));
  }

  render();
  return {
    close() {
      closed = true;
    },
    update(next, hint = next.jerseyHint) {
      const event = next.match;
      if (closed || !event || ["event_id", "team", "opponent"].some((k) => event[k] !== match[k]))
        return false;
      const previous = detected;
      if (!next.vision || !event.jersey) detected = null;
      else if (hint !== undefined) detected = suggestedSide(next, hint);
      if (JSON.stringify(event) !== JSON.stringify(match)) {
        match = event;
        render();
      } else if (!correction && previous !== detected) respond();
      return true;
    },
  };
}
