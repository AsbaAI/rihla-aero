// Contrôle volontaire du transcript (?voiceTest=1) : la personne lit des
// phrases connues, l'écran compare avec le texte reçu. Rien n'est enregistré
// ni envoyé ailleurs : le résultat reste dans la page, jusqu'à la copie.
const phrases = {
  fr: ["Où sont les toilettes ?", "Je cherche la porte A03", "Vol RX101", "La salle de prière", "Pharmacie",
    "Je voudrais un café", "J'ai perdu ma valise", "Est-ce que mon vol est en retard ?",
    "Finalement non, je préfère un restaurant", "Où est la gare ?", "Oui", "Je veux un taxi pour Casablanca"],
  en: ["Where are the toilets?", "I am looking for gate A03", "Flight RX101", "Prayer room", "Pharmacy",
    "I would like a coffee", "I lost my suitcase", "Is my flight delayed?", "Where is the train station?", "Yes"],
  es: ["¿Dónde están los baños?", "Busco la puerta A03", "Vuelo RX101", "La farmacia", "Quiero un café",
    "He perdido mi maleta", "¿Mi vuelo tiene retraso?", "¿Dónde está la estación de tren?", "Sí"],
  ar: ["أين الحمام؟", "أبحث عن الصيدلية", "أين قاعة الصلاة؟", "أريد قهوة", "ضاعت حقيبتي",
    "هل رحلتي متأخرة؟", "أين محطة القطار؟", "نعم"],
  ma: ["فين الطواليط؟", "بغيت نمشي للفرماسيان", "فين نصلي؟", "بغيت قهوة", "تلفات ليا الفاليز",
    "واش الطيارة ديالي معطلة؟", "فين لاگار؟", "واخا"],
};

// Les accents, la ponctuation et l'écriture des nombres ne sont pas des erreurs.
export function comparable(text) {
  return text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/[أإآ]/gu, "ا").replace(/ى/gu, "ي")
    .replace(/ة/gu, "ه").replace(/[^\p{L}\p{N}]+/gu, "").replace(/(\p{L})0+(?=\d)/gu, "$1");
}
export function closeness(expected, heard) {
  const a = [...comparable(expected)], b = [...comparable(heard)];
  let row = b.map((_, i) => i + 1);
  a.forEach((x, i) => {
    let corner = i, left = i + 1;
    row = b.map((y, j) => {
      const value = Math.min(row[j] + 1, left + 1, corner + (x === y ? 0 : 1));
      corner = row[j];
      return left = value;
    });
  });
  return Math.max(0, 1 - (b.length ? row.at(-1) : a.length) / Math.max(1, a.length));
}

export function voiceCheck(anchor, language) {
  const view = document.createElement("section");
  view.id = "voiceCheck";
  view.lang = "fr";
  view.dir = "ltr";
  const title = document.createElement("strong"), line = document.createElement("p"), last = document.createElement("p");
  const skip = document.createElement("button"), copy = document.createElement("button");
  skip.type = copy.type = "button";
  skip.textContent = "Passer";
  copy.textContent = "Copier le résultat";
  last.setAttribute("role", "status");
  view.append(title, line, last, skip, copy);
  anchor.before(view);
  let lang, list, results;
  function report() {
    const exact = results.filter(r => r.score >= .95).length;
    const mean = Math.round(100 * results.reduce((sum, r) => sum + r.score, 0) / Math.max(1, results.length));
    return `${exact}/${results.length} phrases exactes · ressemblance ${mean} %`;
  }
  function draw() {
    const done = results.length >= list.length;
    title.textContent = done ? "Résultat : " + report() : `Lisez à voix haute (${results.length + 1}/${list.length})`;
    // À la fin, montrer les écarts : une simple capture d'écran suffit alors.
    line.textContent = done ? results.filter(r => r.score < .95)
      .map(r => r.expected + " → " + (r.heard || "rien")).join("\n") : "« " + list[results.length] + " »";
    view.toggleAttribute("data-done", done);
    line.dir = "auto";
    skip.textContent = done ? "Recommencer" : "Passer";
    copy.hidden = !results.length;
  }
  function restart() {
    lang = Object.hasOwn(phrases, language()) ? language() : "fr";
    list = phrases[lang];
    results = [];
    last.textContent = "";
    draw();
  }
  function add(heard) {
    const expected = list[results.length], score = closeness(expected, heard);
    results.push({ expected, heard, score });
    last.textContent = (score >= .95 ? "✓ " : score >= .7 ? "≈ " : "✗ ") + "Entendu : " + (heard || "rien");
    if (results.length >= list.length) last.textContent = "";
    draw();
  }
  skip.onclick = () => results.length >= list.length ? restart() : add("");
  copy.onclick = () => navigator.clipboard?.writeText(["Test du transcript · " + lang + " · " + report(),
    ...results.map(r => `${Math.round(r.score * 100)} % · ${r.expected} → ${r.heard || "rien"}`)].join("\n"))
    .then(() => { copy.textContent = "Copié"; }, () => {});
  restart();
  // Vrai tant que le test tourne : la phrase ne déclenche alors aucune action.
  return heard => {
    if (language() !== lang && !results.length) restart();
    if (results.length >= list.length) return false;
    add(heard.trim());
    return true;
  };
}
