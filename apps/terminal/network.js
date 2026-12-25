/** Transient, same-origin calls. Session identifiers never go into page URLs. */
export async function api(path, data, sessionID, signal, onFirst, voice) {
  const binary = data instanceof Blob;
  const headers = onFirst ? { Accept: "application/x-ndjson" } : {};
  const options = { cache: "no-store", headers, credentials: "same-origin", redirect: "error" };
  if (sessionID && path.startsWith("status?")) headers["X-Session-ID"] = sessionID;
  if (data) {
    headers["X-Rihla"] = "1";
    if (path === "realtime" && voice) headers["X-Rihla-Voice"] = voice;
    headers["Content-Type"] = binary ? data.type || "image/jpeg" : "application/json";
    if (binary && sessionID) headers["X-Session-ID"] = sessionID;
    options.body = binary ? data : JSON.stringify(data);
    options.method = "POST";
    options.keepalive = path === "end";
  }
  const abort = new AbortController();
  const cancel = () => abort.abort();
  if (signal?.aborted) cancel();
  else signal?.addEventListener("abort", cancel, { once: true });
  const timeout = path.includes("partial=1") ? 2400 : path.startsWith("transcribe?") ? 8000 :
    path === "realtime" ? 9500 : path === "ask" ? 8500 : 6000;
  const timer = setTimeout(cancel, timeout);
  try {
    const response = await fetch("/v2/" + path, { ...options, signal: abort.signal });
    if (!response.ok) {
      const reason = path === "realtime" ? (await response.json().catch(() => ({}))).detail : null;
      throw Object.assign(new Error(path), { status: response.status, reason });
    }
    if (!onFirst || !response.headers.get("content-type")?.startsWith("application/x-ndjson"))
      return await response.json();
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "", started = false;
    while (true) {
      const { value, done } = await reader.read();
      if (done) throw Error("incomplete answer");
      buffer += decoder.decode(value, { stream: true });
      if (buffer.length > 65536) throw Error("answer too large");
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        const event = JSON.parse(line);
        if (event.error) throw Object.assign(new Error(path), { status: event.error });
        if (event.answer) return event.answer;
        if (event.first && !started) {
          started = true;
          onFirst(event.first, event.lang);
        }
      }
    }
  } finally {
    signal?.removeEventListener("abort", cancel);
    clearTimeout(timer);
  }
}
