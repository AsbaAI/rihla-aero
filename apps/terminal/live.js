// Lancer uniquement un modèle déjà installé. Garder la session initiale vierge
// et jeter chaque copie après usage, y compris après interruption.
const instruction = "For the NOURIA airport assistant, choose one exact key from options. " +
  "Never return explanations or new information.";
let opening, base, retry, revision = 0, delay = 1000;

function reconnect() {
  closeDialogue();
  retry = setTimeout(prepareDialogue, delay);
  delay = Math.min(30000, delay * 2);
}

export function prepareDialogue() {
  if (opening || !globalThis.LanguageModel || document.hidden) return;
  clearTimeout(retry);
  const epoch = revision;
  opening = (async () => {
    const options = { initialPrompts: [{ role: "system", content: instruction }] };
    if (await LanguageModel.availability(options) !== "available" || epoch !== revision) {
      if (epoch === revision) opening = null;
      return;
    }
    const session = await LanguageModel.create(options);
    if (epoch !== revision) session.destroy();
    else {
      base = session;
      delay = 1000;
    }
  })().catch(() => { if (epoch === revision) reconnect(); });
}

export function closeDialogue() {
  clearTimeout(retry);
  revision++;
  base?.destroy();
  base = opening = null;
}

let context = 0;
export function forgetDialogue() {
  context++;
}

export async function refineReply(answer, stop) {
  const previous = context;
  const task = answer.dialogue;
  if (!task || !base?.clone || stop?.aborted) return;
  const controller = new AbortController();
  const { signal } = controller;
  const abort = () => controller.abort();
  stop?.addEventListener("abort", abort, { once: true });
  const epoch = revision;
  let session, timeout;
  async function classify() {
    session = await base.clone({ signal });
    if (signal.aborted || revision !== epoch) {
      session.destroy();
      return;
    }
    const prompt = JSON.stringify(task);
    if (!session.promptStreaming) return (await session.prompt(prompt, { signal })).trim();
    let label = "";
    for await (const part of session.promptStreaming(prompt, { signal })) {
      if (signal.aborted || epoch !== revision || label.length > 48) return;
      label += part;
    }
    return label.trim();
  }
  try {
    const key = await Promise.race([
      classify(),
      new Promise(resolve => { timeout = setTimeout(resolve, 650); }),
    ]);
    if (epoch !== revision || !key || signal.aborted || previous !== context) return;
    if (!Object.hasOwn(task.options, key)) return;
    const value = task.options[key];
    if (answer.choices?.includes(value))
      answer.choices = [value, ...answer.choices.filter(poi => poi !== value)];
    else if (answer.agent === "welcome") answer.message = value;
  } catch {
    if (epoch === revision && !signal.aborted) reconnect();
  } finally {
    clearTimeout(timeout);
    stop?.removeEventListener("abort", abort);
    controller.abort();
    session?.destroy();
  }
}
