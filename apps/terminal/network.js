/** Transient, same-origin calls. Session identifiers never go into page URLs. */
export async function api(path, data, sessionID, signal) {
  const binary = data instanceof Blob;
  const headers = {};
  const options = { cache: "no-store", headers, credentials: "same-origin", redirect: "error" };
  if (data) {
    headers["X-Rihla"] = "1";
    headers["Content-Type"] = binary ? data.type || "image/jpeg" : "application/json";
    if (binary && sessionID) headers["X-Session-ID"] = sessionID;
    options.body = binary ? data : JSON.stringify(data);
    options.method = "POST";
    options.keepalive = path === "end";
  }
  const abort = new AbortController();
  const cancel = () => abort.abort();
  signal?.addEventListener("abort", cancel, { once: true });
  const timeout = path.startsWith("transcribe?") ? 45000 : path === "ask" ? 18000 : 6000;
  const timer = setTimeout(cancel, timeout);
  try {
    const response = await fetch("/v2/" + path, { ...options, signal: abort.signal });
    if (!response.ok) throw Object.assign(new Error(path), { status: response.status });
    return await response.json();
  } finally {
    signal?.removeEventListener("abort", cancel);
    clearTimeout(timer);
  }
}
