import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { BRANCHING, QUESTIONS } from "../../../test/fixtures.ts";
import Questionnaire from "./Questionnaire.vue";

const props = { shelf: QUESTIONS, busy: false, failure: "" };
const tick = () => new Promise((r) => setTimeout(r, 0));
const click = async (el: Element | null) => { (el as HTMLElement).click(); await tick(); };
const type = async (el: Element | null, text: string) => { const t = el as HTMLTextAreaElement; t.value = text; t.dispatchEvent(new Event("input")); await tick(); };

test("the questions come one by one with their progress, the recommended option and the answer already given", async () => {
  const { find } = await mount(Questionnaire, props);
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  assert.equal(find("[data-test=card-question-tri]"), null);
  const mobile = find("[data-test=card-question-mobile]")!;
  assert.match(mobile.textContent!, /Garder la colonne \?Elle prend 30 %\./);
  assert.equal(find("[data-test=card-answer-mobile-keep]")!.textContent, "La garder (conseillée)");
  assert.match(mobile.textContent!, /Conseillée : Elle sert à trier\./);
  assert.equal(mobile.getAttribute("data-open"), null);   // answered already: the draft starts from it
  assert.equal((find("[data-test=card-answer-note-mobile]") as HTMLTextAreaElement).value, "Trop large.");
  assert.equal((find("[data-test=card-prev]") as HTMLButtonElement).disabled, true);
  await click(find("[data-test=card-next]"));   // « Suivant » stays, to read again
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 2");
  assert.equal(find("[data-test=card-question-tri]")!.getAttribute("data-open"), "true");
  await click(find("[data-test=card-prev]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
});

test("nothing is sent while the Director composes; the recap sends every answer at once, once all the questions have one", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 2");   // one click moves on
  await type(find("[data-test=card-answer-note-tri]"), " Comme partout. ");
  await click(find("[data-test=card-answer-tri-a]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");   // the last one opens the recap, sends nothing
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Activité \(Comme partout\.\)/);
  assert.equal(emitted.answer, undefined);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [
    { artifact: 12, question: "mobile", option: "keep", note: "Trop large." },
    { artifact: 12, question: "tri", option: "a", note: "Comme partout." },
  ] }]]);   // no closing word: none is sent
});

test("the recap sends the closing word with the answers, trimmed", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await type(find("[data-test=card-closing]"), "  Merci, on part là-dessus. ");
  await click(find("[data-test=card-send]"));
  const sent = emitted.answer![0]![0] as { answers: unknown[]; closing?: string };
  assert.equal(sent.closing, "Merci, on part là-dessus.");
  assert.equal(sent.answers.length, 2);
});

test("from the recap, « Modifier » leads to the question, and a new choice leads back to the recap", async () => {
  const { find } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-recap-mobile] button"));   // « Modifier »
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  await click(find("[data-test=card-answer-mobile-drop]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /La retirer/);
});

test("« Autre… » is an answer on its own: its text, no option; « Valider » moves on once there is a text", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, true);   // « tri » has no answer
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Sans réponse/);
  await click(find("[data-test=card-recap-tri] button"));   // « Modifier »
  assert.equal(find("[data-test=card-answer-validate-tri]"), null);   // no « Autre… » yet
  await click(find("[data-test=card-answer-other-tri]"));
  assert.equal((find("[data-test=card-answer-validate-tri]") as HTMLButtonElement).disabled, true);   // no text: no answer
  await type(find("[data-test=card-answer-note-tri]"), "Ni l'un ni l'autre.");
  await click(find("[data-test=card-answer-validate-tri]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  await click(find("[data-test=card-send]"));
  assert.deepEqual(((emitted.answer![0]![0] as { answers: unknown[] }).answers).at(-1), { artifact: 12, question: "tri", option: "", note: "Ni l'un ni l'autre." });
});

test("a text typed with no option chosen chooses « Autre… »; after an option, it stays that option's note", async () => {
  const { find } = await mount(Questionnaire, props);
  await click(find("[data-test=card-next]"));
  await type(find("[data-test=card-answer-note-tri]"), "Autre chose");
  assert.ok(find("[data-test=card-answer-validate-tri]"));
  await click(find("[data-test=card-prev]"));
  assert.equal(find("[data-test=card-answer-validate-mobile]"), null);   // « mobile » has its option « drop »: its text is a note
  await type(find("[data-test=card-answer-note-mobile]"), "Encore plus large.");
  assert.equal(find("[data-test=card-answer-validate-mobile]"), null);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /La retirer \(Encore plus large\.\)/);
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Autre « Autre chose »/);
});

test("an older deposit stays below, read only, and a refusal is shown", async () => {
  const older = QUESTIONS.versions[0]!;
  const shelf = { ...QUESTIONS, versions: [older, { ...older, n: 2, deposits: [{ ...older.deposits[0]!, id: 20, questions: [{ ...older.deposits[0]!.questions[1]!, id: "x", text: "Et ensuite ?" }] }] }] };
  const { find } = await mount(Questionnaire, { ...props, shelf, failure: "pas de question" });
  assert.match(find("[data-test=card-question-x]")!.textContent!, /Et ensuite \?/);
  assert.match(find("[data-test=card-past-12]")!.textContent!, /Garder la colonne \?.*director a répondu : La retirer.*Trop large\./);
  assert.match(find("[data-test=card-questionnaire]")!.textContent!, /pas de question$/);
});

test("a questionnaire with no question deposited says so", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: { ...QUESTIONS, count: 0, versions: [] } });
  assert.match(find("[data-test=card-questionnaire]")!.textContent!, /Aucune question n'est posée\./);
});

test("a question that follows an option shows when the draft chose it, and the click moves on to it", async () => {
  const { find, emitted } = await mount(Questionnaire, { ...props, shelf: BRANCHING });
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");   // « pourquoi » is not asked yet
  await click(find("[data-test=card-answer-mobile-drop]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 3");   // the click opened « pourquoi » and went to it
  assert.ok(find("[data-test=card-question-pourquoi]"));
  await click(find("[data-test=card-answer-pourquoi-wide]"));
  await click(find("[data-test=card-answer-tri-a]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  await click(find("[data-test=card-recap-mobile] button"));
  await click(find("[data-test=card-answer-mobile-keep]"));   // the branch closes: « pourquoi » leaves the draft
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  assert.equal(find("[data-test=card-recap-pourquoi]"), null);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [
    { artifact: 30, question: "mobile", option: "keep", note: "" },
    { artifact: 30, question: "tri", option: "a", note: "" },
  ] }]]);
});

test("a free answer to the question it follows does not ask it", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: BRANCHING });
  await click(find("[data-test=card-answer-other-mobile]"));
  await type(find("[data-test=card-answer-note-mobile]"), "Ça dépend.");
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
});
