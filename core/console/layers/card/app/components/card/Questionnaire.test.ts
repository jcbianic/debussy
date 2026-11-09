import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { QUESTIONS } from "../../../test/fixtures.ts";
import Questionnaire from "./Questionnaire.vue";

test("a questionnaire draws its questions, the recommended option, the last answer and its note; an open one is marked", async () => {
  const { find } = await mount(Questionnaire, { shelf: QUESTIONS, busy: false, failure: "" });
  const mobile = find("[data-test=card-question-mobile]")!;
  assert.match(mobile.textContent!, /Garder la colonne \?Elle prend 30 %\.director a répondu : La retirer/);
  assert.equal(mobile.querySelector("blockquote")!.textContent, "Trop large.");
  assert.equal(find("[data-test=card-answer-mobile-keep]")!.textContent, "La garder (conseillée)");
  assert.match(mobile.textContent!, /Conseillée : Elle sert à trier\./);
  assert.equal(mobile.getAttribute("data-open"), null);
  assert.equal(find("[data-test=card-question-tri]")!.getAttribute("data-open"), "true");
});

test("the Director answers with an option and a note, or with the note alone", async () => {
  const { find, findAll, emitted } = await mount(Questionnaire, { shelf: QUESTIONS, busy: false, failure: "" });
  const note = find("[data-test=card-answer-note-tri]") as HTMLTextAreaElement;
  note.value = " Comme partout. ";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  (find("[data-test=card-answer-tri-a]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.answer?.at(-1), [{ artifact: 12, question: "tri", option: "a", note: "Comme partout." }]);
  note.value = "Ni l'un ni l'autre.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  const alone = findAll("[data-test=card-question-tri] button").find((b) => b.textContent === "La note seule") as HTMLButtonElement;
  alone.click();
  assert.deepEqual(emitted.answer?.at(-1), [{ artifact: 12, question: "tri", option: "", note: "Ni l'un ni l'autre." }]);
});

test("a questionnaire with no question deposited says so, and a refusal is shown", async () => {
  const { find } = await mount(Questionnaire, { shelf: { ...QUESTIONS, count: 0, versions: [] }, busy: false, failure: "pas de question" });
  assert.match(find("[data-test=card-questionnaire]")!.textContent!, /Aucune question n'est posée\..*pas de question/);
});
