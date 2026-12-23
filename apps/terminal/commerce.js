// Chaque identifiant commercial appartient exclusivement à la session de la borne.
// Les transactions commerciales restent distinctes du QR de trajet (texte hors ligne).
const $ = (id) => document.getElementById(id);
const words = {
  guide: ["Itinéraire sur téléphone", "Route on phone", "المسار على هاتفك", "Ruta en el móvil"],
  memo: [
    "Scannez pour lire les étapes hors ligne. Vérifiez les écrans avant de partir.",
    "Scan for offline steps. Check airport screens before leaving.",
    "امسح الرمز لقراءة المراحل دون اتصال. تحقق من الشاشات قبل المغادرة.",
    "Escanee para leer los pasos sin conexión. Verifique las pantallas antes de salir.",
  ],
  coffee: ["Café Atlas", "Atlas café", "مقهى أطلس", "Café Atlas"],
  shop: ["Boutique Atlas", "Atlas shop", "متجر أطلس", "Tienda Atlas"],
  bags: [
    "Sacs et artisanat marocain",
    "Bags and Moroccan crafts",
    "حقائب وصناعة مغربية",
    "Bolsos y artesanía marroquí",
  ],
  drinks: [
    "Café et thé à la menthe",
    "Coffee and mint tea",
    "قهوة وشاي بالنعناع",
    "Café y té de menta",
  ],
  scan: [
    "Scannez et présentez le code en caisse.",
    "Scan and show the code at checkout.",
    "امسح الرمز وأظهره عند الدفع.",
    "Escanee el código y muéstrelo en caja.",
  ],
  scanVoice: [
    "Je vous offre dix pour cent de réduction pour toute la famille. Scannez ce code et présentez-le en caisse. Offre de démonstration.",
    "In this demo, you and your family get ten percent off. Scan this code and show it at checkout.",
    "عرض تجريبي. خصم عشرة في المئة لكل العائلة. امسح الرمز وأظهره عند الدفع.",
    "Oferta de demostración. Descuento del diez por ciento para toda la familia. Escanee el código y muéstrelo en caja.",
  ],
  demo: [
    "Toute la famille · Démo",
    "Whole family · Demo",
    "لكل العائلة · تجربة",
    "Toda la familia · Demo",
  ],
  zoom: ["Agrandir le QR", "Enlarge QR", "تكبير الرمز", "Ampliar QR"],
  until: ["Expire à", "Expires at", "ينتهي في", "Caduca a las"],
  loading: ["Préparation du QR…", "Preparing QR…", "جارٍ إعداد الرمز…", "Preparando QR…"],
  missing: [
    "QR indisponible. Suivez le trajet affiché.",
    "QR unavailable. Follow the displayed route.",
    "الرمز غير متاح. اتبع المسار المعروض.",
    "QR no disponible. Siga la ruta mostrada.",
  ],
  decline: ["Sans offre", "No offer", "بدون عرض", "Sin oferta"],
};
const darija = {
  guide: "الطريق فالتليفون",
  memo: "سكاني الكود باش تشوف الطريق بلا إنترنت. تأكّد من الشاشات قبل ما تمشي.",
  coffee: "قهوة أطلس",
  shop: "بوتيك أطلس",
  bags: "صاكات وصناعة تقليدية مغربية",
  drinks: "قهوة وأتاي بالنعناع",
  scan: "سكاني الكود وورّيه فالصندوق.",
  scanVoice: "فهاد التجربة عندك تخفيض ديال عشرة فالمية للعائلة كاملة. سكاني الكود وورّيه فالصندوق.",
  demo: "للعائلة كاملة · تجربة",
  zoom: "كبّر الكود",
  until: "صالح حتى",
  loading: "كنوجّدو الكود…",
  missing: "الكود ما متوفّرش. تبع الطريق اللي فالشاشة.",
  decline: "بلا عرض",
};
const word = (lang, key) =>
  lang === "ma" ? darija[key] : words[key][{ fr: 0, en: 1, es: 3 }[lang] ?? 2];
let rendered,
  modalNode,
  refused = false,
  expiry;

