import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { BRANCHING, BRANCHING_DONE, QUESTIONS, QUESTIONS_DONE, QUESTIONS_WIDE } from "../../../test/fixtures.ts";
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
  assert.match(find("label:has([data-test=card-answer-mobile-keep])")!.textContent!, /La garder\s*Conseillée\s*Elle sert à trier\./);
  assert.equal(mobile.getAttribute("data-open"), null);   // answered already: the draft starts from it
  assert.equal((find("[data-test=card-answer-note-mobile-drop]") as HTMLTextAreaElement).value, "Trop large.");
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
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 2");   // « Suivant » moves on
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-answer-addnote-tri-a]"));
  await type(find("[data-test=card-answer-note-tri-a]"), " Comme partout. ");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");   // the last one opens the recap, sends nothing
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Activité \(Comme partout\.\)/);
  assert.equal(emitted.answer, undefined);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [
    { artifact: 12, question: "mobile", option: "keep", note: "" },   // « Trop large. » was written at « La retirer »
    { artifact: 12, question: "tri", option: "a", note: "Comme partout." },
  ] }]]);   // no closing word: none is sent
});

test("the recap sends the closing word with the answers, trimmed", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await type(find("[data-test=card-closing]"), "  Merci, on part là-dessus. ");
  await click(find("[data-test=card-send]"));
  const sent = emitted.answer![0]![0] as { answers: unknown[]; closing?: string };
  assert.equal(sent.closing, "Merci, on part là-dessus.");
  assert.equal(sent.answers.length, 2);
});

test("from the recap, « Modifier » leads to the question, and a new choice leads back to the recap", async () => {
  const { find } = await mount(Questionnaire, props);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-recap-mobile] button"));   // « Modifier »
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  await click(find("[data-test=card-answer-mobile-drop]"));
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /La retirer/);
});

test("« Autre… » is an answer on its own: its text, no option; the footer's button, named for where it leads, moves on", async () => {
  const { find, emitted } = await mount(Questionnaire, props);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, true);   // « tri » has no answer
  assert.match(find("[data-test=card-recap-tri]")!.textContent!, /Sans réponse/);
  await click(find("[data-test=card-recap-tri] button"));   // « Modifier »
  await click(find("[data-test=card-answer-other-tri]"));
  assert.equal(find("[data-test=card-answer-validate-tri]"), null);   // one button only: the footer's
  assert.equal(find("[data-test=card-next]")!.textContent, "Récapitulatif");   // reached from the recap: it leads back to it
  await type(find("[data-test=card-answer-free-tri]"), "Ni l'un ni l'autre.");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  await click(find("[data-test=card-send]"));
  assert.deepEqual(((emitted.answer![0]![0] as { answers: unknown[] }).answers).at(-1), { artifact: 12, question: "tri", option: "", note: "Ni l'un ni l'autre." });
});

test("« Autre… » has its own text and an option its own note: the recap says each", async () => {
  const { find } = await mount(Questionnaire, props);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-other-tri]"));
  await type(find("[data-test=card-answer-free-tri]"), "Autre chose");
  assert.equal(find("[data-test=card-answer-validate-tri]"), null);
  await click(find("[data-test=card-prev]"));
  await type(find("[data-test=card-answer-note-mobile-drop]"), "Encore plus large.");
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
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 3");   // the click opened « pourquoi » and went to it
  assert.ok(find("[data-test=card-question-pourquoi]"));
  await click(find("[data-test=card-answer-pourquoi-wide]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Récapitulatif");
  await click(find("[data-test=card-recap-mobile] button"));
  await click(find("[data-test=card-answer-mobile-keep]"));   // the branch closes: « pourquoi » leaves the draft
  await click(find("[data-test=card-next]"));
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
  await type(find("[data-test=card-answer-free-mobile]"), "Ça dépend.");
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
});

const done = { ...props, shelf: QUESTIONS_DONE };

test("a questionnaire with every question answered is read only: its banner, each answer, and a way to edit", async () => {
  const { find } = await mount(Questionnaire, done);
  assert.match(find("[data-test=card-done]")!.textContent!, /Questionnaire terminé/);
  assert.match(find("[data-test=card-answered-mobile]")!.textContent!, /Garder la colonne \?.*director a répondu : La retirer.*Trop large\./);
  assert.match(find("[data-test=card-answered-tri]")!.textContent!, /Quel tri \?.*Autre : « Par priorité\. »/);
  assert.ok(find("[data-test=card-edit]"));
});

test("a finished questionnaire offers no send, no step, no field and no option", async () => {
  const { find, emitted } = await mount(Questionnaire, done);
  for (const t of ["card-send", "card-next", "card-prev", "card-progress"]) assert.equal(find(`[data-test=${t}]`), null, t);
  assert.equal(find("textarea"), null);
  assert.equal(find("[data-test=card-answer-mobile-keep]"), null);
  assert.equal(emitted.answer, undefined);
});

