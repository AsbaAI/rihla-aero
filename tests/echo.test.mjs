import assert from "node:assert/strict";
import { isEcho } from "../apps/terminal/conversation.js";

const said = "Bonjour et bienvenue ! Dites-moi ce que vous cherchez.";
// La borne s'entend elle-même, en entier ou coupée.
assert.ok(isEcho("Bonjour et bienvenue", said));
assert.ok(isEcho("bonjour et bienvenue dites moi", said));
// Une vraie demande, ou la reprise d'un nom de lieu, n'est jamais un écho.
assert.ok(!isEcho("Où sont les toilettes ?", said));
assert.ok(!isEcho("les toilettes", "Les toilettes ?"));
assert.ok(!isEcho("oui", "Oui, bien sûr"));
assert.ok(!isEcho("Non, plutôt la pharmacie", "Les toilettes ?"));
assert.ok(!isEcho("Bonjour et bienvenue", ""));
