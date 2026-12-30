import assert from "node:assert/strict";
import test from "node:test";
import { acceptedLine, isSerious, phraseLanguage, waitingLine } from "../apps/terminal/waiting.js";

test("Phrases d'attente dans les cinq langues, sans répétition immédiate", () => {
  for (const language of ["fr", "en", "ar", "es", "ma"]) for (const slow of [false, true]) {
    let last;
    for (let i = 0; i < 12; i++) {
      const line = waitingLine(language, slow, () => 0);
      assert.notEqual(line, last);
      assert.ok(line.length <= (slow ? 40 : 24), line);
      // La demande n'est pas encore connue : aucune promesse ni enthousiasme.
      assert.doesNotMatch(line, /plaisir|pleasure|gusto|سرور|فرح|!/u);
      last = line;
    }
    assert.ok(acceptedLine(language));
  }
  assert.match(acceptedLine("fr"), /!|montre/);
});

test("La phrase suit la langue entendue", () => {
  for (const [text, expected] of [["Où sont les toilettes", "fr"], ["Where is the", "en"], ["Dónde está la farmacia", "es"],
    ["أين الحمام", "ar"], ["فين كاين الحمام", "ma"], ["RX101", "fr"]])
    assert.equal(phraseLanguage(text, "fr"), expected, text);
  assert.equal(phraseLanguage("الحمام", "ma"), "ma");
});

test("Aucune phrase légère devant une situation grave", () => {
  for (const text of ["J'ai perdu ma fille", "au secours", "I need a doctor", "ayuda por favor", "بنتي ضاعت", "on m'a volé mon sac"])
    assert.ok(isSerious(text), text);
  for (const text of ["Où sont les toilettes", "mon vol RX101", "je cherche le café", "where is my flight"])
    assert.ok(!isSerious(text), text);
});
