import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createLessons, LESSONS } from "../apps/terminal/sign-lessons.js";
import { nearSigns, recognizeSign } from "../apps/terminal/sign-motion.js";

const memory = () => {
  const data = new Map();
  return { getItem: k => data.get(k) ?? null, setItem: (k, v) => data.set(k, v) };
};
const library = code => JSON.parse(readFileSync(new URL("../apps/terminal/vendor/signs/" + code + ".json", import.meta.url)));
// Une autre personne : cadrage, amplitude, rythme et tremblement différents.
function person(sign, seed) {
  const n = k => Math.sin(seed * 91.7 + k * 12.9898) * .5;
  const size = .72 + n(1) * .16, tall = 1 + n(2) * .16, tempo = 1 + n(3) * .5;
  const count = Math.round(sign.frames.length * tempo);
  return Array.from({ length: count }, (_, i) =>
    sign.frames[Math.round(i * (sign.frames.length - 1) / (count - 1))].filter(Boolean).map(hand => ({
      points: hand.map(([x, y], j) => ({
        x: .5 + (x - .5) * size + n(i * 7 + j) * .008, y: .1 + y * size * tall + n(i * 5 + j + 3) * .008, z: 0,
      })),
    })));
}
const complete = sign => sign.frames.flat().every(hand => !hand || hand.every(Boolean));

const store = memory();
const lessons = createLessons(store);
const lsf = library("lsf"), mosl = library("mosl");
const source = mosl.signs.find(s => s.id === "train" && complete(s)) || mosl.signs.find(complete);
const aspect = source.width / source.height;
// « Vol » n'existe pas dans le dictionnaire : trois exemples suffisent à l'ajouter.
for (const seed of [1, 2, 3]) assert.ok(lessons.add("lsf", "flight", person(source, seed), aspect));
assert.equal(lessons.count("lsf", "flight"), 3);
assert.equal(lessons.count("mosl", "flight"), 0, "une langue ne déborde pas sur l'autre");
const taught = { version: 1, signs: [...lessons.list("lsf"), ...lsf.signs] };
let found = 0;
for (let seed = 4; seed < 24; seed++) found += recognizeSign(person(source, seed), taught, aspect)?.id === "flight";
assert.ok(found >= 18, "vol appris, reconnu " + found + "/20");
// Rechargement de la page, plafond, export puis import sur une autre borne.
assert.equal(createLessons(store).count("lsf", "flight"), 3);
for (let seed = 30; seed < 40; seed++) lessons.add("lsf", "flight", person(source, seed), aspect);
assert.equal(lessons.count("lsf", "flight"), LESSONS);
const other = createLessons(memory());
assert.equal(other.import(lessons.export()), LESSONS);
assert.ok(!/image|name|nom/.test(lessons.export()), "aucune donnée personnelle");
assert.throws(() => other.import('{"version":1,"signs":[{"id":"x"}]}'));
assert.equal(other.count("lsf", "flight"), LESSONS, "un import refusé ne détruit rien");
// Main immobile, geste trop court, langue inconnue, stockage plein.
assert.equal(lessons.add("lsf", "wc", Array(20).fill(person(source, 1)[5]), aspect), false);
assert.equal(lessons.add("lsf", "wc", person(source, 1).slice(0, 4), aspect), false);
assert.equal(lessons.add("bsl", "wc", person(source, 1), aspect), false);
const full = createLessons({ getItem: () => null, setItem: () => { throw Error("quota"); } });
assert.equal(full.add("lsf", "flight", person(source, 1), aspect), false);
assert.equal(full.count("lsf", "flight"), 0);
assert.ok(lessons.clear("lsf", "flight") && lessons.count("lsf", "flight") === 0);

// Niveau intermédiaire : jamais plus de trois propositions, ordonnées, sans doublon.
let near = 0;
for (const sign of mosl.signs.filter(complete)) {
  const list = nearSigns(person(sign, 5), mosl, sign.width / sign.height);
  assert.ok(list.length <= 3 && new Set(list.map(s => s.id)).size === list.length);
  assert.ok(list.every((s, i) => s.similarity >= .6 && s.similarity <= 1 && (!i || s.similarity <= list[i - 1].similarity)));
  near += list[0]?.id === sign.id;
}
assert.ok(near >= mosl.signs.filter(complete).length - 1, "bonne demande en tête " + near);
assert.deepEqual(nearSigns([], mosl), []);
console.log("Apprentissage", found + "/20", "· propositions", near + "/" + mosl.signs.filter(complete).length);
