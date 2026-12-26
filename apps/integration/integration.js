import { welcomePortrait } from "/portrait.js";
import { icon } from "/icons.js";

const $ = id => document.getElementById(id);
const languages = ["fr","en","ar","es","ma"];
const copy = {
  welcome:["Où souhaitez-vous aller ?","Where would you like to go?","إلى أين تريد الذهاب؟","¿Adónde desea ir?","فين بغيتي تمشي؟"],
  test:["Intégration · Plan d’essai","Integration · Test map","اختبار · خريطة تجريبية","Integración · Mapa de prueba","تجربة · خريطة تجريبية"],
  help:["Besoin d’aide","Get help","طلب المساعدة","Pedir ayuda","بغيتي مساعدة"],
  manual:["Aucun appel n’a été envoyé. Adressez-vous au personnel sur place et indiquez cette borne.","No call has been placed. Ask a member of staff for help and show this kiosk location.","لم يتم إجراء اتصال. اطلب المساعدة من الموظفين وأشر إلى هذا الموقع.","No se ha realizado ninguna llamada. Pida ayuda al personal e indique este punto.","ما تصيفط حتى طلب. طلب المساعدة من الموظفين ووريهم هاد البلاصة."],
  close:["Fermer","Close","إغلاق","Cerrar","سد"],
  accessible:["Trajet sans escalier","Step-free route","مسار بدون درج","Ruta sin escaleras","طريق بلا دروج"],
  question:["Entrez votre destination","Enter a destination","أدخل وجهتك","Introduzca su destino","كتب فين بغيتي تمشي"],
  send:["Rechercher","Search","بحث","Buscar","قلّب"],
  select:["Sélectionnez votre départ.","Select your departure.","اختر رحلتك.","Seleccione su salida.","اختار الرحلة ديالك."],
  flights:["Départs avec guidage","Departures with directions","رحلات مع مسار متاح","Salidas con ruta disponible","الرحلات اللي عندها طريق"],
  disabled:["Pour les vols, consultez les écrans de départ.","For flights, check the departure screens.","للرحلات راجع شاشات المغادرة.","Consulte los vuelos en las pantallas de salidas.","شوف الرحلات فشاشات المغادرة."],
  flights_offline:["Guidage des vols indisponible. Vérifiez les écrans de départ.","Flight guidance unavailable. Check the departure screens.","إرشاد الرحلات غير متاح. راجع شاشات المغادرة.","Guía de vuelos no disponible. Consulte las pantallas de salidas.","التوجيه للرحلات ما متوفرش. شوف شاشات المغادرة."],
  unavailable:["Ce trajet n’est plus confirmé. Vérifiez auprès du personnel.","This route is no longer confirmed. Ask a member of staff.","المسار غير مؤكد. استفسر من الموظفين.","Ruta sin confirmar. Consulte al personal.","الطريق ما مؤكداش. سول الموظفين."],
  offline:["Connexion interrompue. Adressez-vous au personnel sur place.","Connection lost. Please ask a member of staff.","انقطع الاتصال. يرجى التواصل مع الموظفين.","Sin conexión. Consulte al personal.","تقطع الاتصال. سول الموظفين."],
  clarify:["Choisissez un service disponible ou demandez de l’aide.","Select an available service or ask for help.","اختر خدمة متاحة أو اطلب المساعدة.","Elija un servicio disponible o pida ayuda.","اختار شي خدمة متوفرة أو طلب المساعدة."],
  no_path:["Aucun trajet compatible n’est confirmé. Demandez de l’aide au personnel.","No matching route is confirmed. Please ask staff for help.","لا يوجد مسار مناسب مؤكد. اطلب مساعدة الموظفين.","No hay una ruta adecuada confirmada. Consulte al personal.","ما كاينش طريق مناسب مؤكد. سول الموظفين."],
  tight:["Temps limité. Vérifiez immédiatement avec le personnel.","Time is short. Check with staff now.","الوقت ضيق. راجع الموظفين فوراً.","Queda poco tiempo. Consulte al personal ahora.","الوقت قليل. سول الموظفين دابا."],
  back:["Autre destination","Change destination","تغيير الوجهة","Otro destino","بدّل الوجهة"],
  finish:["Terminer","Finish","إنهاء","Terminar","سالي"],
  minutes:["min","min","دقائق","min","دقايق"],
  here:["Vous êtes ici","You are here","أنت هنا","Está aquí","نتا هنا"],
  straight:["Tout droit","Straight ahead","إلى الأمام","Todo recto","نيشان"],
  right:["À droite","Turn right","إلى اليمين","A la derecha","على اليمين"],
  left:["À gauche","Turn left","إلى اليسار","A la izquierda","على اليسار"],
  turnBack:["Demi-tour","Turn around","استدر","Media vuelta","دور للور"],
  stairs:["Avec marches","Includes steps","مع درج","Con escalones","كاين الدروج"],
};
let lang = "fr", site, active, pending, expire, idle, polling, boardExpiry, pollVersion = 0;
const t = key => copy[key][languages.indexOf(lang)];
const stage = $("stage");
const avatar = welcomePortrait(stage);
function pose(name) {
  stage.dataset.pose = name;
  avatar.update();
}
function notify(key) {
  $("notice").hidden = !key;
  $("notice").textContent = key ? t(key) : "";
}
function make(tag, text = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
async function api(path, body, signal) {
  const options = {cache:"no-store", signal:signal || AbortSignal.timeout(5500)};
  if (body) Object.assign(options, {method:"POST", headers:{"Content-Type":"application/json","X-Nouria":"1"}, body:JSON.stringify(body)});
  const response = await fetch("/v2/" + path, options);
  if (!response.ok) throw Error("unavailable");
  return response.json();
}
function armIdle() {
  clearTimeout(idle);
  idle = setTimeout(() => {
    home(true);
    if (lang !== "fr") localize("fr");
  }, 60000);
}
function home(reset = false, reason) {
  pending?.abort();
  pending = null;
  clearTimeout(expire);
  active = null;
  $("send").disabled = !site;
  $("staff").close();
  $("guide").hidden = true;
  $("welcome").hidden = false;
  for (const id of ["map","steps","title","duration"]) $(id).replaceChildren();
  $("question").value = "";
  if (reset) {
    $("accessible").checked = false;
    $("board").open = false;
  }
  notify(reason);
  pose("idle");
}
function help() {
  home();
  $("staff").showModal();
}
function localize(code) {
  lang = code;
  document.documentElement.lang = code === "ma" ? "ary" : code;
  document.documentElement.dir = ["ma","ar"].includes(code) ? "rtl" : "ltr";
  for (const node of document.querySelectorAll("[data-copy]")) node.textContent = t(node.dataset.copy);
  for (const button of $("langs").children) button.setAttribute("aria-pressed", button.dataset.lang === code);
  $("question").placeholder = t("question");
  $("question").setAttribute("aria-label", t("question"));
  $("send").setAttribute("aria-label", t("send"));
  $("desk").hidden = !site;
  $("send").disabled = !site;
  if (!site) return;
  const label = key => site.points[key].names[lang];
  $("station").textContent = $("location").textContent = site.airport + " · " + site.kiosk + " · " + label(site.origin);
  $("desk").textContent = label("poi.help");
  $("services").replaceChildren(...site.services.map(service => {
    const button = make("button", label(service));
    button.dataset.service = service;
    button.append(icon(make("i"), "go"));
    button.onclick = () => guide({service});
    return button;
  }));
  if (active) render(active);
  if ($("source").dataset.key) $("source").textContent = t($("source").dataset.key);
}
function draw(route, points) {
  // Le haut du schéma correspond au regard du passager face à la borne.
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox","-10 -10 120 120");
  function add(tag, attrs) {
    const el = document.createElementNS(svg.namespaceURI,tag);
    for (const [name,value] of Object.entries(attrs)) el.setAttribute(name,value);
    svg.append(el);
    return el;
  }
  const path = route.nodes.map(key => {
    const {x,y} = points[key];
    return {north:[x,y],east:[y,100-x],south:[100-x,100-y],west:[100-y,x]}[site.facing];
  });
  for (const [stroke,width] of [["#f7e5e7",10],["#b0213d",2.5]])
    add("polyline",{points:path.join(" "),fill:"none",stroke,"stroke-width":width,"stroke-linejoin":"round","stroke-linecap":"round"});
  path.forEach(([x,y],i) => {
    const color = i ? "#b0213d" : "#006247";
    add("circle",{cx:x,cy:y,r:6,fill:color,stroke:"white","stroke-width":1});
    add("text",{x,y:y+2,fill:"white","text-anchor":"middle","font-size":6,direction:"ltr"}).textContent = i || "●";
  });
  $("map").replaceChildren(svg);
}
function render(data) {
  const {points,route,flight} = data;
  const name = key => points[key].names[lang];
  $("welcome").hidden = true;
  $("guide").hidden = false;
  $("title").textContent = (flight ? flight.code + " · " : "") + name(route.target);
  $("duration").textContent = [route.minutes + " " + t("minutes"), t(route.step_free ? "accessible" : "stairs"), flight?.local_time].filter(Boolean).join(" · ");
  $("priority").hidden = !data.tight;
  draw(route,points);
  const origin = make("li");
  origin.append(make("b","●"),make("span",t("here") + " · " + name(site.origin)));
  $("steps").replaceChildren(origin,...route.steps.map(({target,turn,step_free},i) => {
    const row = make("li");
    const detail = make("span",(i+1) + ". " + name(target));
    detail.append(make("small", t(turn === "back" ? "turnBack" : turn) + (step_free ? "" : " · " + t("stairs"))));
    const arrow = make("b",{left:"←",right:"→",straight:"↑",back:"↶"}[turn]);
    arrow.dir = "ltr";
    arrow.setAttribute("aria-hidden","true");
    row.append(arrow,detail);
    return row;
  }));
  pose(route.steps[0].turn);
}
function guardFlight(flight, elapsed) {
  clearTimeout(expire);
  const delay = flight.valid_ms - elapsed;
  if (delay <= 0) return home(false,"unavailable");
  expire = setTimeout(() => home(false,"unavailable"), delay);
}
async function guide(request) {
  home();
  const controller = pending = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5500);
  const started = performance.now();
  $("send").disabled = true;
  pose("think");
  try {
    const result = await api("guidance",{...request,lang,step_free:$("accessible").checked,kiosk:site.kiosk,revision:site.revision},controller.signal);
    if (pending !== controller) return;
    if (result.decision === "reload") return location.reload();
    if (result.decision === "staff") return help();
    if (result.decision === "reply") {
      home();
      $("notice").textContent = result.message;
      $("notice").hidden = false;
      return;
    }
    if (result.decision === "select") {
      home(false,"select");
      await poll();
      if (active || pending || $("staff").open) return;
      const matching = [...$("flights").children].find(button => result.codes.includes(button.dataset.code));
      if (!matching) return notify("unavailable");
      $("board").open = true;
      matching.focus();
      return;
    }
    if (result.decision !== "guide") return home(false,result.decision);
    active = result;
    render(result);
    $("title").focus();
    if (result.flight) {
      guardFlight(result.flight, performance.now()-started);
      poll();
    }
  } catch {
    if (pending === controller) home(false,"offline");
  } finally {
    clearTimeout(timeout);
    if (pending === controller) {
      pending = null;
      $("send").disabled = false;
    }
  }
}
function setBoard(departures, message) {
  $("board").hidden = !departures.length;
  $("source").textContent = message ? t(message) : "";
  $("source").dataset.key = message || "";
  $("source").classList.toggle("warning", message === "flights_offline");
  const signature = JSON.stringify(departures.map(({valid_ms,...departure}) => departure));
  if ($("flights").dataset.signature === signature) return;
  $("flights").dataset.signature = signature;
  $("flights").replaceChildren(...departures.map(f => {
    const button = make("button", f.code + " · " + f.city + " · " + f.local_time);
    button.dir = "auto";
    button.dataset.code = f.code;
    button.onclick = () => guide({flight_id:f.id});
    return button;
  }));
}
async function poll() {
  clearTimeout(polling);
  const version = ++pollVersion;
  const started = performance.now();
  try {
    const board = await api("departures");
    if (version !== pollVersion) return;
    const elapsed = performance.now()-started;
    if (board.revision !== site.revision || board.kiosk !== site.kiosk) return location.reload();
    const flights = board.departures.filter(f => f.valid_ms > elapsed);
    clearTimeout(boardExpiry);
    setBoard(flights, flights.length ? null : board.source === "fids" ? "disabled" : "flights_offline");
    if (flights.length) boardExpiry = setTimeout(() => {
      setBoard([],"disabled");
      poll();
    },Math.min(...flights.map(f => f.valid_ms))-elapsed);
    const f = active?.flight;
    if (f) {
      const same = flights.find(item => ["id","code","gate_id","boarding_at","city"].every(k => item[k] === f[k]));
      if (!same) home(false,"unavailable");
      else guardFlight(same,elapsed);
    }
  } catch {
    if (version !== pollVersion) return;
    setBoard([],"flights_offline");
    if (active?.flight) home(false,"flights_offline");
  } finally {
    if (version === pollVersion) polling = setTimeout(poll,5000);
  }
}
async function start() {
  try {
    site = await api("status");
    notify();
    localize(lang);
    if (site.flights) poll();
    else setBoard([],"disabled");
  } catch {
    notify("offline");
    setTimeout(start,5000);
  }
}
for (const el of document.querySelectorAll("[data-icon]")) icon(el,el.dataset.icon);
for (const button of $("langs").children) button.onclick = () => {
  if (pending) home();
  notify();
  localize(button.dataset.lang);
};
$("help").onclick = help;
$("close").onclick = () => $("staff").close();
$("desk").onclick = () => guide({service:"poi.help"});
$("back").onclick = () => home();
$("finish").onclick = () => home(true);
$("search").onsubmit = event => {
  event.preventDefault();
  const text = $("question").value.trim();
  if (site && text) guide({text});
};
for (const type of ["pointerdown","keydown","input"]) document.addEventListener(type,armIdle);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    home(true);
    localize("fr");
  }
  else if (site?.flights) poll();
});
window.addEventListener("offline", () => {
  ++pollVersion;
  if (active?.flight || pending) home(false,"offline");
  if (site?.flights) setBoard([],"flights_offline");
});
window.addEventListener("online", () => { if (site?.flights) poll(); });
localize(lang);
start();