function dismiss() {
  modalNode = null;
}
function clear() {
  clearTimeout(expiry);
  if (modalNode?.isConnected) rendered?.dismiss();
  rendered = null;
  modalNode = null;
  $("routeQr")?.remove();
  $("couponCard")?.remove();
}
function options(p) {
  if (refused) {
    if (p.advice !== "SHOP_SELECTED") $("shop").hidden = true;
    if (p.advice !== "PAUSE_SELECTED") $("coffee").hidden = true;
  }
}
function decline() {
  refused = true;
  if (rendered) options(rendered.p);
  clearTimeout(expiry);
  $("couponCard")?.remove();
  if (modalNode?.id === "couponDetail") rendered.dismiss();
}
function reset() {
  clear();
  refused = false;
}
function zoomCoupon(ctx, receipt) {
  const { dialog, element, content, lang, say } = ctx;
  dialog("shopStop");
  const title = word(lang, receipt.merchant);
  $("title").textContent = title;
  const item = element("section", undefined, "passQR");
  item.id = "couponDetail";
  const qr = element("img");
  qr.src = receipt.image;
  qr.alt = title + " · QR";
  const code = element("bdi", receipt.code, "couponCode");
  code.dir = "ltr";
  item.append(
    element("h2", "−10 % · " + word(lang, "demo")),
    qr,
    element("p", word(lang, "scan")),
    code,
    element("small", expiration(lang, receipt)),
  );
  content.append(item);
  modalNode = item;
  say(word(lang, "scanVoice"), "coupon");
}
function expiration(lang, receipt) {
  const time = new Date(receipt.expires_at * 1000).toLocaleTimeString("en-GB", {
    timeZone: "Africa/Casablanca",
    hour12: false,
  });
  return word(lang, "until") + " " + time + " · Casablanca";
}
async function showCoupon(ctx) {
  const { p, lang, request, element } = ctx,
    key = p.coupon;
  const card = element("div", undefined, "passCoupon");
  card.id = "couponCard";
  card.setAttribute("role", "status");
  card.textContent = word(lang, "loading");
  $("options").after(card);
  try {
    const issued = await request("coupon", { merchant: key });
    if (rendered !== ctx || refused || !card.isConnected) return;
    const remain = issued.expires_at * 1000 - Date.now();
    if (!(remain > 0)) throw Error();
    const zoom = element("button", undefined, "passZoom");
    zoom.type = "button";
    zoom.onclick = () => zoomCoupon(ctx, issued);
    const qr = element("img");
    qr.src = issued.image;
    qr.alt = word(lang, "zoom");
    const details = element("span");
    details.append(
      element("strong", "−10 % · " + word(lang, key)),
      element("span", word(lang, key === "shop" ? "bags" : "drinks")),
      element("small", word(lang, "demo")),
      element("span", word(lang, "scan")),
      element("small", word(lang, "zoom")),
    );
    zoom.append(qr, details);
    const clearButton = element("button", word(lang, "decline"), "plain");
    clearButton.type = "button";
    clearButton.onclick = decline;
    card.replaceChildren(zoom, clearButton);
    if (ctx.announceCoupon() && !document.hidden && !$("modal").open)
      ctx.onCoupon(word(lang, "scanVoice"));
    expiry = setTimeout(
      () => {
        if (rendered !== ctx) return;
        if (modalNode?.id === "couponDetail") ctx.dismiss();
        card.textContent = word(lang, "missing");
      },
      Math.min(remain, 3600000),
    );
  } catch {
    if (rendered === ctx) {
      card.textContent = word(lang, "missing");
      if (ctx.announceCoupon() && !document.hidden && !$("modal").open) ctx.onCoupon();
    }
  }
}
function render(ctx) {
  clear();
  rendered = ctx;
  const { p, request, dialog, content, lang, element, say } = ctx;
  options(p);
  if (!refused && p.coupon) showCoupon(ctx);
  const route = element("button", word(lang, "guide") + " · QR", "tab");
  route.id = "routeQr";
  route.type = "button";
  $("planTab").parentElement.append(route);
  route.onclick = async () => {
    dialog("plan");
    const item = element("section", word(lang, "loading"), "passQR");
    content.append(item);
    modalNode = item;
    $("title").textContent = word(lang, "guide");
    try {
      const res = await request("route-qr", { lang });
      if (rendered !== ctx || item !== modalNode) return;
      const img = element("img");
      img.src = res.image;
      img.alt = word(lang, "guide");
      item.replaceChildren(img, element("p", word(lang, "memo")));
      say(word(lang, "memo"), "qrVoice");
    } catch {
      item.textContent = word(lang, "missing");
    }
  };
}
export const commerce = {
  clear,
  reset,
  render,
  decline,
  declined: () => refused,
  options,
  dismiss,
};

