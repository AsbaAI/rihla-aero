/** Transient, same-origin calls. Session identifiers never go into page URLs. */
export async function api(path, data, sessionID) {
  const image = data instanceof Blob;
  const headers = {};
  const options = { cache: "no-store", headers, credentials: "omit", redirect: "error" };
  if (data) {
    headers["X-Rihla"] = "1";
    headers["Content-Type"] = image ? "image/jpeg" : "application/json";
    if (image) headers["X-Session-ID"] = sessionID;
    options.body = image ? data : JSON.stringify(data);
    options.method = "POST";
    options.keepalive = path === "end";
  }
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), path === "ask" ? 18000 : 6000);
  try {
    const response = await fetch("/v2/" + path, { ...options, signal: abort.signal });
    if (!response.ok) throw Object.assign(new Error(path), { status: response.status });
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}
