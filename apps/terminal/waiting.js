/** Petites phrases dites pendant que la borne comprend, à la place d'un silence.
 *  Avant de connaître la demande, elles restent neutres : « avec plaisir » serait
 *  déplacé si le passager vient de perdre son enfant ou son vol. */
// Une seconde environ : ne pas retarder une réponse déjà presque prête.
const brief = {
  fr: ["Oui, je regarde.", "D’accord, un instant.", "Très bien, voyons.", "Bien sûr, un instant.", "Hmm, je regarde."],
  en: ["Sure, one moment.", "Okay, let me see.", "Of course.", "Right, one second."],
  ar: ["نعم، لحظة.", "حسناً، سأرى.", "بالطبع، لحظة."],
  es: ["Sí, un momento.", "Claro, a ver.", "Muy bien, lo miro."],
  ma: ["واخا، نشوف.", "إييه، لحظة.", "مزيان، نشوف."],
};
const listening = {
  fr: ["Oui, je regarde ça tout de suite.", "D’accord, un petit instant.", "Très bien, je regarde pour vous.",
    "Oui, laissez-moi vérifier.", "Bien sûr, je m’en occupe.", "Je vois, un instant."],
  en: ["Sure, let me look into that.", "Okay, just a moment.", "Of course, let me check for you.",
    "Right, one second.", "Got it, let me see."],
  ar: ["نعم، سأنظر في ذلك حالاً.", "حسناً، لحظة من فضلك.", "بالطبع، دعني أتحقق لك.", "طيب، ثانية واحدة."],
  es: ["Sí, lo miro ahora mismo.", "De acuerdo, un momentito.", "Claro, déjame comprobarlo.", "Muy bien, lo miro por ti."],
  ma: ["واخا، نشوف ليك دابا.", "إييه، غير واحد اللحظة.", "مزيان، خليني نتأكد ليك.", "صافي، دابا نشوف."],
};
// Après un « oui » : la destination est connue et sans gravité.
const accepted = {
  fr: ["Avec plaisir !", "Très bien, c’est parti !", "Parfait, je vous montre.", "Avec grand plaisir !"],
  en: ["My pleasure!", "Great, here we go!", "Perfect, let me show you.", "With pleasure!"],
  ar: ["بكل سرور!", "ممتاز، هيا بنا!", "على الرحب والسعة!"],
  es: ["¡Con mucho gusto!", "¡Perfecto, vamos allá!", "¡Encantada, te lo muestro!"],
  ma: ["بكل فرح!", "مزيان، يالاه!", "على الراس والعين!"],
};

const serious = /secours|urgen|perdu|vol[ée]e?s?(?!\p{L})|malade|malaise|m[ée]decin|docteur|police|incendie|\bfeu\b|bless|douleur|help|emergency|\blost\b|doctor|\bsick\b|hurt|stolen|\bfire\b|ayuda|perdid|emergencia|m[ée]dico|enferm|robad|fuego|مساعدة|طوارئ|إسعاف|ضاع|ضيع|تلف|طبيب|مريض|شرطة|حريق|بوليس|عتقو|سرق/iu;
export const isSerious = text => serious.test(text);

/** Langue probable d'un début de transcription. `fallback` si rien ne tranche. */
export function phraseLanguage(text, fallback) {
  if (/[\u0600-\u06ff]/.test(text)) return fallback === "ma" || /فين|بغيت|ديال|واخا|كاين|شنو/.test(text) ? "ma" : "ar";
  const words = text.toLowerCase().match(/[\p{L}']+/gu) || [];
  const count = list => words.filter(word => list.has(word)).length;
  const scores = [["fr", count(fr)], ["en", count(en)], ["es", count(es)]].sort((a, b) => b[1] - a[1]);
  if (scores[0][1] > scores[1][1]) return scores[0][0];
  return ["fr", "en", "es"].includes(fallback) || !words.length ? fallback : "fr";
}
const fr = new Set("où ou est sont les la le je cherche voudrais veux une un des mon ma pour aller comment porte avec bonjour s'il vous plaît".split(" "));
const en = new Set("where is are the my i need want to a looking for how gate please hello can you find".split(" "));
const es = new Set("dónde donde está están los las el quiero busco una un mi para cómo puerta hola por favor necesito".split(" "));

const recent = [];
function pick(list, random) {
  const unused = list.filter(line => !recent.includes(line));
  const fresh = unused.length ? unused : list.filter(line => line !== recent.at(-1));
  const line = fresh[Math.floor(random() * fresh.length)];
  recent.push(line);
  if (recent.length > 3) recent.shift();
  return line;
}
export const waitingLine = (language, slow = false, random = Math.random) => {
  const lines = slow ? listening : brief;
  return pick(lines[language] || lines.fr, random);
};
export const acceptedLine = (language, random = Math.random) => pick(accepted[language] || accepted.fr, random);