test("« Modifier mes réponses » reopens the steps from the answers given; the send exists only from there", async () => {
  const { find, emitted } = await mount(Questionnaire, done);
  await click(find("[data-test=card-edit]"));
  assert.equal(find("[data-test=card-edit]"), null);
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  assert.equal((find("[data-test=card-answer-note-mobile-drop]") as HTMLTextAreaElement).value, "Trop large.");
  await click(find("[data-test=card-answer-mobile-keep]"));   // a choice stays on the question
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 2 / 2");
  await click(find("[data-test=card-next]"));
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, false);
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [
    { artifact: 12, question: "mobile", option: "keep", note: "" },   // « Trop large. » was written at « La retirer »
    { artifact: 12, question: "tri", option: "", note: "Par priorité." },
  ] }]]);
});

test("cancelling goes back to the read only answers and drops the draft", async () => {
  const { find } = await mount(Questionnaire, done);
  await click(find("[data-test=card-edit]"));
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-cancel]"));
  assert.ok(find("[data-test=card-done]"));
  assert.match(find("[data-test=card-answered-mobile]")!.textContent!, /La retirer/);
  await click(find("[data-test=card-edit]"));
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /La retirer/);
});

test("once the card is read again with other answers it is read only; a refusal keeps the editing", async () => {
  const { find, set } = await mount(Questionnaire, done);
  await click(find("[data-test=card-edit]"));
  await set({ failure: "refusé" });
  assert.ok(find("[data-test=card-progress]"));
  assert.match(find("[data-test=card-questionnaire]")!.textContent!, /refusé/);
  const first = QUESTIONS_DONE.versions[0]!.deposits[0]!;
  const changed = { ...QUESTIONS_DONE, versions: [{ ...QUESTIONS_DONE.versions[0]!, deposits: [{ ...first, questions: [{ ...first.questions[0]!, answer: { ...first.questions[0]!.answer!, option: "keep", label: "La garder" } }, first.questions[1]!] }] }] };
  await set({ failure: "", shelf: changed });
  assert.ok(find("[data-test=card-done]"));
  assert.match(find("[data-test=card-answered-mobile]")!.textContent!, /La garder/);
  assert.equal(find("[data-test=card-progress]"), null);
});

test("a new deposit while editing puts the read only view back", async () => {
  const { find, set } = await mount(Questionnaire, done);
  await click(find("[data-test=card-edit]"));
  const older = QUESTIONS_DONE.versions[0]!;
  await set({ shelf: { ...QUESTIONS_DONE, versions: [older, { ...older, n: 2, deposits: [{ ...older.deposits[0]!, id: 40 }] }] } });
  assert.ok(find("[data-test=card-done]"));
  assert.equal(find("[data-test=card-progress]"), null);
});

test("a question not asked is absent from a finished questionnaire", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: BRANCHING_DONE });
  assert.ok(find("[data-test=card-done]"));
  assert.ok(find("[data-test=card-answered-mobile]"));
  assert.equal(find("[data-test=card-answered-pourquoi]"), null);
});

test("a partial questionnaire has no « Modifier mes réponses »", async () => {
  const { find } = await mount(Questionnaire, props);
  assert.equal(find("[data-test=card-edit]"), null);
  assert.equal(find("[data-test=card-done]"), null);
});

test("draft comes from props: a page that is given the drafts shows them, and a question with none starts from its answer", async () => {
  const first = await mount(Questionnaire, props);
  await click(first.find("[data-test=card-answer-mobile-keep]"));
  await click(first.find("[data-test=card-answer-addnote-mobile-keep]"));
  await type(first.find("[data-test=card-answer-note-mobile-keep]"), "Plus étroite.");
  await click(first.find("[data-test=card-next]"));
  const drafts = first.emitted["update:drafts"]!.at(-1)![0] as Record<string, Record<string, unknown>>;
  assert.deepEqual(drafts, { 12: { mobile: { option: "keep", other: false, free: "", notes: { drop: "Trop large.", keep: "Plus étroite." } } } });
  const again = await mount(Questionnaire, { ...props, drafts });
  assert.equal((again.find("[data-test=card-answer-note-mobile-keep]") as HTMLTextAreaElement).value, "Plus étroite.");
  await click(again.find("[data-test=card-next]"));
  assert.equal(again.find("[data-test=card-question-tri]")!.getAttribute("data-open"), "true");   // « tri » has no draft and no answer
  await click(again.find("[data-test=card-next]"));
  assert.match(again.find("[data-test=card-recap-mobile]")!.textContent!, /La garder \(Plus étroite\.\)/);
  assert.equal(again.find("[data-test=card-recap-tri]")!.getAttribute("data-open"), "true");
  const other = await mount(Questionnaire, { ...props, drafts: { 99: drafts[12]! } });   // the drafts of another deposit are not this one's
  assert.equal((other.find("[data-test=card-answer-note-mobile-drop]") as HTMLTextAreaElement).value, "Trop large.");
});

