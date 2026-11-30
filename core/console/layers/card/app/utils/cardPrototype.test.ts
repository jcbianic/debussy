import { test } from "node:test";
import assert from "node:assert/strict";
import { cardPrototypeMessage, cardPrototypeProposal } from "./cardPrototype.ts";
import type { CardGroup } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a prototype says a choice (with a note, or not) or a note, and nothing else: what is not one is none", () => {
  const choice = { type: "choice", artifact: 12, question: "tri", option: "a" };
  assert.deepEqual(cardPrototypeMessage(choice), choice);
  assert.deepEqual(cardPrototypeMessage({ ...choice, note: "Plutôt celle-ci" }), { ...choice, note: "Plutôt celle-ci" });
  assert.deepEqual(cardPrototypeMessage({ type: "note", text: "Trop dense" }), { type: "note", text: "Trop dense" });
  const none = [
    null, "choice", 3, [], {}, { type: "other" }, { type: "note" }, { type: "note", text: "  " }, { type: "note", text: 3 }, { type: "note", text: "x", extra: 1 },
    { ...choice, extra: 1 }, { ...choice, artifact: "12" }, { ...choice, artifact: 0 }, { ...choice, artifact: 1.5 }, { ...choice, question: "" }, { ...choice, option: 7 },
    { ...choice, note: 4 }, { ...choice, option: "x".repeat(201) }, { ...choice, note: "x".repeat(4001) }, { type: "note", text: "x".repeat(4001) },
  ];
  for (const m of none) assert.equal(cardPrototypeMessage(m), null, JSON.stringify(m)?.slice(0, 60));
});

test("a proposal of a prototype is said with the questionnaire's own words, by the ids when it is not found, and a note as a note", () => {
  const shelf = { versions: [{ deposits: [{ id: 12, questions: [{ id: "tri", text: "Quel tri ?", options: [{ id: "a", label: "Activité" }, { id: "c", label: "Création" }] }] }] }] };
  const groups = [{ label: "Cadrage", types: [shelf] }] as unknown as CardGroup[];
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "c" }, groups, FR_TONGUE), "Le prototype propose : réponse « Création » à « Quel tri ? »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "a", note: "Plus clair" }, groups, FR_TONGUE), "Le prototype propose : réponse « Activité » à « Quel tri ? », avec la note « Plus clair »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 99, question: "tri", option: "c" }, groups, FR_TONGUE), "Le prototype propose : réponse « c » à « tri »");
  assert.equal(cardPrototypeProposal({ type: "note", text: "Trop dense" }, groups, FR_TONGUE), "Le prototype propose d'écrire cette note au journal : « Trop dense »");
});
