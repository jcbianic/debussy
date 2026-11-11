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
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 2");
  assert.equal(find("[data-test=card-question-tri]")!.getAttribute("data-open"), "true");
  await click(find("[data-test=card-prev]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
});

test("nothing is sent while the Director composes; the recap sends every answer at once, once all the questions have one", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await type(find("[data-test=card-answer-note-tri]"), " Comme partout. ");
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Activité \(Comme partout\.\)/);
  assert.equal(emitted.answer, undefined);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[[
    { artifact: 12, question: "mobile", option: "keep", note: "Trop large." },
    { artifact: 12, question: "tri", option: "a", note: "Comme partout." },
  ]]]);
});

test("« Autre… » is an answer on its own: its text, no option; the send waits for it", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, true);   // « tri » has no answer
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Sans réponse/);
  await click(find("[data-test=card-recap-tri] button"));   // « Modifier »
  await click(find("[data-test=card-answer-other-tri]"));
  await click(find("[data-test=card-next]"));
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, true);   // « Autre… » with no text is no answer
  await click(find("[data-test=card-recap-tri] button"));
  await type(find("[data-test=card-answer-note-tri]"), "Ni l'un ni l'autre.");
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-send]"));
  assert.deepEqual((emitted.answer![0]![0] as unknown[]).at(-1), { artifact: 12, question: "tri", option: "", note: "Ni l'un ni l'autre." });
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

test("a question that follows an option shows when the draft chose it, and the progress counts the questions asked", async () => {
  const { find, emitted } = await mount(Questionnaire, { ...props, shelf: BRANCHING });
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");   // « pourquoi » is not asked yet
  await click(find("[data-test=card-answer-mobile-drop]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 3");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 3");
  assert.ok(find("[data-test=card-question-pourquoi]"));
  await click(find("[data-test=card-answer-pourquoi-wide]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-answer-mobile-keep]"));   // the branch closes: « pourquoi » leaves the draft
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  await click(find("[data-test=card-next]"));
  assert.ok(find("[data-test=card-question-tri]"));
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-recap-pourquoi]"), null);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[[
    { artifact: 30, question: "mobile", option: "keep", note: "" },
    { artifact: 30, question: "tri", option: "a", note: "" },
  ]]]);
});

test("a free answer to the question it follows does not ask it", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: BRANCHING });
  await click(find("[data-test=card-answer-other-mobile]"));
  await type(find("[data-test=card-answer-note-mobile]"), "Ça dépend.");
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
});
