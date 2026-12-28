import { label, languages } from "./labels.js";
import { icon } from "./icons.js";
import { routeLink } from "./commerce.js";

// Le serveur fournit un lien temporaire ou un mémo hors ligne, sans session.
const words = {
  loading: ["Préparation du QR…", "Preparing QR…", "جارٍ إعداد الرمز…", "Preparando QR…", "كنوجّدو الكود…"],
  thanks: ["Merci !", "Thank you!", "شكرًا لك!", "¡Gracias!", "شكراً ليك!"],
  scan: [
    "Scannez ce code pour garder votre itinéraire.",
    "Scan this code to save your route.",
    "امسح الرمز للاحتفاظ بمسارك.",
    "Escanea el código para guardar tu ruta.",
    "سكاني هاد الكود باش تحتافظ بالطريق.",
  ],
  qr: ["QR de l’itinéraire", "Route QR code", "رمز المسار", "QR de la ruta", "كود الطريق"],
  home: ["Accueil dans {n} s", "Home in {n} s", "الرئيسية خلال {n} ث", "Inicio en {n} s", "الرئيسية من هنا لـ {n} ث"],
  more: ["Rester 10 s", "Stay 10 s", "البقاء ١٠ ثوان", "Quedarme 10 s", "نبقى 10 ثواني"],
  unavailable: [
    "QR indisponible. Consultez le plan.",
    "QR unavailable. Please use the map.",
    "الرمز غير متاح. راجع الخريطة.",
    "QR no disponible. Consulta el plano.",
    "الكود ما متوفرش. شوف الخريطة.",
  ],
};

function node(tag, text) {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  return item;
}

export function createRouteFinish({ request, lang, announce, home, ready, onComplete, onCancel }) {
  const $ = id => document.getElementById(id);
  const text = key => words[key][languages.indexOf(lang())] || words[key][0];
  let mode, active;

  function cancel(release = true) {
    if (!active) return;
    const current = active;
    active = null;
    current.controller.abort();
    clearTimeout(current.timer);
    clearTimeout(current.countdown);
    clearTimeout(current.retry);
    clearTimeout(current.load);
    current.panel.remove();
    if (release) onCancel?.();
  }

  function complete(manual = false) {
    cancel(false);
    const current = active = { controller: new AbortController(), panel: node("section") };
    onComplete?.();
    const { panel, controller } = current;
    const valid = () => current === active && ready() && !$("guide").hidden &&
      !$("question").value && !["hearing", "transcribing", "checking"].includes($("mic").dataset.phase);
    function later(fn, delay) {
      clearTimeout(current.timer);
      current.timer = setTimeout(() => {
        if (valid()) fn();
        else if (current === active) cancel();
      }, delay);
    }

    // Tant que la consigne de trajet est en cours, ne pas la couper pour
    // remercier. Un moteur vocal qui ne termine jamais ne doit pas bloquer le QR.
    function speak(line, remaining = 30) {
      clearTimeout(current.retry);
      if (valid() && announce(line, panel.dataset.phase) === false && remaining > 0)
        current.retry = setTimeout(() => speak(line, remaining - 1), 150);
    }

    function preparePanel() {
      panel.id = "routeFinish";
      panel.dataset.phase = "thanks";
      const message = node("strong", text(manual ? "loading" : "thanks"));
      message.setAttribute("role", "status");
      panel.append(message);
      $("wayfinding").after(panel);
      const image = Promise.race([prepare(), new Promise(resolve => {
        current.load = setTimeout(() => {
          controller.abort();
          resolve(null);
        }, 5000);
      })]).finally(() => clearTimeout(current.load));
      if (!manual) speak(text("thanks"), 12);
      later(async () => {
        const qr = await image;
        if (valid()) display(qr);
        else if (current === active) cancel();
      }, manual ? 0 : 2000);
    }

    async function prepare() {
      try {
        const { image, url } = await request("route-qr", { lang: lang() }, null, controller.signal);
        if (!valid() || !image?.startsWith("data:image/png;base64,")) return;
        const qr = new Image();
        qr.alt = text("qr");
        qr.src = image;
        await qr.decode();
        return { qr, link: routeLink(url, lang()) };
      } catch {
        // Jamais de code fabriqué sur le client ni de réemploi du QR précédent.
        return null;
      }
    }

    function display(result) {
      const { qr, link } = result || {};
      // Le retour automatique part de l’affichage effectif, après décodage.
      const intro = text(qr ? "scan" : "unavailable");
      const heading = node("strong", intro);
      heading.setAttribute("role", "status");
      const close = node("button");
      close.type = "button";
      close.className = "plain";
      close.id = "hideRouteQr";
      close.setAttribute("aria-label", label("close", lang()));
      close.append(icon(node("i"), "close"));
      close.onclick = () => {
        cancel();
        $("routeQr")?.focus({ preventScroll: true });
      };
      const extra = node("button", text("more"));
      extra.type = "button";
      extra.className = "minor";
      extra.id = "keepRoute";
      const clock = node("span");
      clock.setAttribute("role", "timer");
      const controls = node("div");
      controls.append(clock, extra);
      panel.dataset.phase = qr ? "qr" : "unavailable";
      panel.replaceChildren(heading, close);
      if (qr) panel.append(qr);
      if (link) panel.append(link);
      panel.append(controls);
      if (!$("move").hidden) {
        const transfer = node("button", label("move", lang()));
        transfer.id = "transferAtFinish";
        transfer.className = "plain";
        transfer.onclick = () => $("move").click();
        panel.append(transfer);
      }

      function restart(duration = 10000) {
        clearTimeout(current.countdown);
        const until = performance.now() + duration;
        function tick() {
          const seconds = Math.ceil((until - performance.now()) / 1000);
          clock.textContent = text("home").replace("{n}", Math.max(0, seconds));
          if (seconds > 0) current.countdown = setTimeout(tick, 1000);
        }
        tick();
        later(() => {
          cancel(false);
          home();
        }, duration);
      }
      extra.onclick = () => restart();
      panel.addEventListener("focusin", () => restart());
      panel.onkeydown = event => {
        if (event.key === "Escape") close.click();
      };
      panel.onclick = event => {
        if (!event.target.closest("button") && valid()) restart();
      };
      restart(8000);
      speak(intro);
    }

    later(preparePanel, manual ? 0 : 3000);
  }

  // La fin du film suit le décodage réel, y compris après pause, reprise
  // ou changement de vitesse. L’arrêt volontaire ne constitue pas une arrivée.
  $("film").addEventListener("ended", event => {
    if (mode === "film" && event.target.ended) complete();
  }, true);
  $("film").addEventListener("play", () => cancel(false), true);
  $("question").addEventListener("input", () => cancel());
  for (const type of ["touchmove", "wheel"]) {
    document.addEventListener(type, event => {
      if (active && !active.panel.contains(event.target)) cancel();
    }, { passive: true });
  }
  $("tour").addEventListener("routecomplete", () => { if (mode === "tour") complete(); });
  $("map").addEventListener("routecomplete", () => { if (mode === "map") complete(); });

  function view(next, redraw = false) {
    cancel();
    mode = next;
    // Traduire la carte après fermeture du QR ne constitue pas une arrivée.
    if (mode !== "map" || redraw) return;
    // Si le plan est suivi d’une flèche ou d’un film, seule la dernière
    // présentation doit lancer le décompte. La carte seule est immédiate.
    queueMicrotask(() => {
      if (mode === "map" && !$("guide").hidden && $("turnCue").hidden &&
          !$("map").classList.contains("tracing")) complete();
    });
  }
  return { cancel, view, open: () => complete(true), pending: () => !!active };
}