test("reopening a finished questionnaire drops its drafts, to start again from the answers", async () => {
  const drafts = { 12: { mobile: { option: "keep", other: false, free: "", notes: { "keep": "Brouillon" } } } };
  const { find, emitted } = await mount(Questionnaire, { ...props, shelf: QUESTIONS_DONE, drafts });
  await click(find("[data-test=card-edit]"));
  assert.deepEqual(emitted["update:drafts"]!.at(-1), [{}]);
});

/** What a question draws, in order: its head's title, description and fold, then the rest (a head is one block, its children are read in place). */
const parts = (el: Element) => [...el.children].flatMap((c) => (c.classList.contains("card-question__head") ? [...c.children] : [c])).map((c) => (c.tagName === "H3" ? "title" : c.className.split(" ")[0]));
const head = (find: (s: string) => Element | null, id: string) => parts(find(`[data-test=card-question-${id}]`)!);

test("a question is drawn as its title, its description, its folded wider context, then its options", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: QUESTIONS_WIDE });
  assert.deepEqual(head(find, "mobile").slice(0, 4), ["title", "card-question__context", "disclosure", "card-opts"]);
  assert.equal(find("[data-test=card-context-mobile] button")!.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=card-context-mobile] .disclosure__body"), null);
});

test("the questionnaire draws the column of its questions", async () => {
  const { find } = await mount(Questionnaire, props);
  assert.equal(find("[data-test=card-steps-col]")!.querySelectorAll("li").length, 3);
});

test("a question with no wider context has no fold, and a description of an old line is shown as it was", async () => {
  const { find } = await mount(Questionnaire, props);
  assert.equal(find("[data-test=card-question-mobile] .disclosure"), null);
  await click(find("[data-test=card-next]"));
  assert.deepEqual(head(find, "tri").slice(0, 2), ["title", "card-opts"]);   // an empty description draws nothing
});

test("the page keeps what is unfolded: a click says which question, and the keys it was given are open", async () => {
  const { find, emitted, set } = await mount(Questionnaire, { ...props, shelf: QUESTIONS_WIDE, contexts: new Set<string>() });
  await click(find("[data-test=card-context-mobile] button"));
  assert.deepEqual([...(emitted["update:contexts"]!.at(-1)![0] as Set<string>)], ["12:mobile"]);
  assert.equal(find("[data-test=card-context-mobile] .disclosure__body"), null);   // the page has not handed it back yet
  await set({ contexts: new Set(["12:mobile"]) });
  assert.equal(find("[data-test=card-context-mobile] h4")!.textContent, "Le détail");
  await click(find("[data-test=card-context-mobile] button"));
  assert.deepEqual([...(emitted["update:contexts"]!.at(-1)![0] as Set<string>)], []);   // the same click folds it
});

test("a finished questionnaire shows each answered question with its description and the same fold", async () => {
  const done = { ...QUESTIONS_DONE, versions: [{ ...QUESTIONS_DONE.versions[0]!, deposits: [{ ...QUESTIONS_DONE.versions[0]!.deposits[0]!, questions: [QUESTIONS_WIDE.versions[0]!.deposits[0]!.questions[0]!, QUESTIONS_DONE.versions[0]!.deposits[0]!.questions[1]!] }] }] };
  const { find } = await mount(Questionnaire, { ...props, shelf: done, contexts: new Set(["12:mobile"]) });
  const answered = find("[data-test=card-answered-mobile]")!;
  assert.deepEqual(parts(answered).slice(0, 3), ["title", "card-question__context", "disclosure"]);
  assert.match(answered.querySelector(".card-question__context")!.textContent!, /Elle prend 30 %\./);
  assert.equal(answered.querySelector("h4")!.textContent, "Le détail");   // unfolded by the page's set
});

test("the recap keeps the title alone", async () => {
  const { find } = await mount(Questionnaire, { ...props, shelf: QUESTIONS_WIDE });
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-next]"));
  const recap = find("[data-test=card-recap-mobile]")!;
  assert.equal(recap.textContent!.includes("Elle prend"), false);
  assert.equal(recap.querySelector(".disclosure"), null);
});

test("the key is named on the current deposit's folds only; an older deposit unfolds by click alone", async () => {
  const older = QUESTIONS_WIDE.versions[0]!;
  const shelf = { ...QUESTIONS_WIDE, versions: [older, { ...older, n: 2, deposits: [{ ...older.deposits[0]!, id: 20, questions: [{ ...older.deposits[0]!.questions[0]!, id: "x", answer: null }] }] }] };
  const { find } = await mount(Questionnaire, { ...props, shelf });
  assert.equal(find("[data-test=card-context-x] button")!.getAttribute("aria-keyshortcuts"), "c");
  assert.equal(find("[data-test=card-past-12] [data-test=card-context-mobile] button")!.getAttribute("aria-keyshortcuts"), null);
});
