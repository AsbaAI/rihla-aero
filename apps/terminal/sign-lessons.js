// Exemples enseignés sur cette borne par l'équipe. Seules les coordonnées des
// mains sont gardées, dans ce navigateur : ni image, ni nom, ni envoi.
import { usableSign } from "./sign-motion.js";

const KEY = "rihla-signs-v1";
export const LESSONS = 5;
const words = /^[a-z]{2,16}$/, codes = ["mosl", "lsf", "asl"];
const round = n => Math.round(n * 10000) / 10000;

function valid(sign) {
  return !!sign && codes.includes(sign.language) && words.test(sign.id) &&
    Number.isFinite(sign.width) && sign.width > 0 && sign.height === 480 &&
    Array.isArray(sign.frames) && sign.frames.length <= 90 && usableSign(sign);
}

export function createLessons(storage) {
  let signs = [];
  try {
    const data = JSON.parse((storage ??= localStorage).getItem(KEY));
    if (data?.version === 1 && Array.isArray(data.signs)) signs = data.signs.filter(valid).slice(0, 100);
  } catch { /* Stockage refusé ou illisible : la borne garde ses signes d'origine. */ }
  function save() {
    try {
      storage.setItem(KEY, JSON.stringify({ version: 1, signs }));
      return true;
    } catch {
      return false;
    }
  }
  const of = (language, id) => signs.filter(s => s.language === language && (!id || s.id === id));
  return {
    list: of,
    count: (language, id) => of(language, id).length,
    // Une image sur deux suffit au comparateur et tient dans le stockage.
    add(language, id, frames, aspect) {
      const step = Math.max(1, Math.ceil(frames.length / 60));
      const sign = {
        language, id, width: Math.round(480 * aspect), height: 480,
        frames: frames.filter((_, i) => i % step === 0).map(hands => hands.slice(0, 2).map(h =>
          h.points.map(p => [round(p.x), round(p.y)]))),
      };
      if (!valid(sign)) return false;
      const previous = signs;
      const same = of(language, id);
      signs = [...signs.filter(s => same.length < LESSONS || s !== same[0]), sign].slice(-100);
      if (save()) return true;
      signs = previous;
      return false;
    },
    clear(language, id) {
      signs = signs.filter(s => s.language !== language || s.id !== id);
      return save();
    },
    export: () => JSON.stringify({ version: 1, signs }),
    import(text) {
      const data = JSON.parse(text);
      if (data?.version !== 1 || !Array.isArray(data.signs) || !data.signs.every(valid)) throw Error("SIGNS");
      signs = data.signs.slice(0, 100);
      if (!save()) throw Error("STORAGE");
      return signs.length;
    },
  };
}