// Poste caisse de démonstration. La caméra reste locale et s'éteint à la sortie.
function cashier() {
  const key = $("deskKey"),
    code = $("deskCode"),
    redeem = $("deskRedeem"),
    feedback = $("deskStatus"),
    camera = $("deskCamera"),
    video = $("deskVideo");
  let action = 0,
    reading = false,
    verified = "",
    timer,
    deadline;
  function stop() {
    reading = false;
    clearTimeout(timer);
    clearTimeout(deadline);
    video.srcObject?.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
    video.hidden = true;
    camera.textContent = "Scanner le QR";
  }
  function resetCheck() {
    action++;
    verified = "";
    redeem.hidden = true;
    feedback.textContent = "";
    stop();
  }
  function lock() {
    resetCheck();
    key.value = code.value = "";
  }
  for (const field of [key, code]) field.oninput = resetCheck;
  $("deskClear").onclick = lock;
  window.addEventListener("pagehide", lock);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) lock();
  });
  async function validate(mode) {
    const value = code.value.trim();
    if (mode === "redeem" && (!verified || verified !== value)) return;
    resetCheck();
    if (!key.value || !value) {
      feedback.textContent = "Renseignez la clé et le code du bon.";
      return;
    }
    const epoch = action;
    feedback.textContent = "Vérification…";
    try {
      const res = await fetch("/v2/merchant/coupon/" + mode, {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        credentials: "omit",
        headers: {
          "X-Rihla": "1",
          "Content-Type": "application/json",
          Authorization: "Bearer " + key.value,
        },
        body: JSON.stringify({ code: value }),
        signal: AbortSignal.timeout(8000),
      });
      const out = await res.json();
      if (epoch !== action) return;
      if (!res.ok) {
        feedback.textContent =
          {
            ALREADY_USED: "Ce bon a déjà été utilisé.",
            UNKNOWN_OR_EXPIRED: "Code inconnu ou expiré.",
            MERCHANT_LOCKED: "Accès refusé. Vérifiez la clé du poste.",
          }[out.detail] || "Bon indisponible.";
        return;
      }
      if (out.used) {
        code.value = "";
        feedback.textContent = "Bon utilisé · " + out.label + " · Exercice";
        return;
      }
      feedback.textContent =
        out.label + " · −10 % pour la famille · " + expiration("fr", out) + " · Démo";
      verified = value;
      redeem.hidden = false;
    } catch {
      if (epoch === action)
        feedback.textContent = "Réponse indisponible. Vérifiez le bon avant de poursuivre.";
    }
  }
  $("deskForm").onsubmit = (e) => {
    e.preventDefault();
    validate("verify");
  };
  redeem.onclick = () => validate("redeem");
  camera.onclick = async () => {
    const active = reading;
    resetCheck();
    if (active) return;
    if (!key.value) {
      feedback.textContent = "Saisissez d’abord la clé du poste.";
      return;
    }
    const epoch = action;
    const failed = () => {
      if (epoch === action) {
        stop();
        feedback.textContent =
          "Lecture caméra indisponible. Utilisez un lecteur USB ou saisissez le code.";
      }
    };
    try {
      const reader = new BarcodeDetector({ formats: ["qr_code"] });
      reading = true;
      camera.textContent = "Annuler le scan";
      deadline = setTimeout(() => {
        if (epoch === action) resetCheck();
      }, 25000);
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      if (epoch !== action) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      video.srcObject = stream;
      video.hidden = false;
      await video.play();
      async function scan() {
        if (epoch !== action || !reading) return;
        try {
          const list = await reader.detect(video);
          if (epoch !== action || !reading) return;
          if (list.length === 1 && list[0].rawValue.length <= 512) {
            code.value = list[0].rawValue;
            return validate("verify");
          }
          timer = setTimeout(scan, 250);
        } catch {
          failed();
        }
      }
      scan();
    } catch {
      failed();
    }
  };
}
if ($("couponDesk")) cashier();
