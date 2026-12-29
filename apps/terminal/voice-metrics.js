// Diagnostic volontaire, en mémoire uniquement. Ne reçoit jamais de contenu
// du micro, du texte, de la caméra, de la session ou du canal WebRTC.
export function voiceMetrics(anchor) {
  const view = document.createElement("details");
  view.id = "voiceMetrics";
  view.dir = "ltr";
  view.lang = "fr";
  const title = document.createElement("summary");
  title.textContent = "Diagnostic vocal local";
  const stats = document.createElement("div");
  view.append(title, stats);
  anchor.after(view);
  const labels = { delta: "Début détecté → premiers mots", final: "Fin détectée → texte final",
    card: "Fin détectée → proposition", audio: "Fin détectée → début de lecture Realtime" };
  const samples = new Map();
  const live = { gptDuring: 0, gptAfter: 0, gptFinal: 0 };
  let times = {}, filter = "…", fallback = 0, rejected = 0, reused = 0, actions = 0;
  function render() {
    const lines = ["Filtre " + filter,
      "GPT Live · premiers mots avant la fin de parole " + live.gptDuring + " · après " + live.gptAfter,
      "GPT Live · textes définitifs " + live.gptFinal,
      "Calculs réutilisés " + reused + " · Actions " + actions,
      "Essais écartés " + rejected + " · Replis " + fallback];
    for (const [name, values] of samples) {
      const sorted = [...values].sort((a, b) => a - b);
      const quantile = q => sorted[Math.ceil(q * sorted.length) - 1];
      lines.push(labels[name] + " · " + values.at(-1) + " ms" +
        " · médiane " + quantile(.5) + " ms · p95 " + quantile(.95) + " ms (n = " + values.length + ")");
    }
    stats.replaceChildren(...lines.map(line => {
      const row = document.createElement("p");
      row.textContent = line;
      return row;
    }));
  }
  view.ontoggle = render;
  return name => {
    const now = performance.now();
    switch (name) {
      case "gptDuring": case "gptAfter": case "gptFinal": live[name]++; break;
      case "rnnoise": filter = "RNNoise"; break;
      case "browser": filter = "navigateur"; break;
      case "fallback": fallback++; break;
      case "action": actions++; break;
      case "reuse": reused++; break;
      case "reject": rejected++; times = {}; break;
      case "speech": times = { speech: now }; break;
      case "end": times.end ??= now; break;
      default: {
        const origin = name === "delta" ? times.speech : times.end;
        if (!Object.hasOwn(labels, name) || origin == null || times[name] != null) return;
        times[name] = now;
        const list = samples.get(name) || [];
        list.push(Math.round(now - origin));
        if (list.length > 50) list.shift();
        samples.set(name, list);
      }
    }
    if (view.open) render();
  };
}
