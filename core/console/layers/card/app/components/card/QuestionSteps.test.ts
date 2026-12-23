import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { BRANCHING, QUESTIONS, QUESTIONS_DONE, QUESTIONS_WIDE } from "../../../test/fixtures.ts";
import QuestionSteps from "./QuestionSteps.vue";

const questionsOf = (shelf: typeof QUESTIONS) => shelf.versions[0]!.deposits[0]!.questions;
const base = { questions: questionsOf(QUESTIONS), deposit: { id: 12 }, shortcut: false, busy: false, sendLabel: "Envoyer les réponses", doneLabel: "Questionnaire terminé" };
const tick = () => new Promise((r) => setTimeout(r, 0));
const click = async (el: Element | null) => { (el as HTMLElement).click(); await tick(); };
const type = async (el: Element | null, text: string) => { const t = el as HTMLTextAreaElement; t.value = text; t.dispatchEvent(new Event("input")); await tick(); };
const progress = (find: (s: string) => Element | null) => find("[data-test=card-progress]")!.textContent;

test("the questions come one by one, with « n / N »; a click on an option ticks it and stays, « Suivant » moves on", async () => {
  const { find } = await mount(QuestionSteps, base);
  assert.equal(progress(find), "Question 1 / 2");
  assert.equal((find("[data-test=card-prev]") as HTMLButtonElement).disabled, true);
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Question 2 / 2");
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal(progress(find), "Question 1 / 2");
  assert.equal((find("[data-test=card-answer-mobile-keep]") as HTMLInputElement).checked, true);
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Question 2 / 2");
});

test("a question that follows an option appears and disappears with the draft", async () => {
  const { find } = await mount(QuestionSteps, { ...base, questions: questionsOf(BRANCHING), deposit: { id: 30 } });
  assert.equal(progress(find), "Question 1 / 2");
  await click(find("[data-test=card-answer-mobile-drop]"));
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Question 2 / 3");
  assert.ok(find("[data-test=card-question-pourquoi]"));
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-prev]"));
  assert.equal(progress(find), "Question 1 / 2");
});

test("the recap lists the answers, « Modifier » leads to the question and back, the label names the send", async () => {
  const { find } = await mount(QuestionSteps, { ...base, sendLabel: "Répondre" });
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Récapitulatif");
  assert.equal(find("[data-test=card-send]")!.textContent, "Répondre");
  await click(find("[data-test=card-recap-mobile] button"));
  assert.equal(progress(find), "Question 1 / 2");
  await click(find("[data-test=card-answer-mobile-drop]"));
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Récapitulatif");
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /La retirer/);
});

test("« Autre… » then a text is an answer on its own: no option, the text", async () => {
  const { find, emitted } = await mount(QuestionSteps, base);
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-other-tri]"));
  await type(find("[data-test=card-answer-free-tri]"), "Autre chose");
  assert.equal(find("[data-test=card-next]")!.textContent, "Récapitulatif");
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Récapitulatif");
  await click(find("[data-test=card-send]"));
  const [answers] = emitted.send![0]! as [{ question: string; option: string; note: string }[]];
  assert.deepEqual(answers.at(-1), { question: "tri", option: "", note: "Autre chose" });
});

const open = () => questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null }));
const drafts = (emitted: Record<string, unknown[][]>) => (emitted["update:drafts"]!.at(-1) as [Record<string, { option: string; other: boolean; free: string; notes: Record<string, string> }>])[0];

test("a text typed in « Autre », an option chosen, then « Autre » again: the text is intact and the option has no note", async () => {
  const { find, emitted } = await mount(QuestionSteps, { ...base, questions: open() });
  await click(find("[data-test=card-answer-other-mobile]"));
  await type(find("[data-test=card-answer-free-mobile]"), "Ni l'une ni l'autre");
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.ok(find("[data-test=card-answer-addnote-mobile-keep]"), "the option's note is folded");
  assert.equal(find("[data-test=card-answer-note-mobile-keep]"), null);
  assert.deepEqual(drafts(emitted).mobile!.notes, {});
  assert.equal(find("[data-test=card-answer-free-mobile]"), null, "« Autre » is folded once an option is chosen");
  await click(find("[data-test=card-answer-other-mobile]"));
  assert.equal((find("[data-test=card-answer-free-mobile]") as HTMLTextAreaElement).value, "Ni l'une ni l'autre");
});

test("« Autre… » opens its field right below it, with the caret in it", async () => {
  const { find } = await mount(QuestionSteps, { ...base, questions: open() });
  await click(find("[data-test=card-answer-other-mobile]"));
  const field = find("[data-test=card-answer-free-mobile]")!;
  assert.equal(document.activeElement, field);
  const row = find("label:has([data-test=card-answer-other-mobile])")!;
  assert.equal(row.nextElementSibling!.contains(field), true, "right after the row of « Autre »");
  assert.equal(field.compareDocumentPosition(find("[data-test=card-next]")!) & Node.DOCUMENT_POSITION_FOLLOWING, Node.DOCUMENT_POSITION_FOLLOWING);
});

test("a note belongs to its option: folded until asked, kept when the choice moves and comes back, alone in the send", async () => {
  const { find, emitted } = await mount(QuestionSteps, { ...base, questions: open() });
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-addnote-mobile-keep]"));
  assert.equal(document.activeElement, find("[data-test=card-answer-note-mobile-keep]"));
  await type(find("[data-test=card-answer-note-mobile-keep]"), "Trop large.");
  await click(find("[data-test=card-answer-mobile-drop]"));
  assert.equal(find("[data-test=card-answer-note-mobile-drop]"), null, "the other option's note is folded and empty");
  assert.equal(find("[data-test=card-answer-note-mobile-keep]"), null);
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal((find("[data-test=card-answer-note-mobile-keep]") as HTMLTextAreaElement).value, "Trop large.");
  await click(find("[data-test=card-answer-mobile-drop]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-send]"));
  const [answers] = emitted.send![0]! as [{ question: string; option: string; note: string }[]];
  assert.deepEqual(answers[0], { question: "mobile", option: "drop", note: "" });
  assert.deepEqual(drafts(emitted).mobile!.notes, { keep: "Trop large." });
});

test("a note is removed by its ✕", async () => {
  const { find, emitted } = await mount(QuestionSteps, { ...base, questions: open() });
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-addnote-mobile-keep]"));
  await type(find("[data-test=card-answer-note-mobile-keep]"), "Trop large.");
  await click(find("[data-test=card-answer-rmnote-mobile-keep]"));
  assert.equal(find("[data-test=card-answer-note-mobile-keep]"), null);
  assert.ok(find("[data-test=card-answer-addnote-mobile-keep]"));
  assert.deepEqual(drafts(emitted).mobile!.notes, {});
});

test("an empty « Autre » is to complete: said by the field, the state, the column and the recap, and nothing can be sent", async () => {
  const { find } = await mount(QuestionSteps, { ...base, column: true, questions: open() });
  await click(find("[data-test=card-answer-other-mobile]"));
  assert.match(find("[data-test=card-other-hint-mobile]")!.textContent!, /À compléter/);
  assert.equal(find("[data-test=card-state-mobile]")!.getAttribute("data-state"), "todo");
  assert.match(find("[data-test=card-steps-col]")!.textContent!, /Autre · à compléter/);
  await click(find("[data-test=card-answer-other-mobile]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  assert.match(find("[data-test=card-recap-mobile]")!.textContent!, /Autre · à compléter/);
  assert.equal((find("[data-test=card-send]") as HTMLButtonElement).disabled, true);
  await click(find("[data-test=card-prev]"));
  await click(find("[data-test=card-prev]"));
  await type(find("[data-test=card-answer-free-mobile]"), "Un mot");
  assert.match(find("[data-test=card-other-hint-mobile]")!.textContent!, /Réponse libre/);
  assert.equal(find("[data-test=card-state-mobile]")!.getAttribute("data-state"), "draft");
});

test("each question carries its state: a choice not sent is a draft, never « Répondue » (UX 31)", async () => {
  const { find } = await mount(QuestionSteps, { ...base, questions: open() });
  const state = () => find("[data-test=card-state-mobile]")!;
  assert.equal(state().getAttribute("data-state"), "none");
  assert.equal(state().textContent, "Sans réponse");
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal(state().textContent, "Brouillon · pas encore envoyé");
  assert.equal(state().getAttribute("data-state"), "draft");
});

test("« Répondue » and the full tick are for an answer the card carries; the head counts drafts and questions without answer (UX 31)", async () => {
  const [mobile, tri] = questionsOf(QUESTIONS);
  const third = { ...tri!, id: "vue", text: "Quelle vue ?" };
  const { find, findAll } = await mount(QuestionSteps, { ...base, column: true, questions: [mobile!, tri!, third] });
  const button = (i: number) => findAll("[data-test=card-steps-col] button")[i]!;
  assert.equal(find("[data-test=card-state-mobile]")!.textContent, "Répondue");
  assert.ok(button(0).hasAttribute("data-done"));
  assert.equal(find("[data-test=card-steps-tally]"), null, "nothing drafted, nothing to say");
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  assert.equal(button(1).hasAttribute("data-done"), false);
  assert.ok(button(1).hasAttribute("data-draft"));
  assert.equal(find("[data-test=card-steps-tally]")!.textContent, "1 brouillon · 1 sans réponse");
  await click(button(0));
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal(find("[data-test=card-state-mobile]")!.textContent, "Brouillon · pas encore envoyé", "changing a sent answer is a draft too");
  assert.equal(find("[data-test=card-steps-tally]")!.textContent, "2 brouillons · 1 sans réponse");
  await inLanguage("en", async () => { await tick(); assert.equal(find("[data-test=card-steps-tally]")!.textContent, "2 drafts · 1 unanswered"); });
});

test("send carries every answer and the trimmed closing word, with no artifact", async () => {
  const { find, emitted } = await mount(QuestionSteps, base);
  assert.equal(emitted.send, undefined);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await type(find("[data-test=card-closing]"), "  Merci. ");
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.send, [[[
    { question: "mobile", option: "keep", note: "" },
    { question: "tri", option: "a", note: "" },
  ], "Merci.", []]]);
});

test("send gives an empty closing when none is typed", async () => {
  const { find, emitted } = await mount(QuestionSteps, base);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-send]"));
  assert.equal(emitted.send![0]![1], "");
});

test("the drafts go out by v-model, those of one container, by question", async () => {
  const { find, emitted } = await mount(QuestionSteps, base);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-addnote-mobile-keep]"));
  await type(find("[data-test=card-answer-note-mobile-keep]"), "Plus étroite.");
  await click(find("[data-test=card-next]"));
  assert.deepEqual(emitted["update:drafts"]!.at(-1), [{ mobile: { option: "keep", other: false, free: "", notes: { drop: "Trop large.", keep: "Plus étroite." } } }]);
});

test("a remount with the same drafts keeps them: they are the parent's", async () => {
  const drafts = { mobile: { option: "keep", other: false, free: "", notes: { drop: "Trop large.", keep: "Plus étroite." } } };
  const again = await mount(QuestionSteps, { ...base, drafts });
  assert.equal((again.find("[data-test=card-answer-note-mobile-keep]") as HTMLTextAreaElement).value, "Plus étroite.");
  await click(again.find("[data-test=card-next]"));
  assert.equal(again.find("[data-test=card-question-tri]")!.getAttribute("data-open"), "true");
  await click(again.find("[data-test=card-next]"));
  assert.match(again.find("[data-test=card-recap-mobile]")!.textContent!, /La garder \(Plus étroite\.\)/);
});

test("the wider contexts go out by v-model, by deposit and question", async () => {
  const { find, emitted } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS_WIDE), contexts: new Set<string>() });
  await click(find("[data-test=card-context-mobile] button"));
  assert.deepEqual([...(emitted["update:contexts"]!.at(-1)![0] as Set<string>)], ["12:mobile"]);
});

test("with every question answered it is read only: the done label, each answer, no step", async () => {
  const { find } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS_DONE), doneLabel: "Terminé" });
  assert.match(find("[data-test=card-done]")!.textContent!, /Terminé · 2 réponses/);
  assert.ok(find("[data-test=card-answered-mobile]"));
  for (const t of ["card-send", "card-next", "card-prev", "card-progress"]) assert.equal(find(`[data-test=${t}]`), null, t);
});

test("« Modifier mes réponses » reopens the steps from the answers, « Annuler » drops the drafts and goes back", async () => {
  const { find, emitted } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS_DONE), drafts: { mobile: { option: "keep", other: false, free: "", notes: { "keep": "Brouillon" } } } });
  await click(find("[data-test=card-edit]"));
  assert.deepEqual(emitted["update:drafts"]!.at(-1), [{}]);
  assert.equal(progress(find), "Question 1 / 2");
  await click(find("[data-test=card-cancel]"));
  assert.ok(find("[data-test=card-done]"));
});

test("the questions read again with other answers end the editing", async () => {
  const { find, set } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS_DONE) });
  await click(find("[data-test=card-edit]"));
  const [first, second] = questionsOf(QUESTIONS_DONE);
  await set({ questions: [{ ...first!, answer: { ...first!.answer!, option: "keep", label: "La garder" } }, second!] });
  assert.ok(find("[data-test=card-done]"));
  assert.equal(find("[data-test=card-progress]"), null);
});

test("locked: the questions can be read one by one, the options and the note are off, and nothing can be sent", async () => {
  const { find, findAll } = await mount(QuestionSteps, { ...base, locked: true });
  const options = findAll("[data-test^=card-answer-]").filter((e) => e.tagName === "INPUT");
  assert.equal(options.length > 0 && options.every((o) => (o as HTMLButtonElement).disabled), true);
  assert.equal((find("textarea") as HTMLTextAreaElement).disabled, true);
  await click(find("[data-test=card-answer-other-mobile]"));
  assert.equal(find("[data-test=card-answer-free-mobile]"), null, "nothing opens");
  await click(find("[data-test=card-next]"));
  assert.equal(progress(find), "Question 2 / 2");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-send]"), null);
  assert.equal(find("[data-test=card-closing]"), null);
});

test("the options are a list of radios, the advised one carries « Conseillée » and the label never says « (conseillée) »", async () => {
  const { find, findAll } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null })) });
  assert.equal(findAll("[data-test=card-question-mobile] input[type=radio]").length, 3);
  assert.match(find("label:has([data-test=card-answer-mobile-keep])")!.textContent!, /La garder\s*Conseillée/);
  assert.doesNotMatch(find("[data-test=card-question-mobile]")!.textContent!, /\(conseillée\)/);
  assert.equal(find("label:has([data-test=card-answer-mobile-drop])")!.textContent!.includes("Conseillée"), false);
  await click(find("[data-test=card-answer-mobile-drop]"));
  assert.equal(progress(find), "Question 1 / 2");
});

test("the options are radios, never the buttons they were, and no column unless asked", async () => {
  const { find, findAll } = await mount(QuestionSteps, base);
  assert.equal(findAll("[data-test=card-question-mobile] input[type=radio]").length, 3);
  assert.equal(find("[data-test=card-question-mobile] .card-options"), null);
  assert.doesNotMatch(find("[data-test=card-answer-mobile-keep]")!.closest("label")!.textContent!, /\(conseillée\)/);
  assert.equal(find("[data-test=card-steps-col]"), null);
});

test("`column`: the questions are listed beside the card, numbered, ticked once answered, the current one marked; a click goes to it", async () => {
  const { find, findAll } = await mount(QuestionSteps, { ...base, column: true, questions: questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null })) });
  const buttons = () => findAll("[data-test=card-steps-col] button");
  assert.equal(buttons().length, 3);
  assert.equal(buttons()[0]!.getAttribute("aria-current"), "step");
  assert.match(buttons()[0]!.textContent!, /1\s*Garder la colonne \?/);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  assert.equal(buttons()[1]!.getAttribute("aria-current"), "step");
  assert.ok(buttons()[0]!.hasAttribute("data-draft"));
  assert.match(buttons()[0]!.textContent!, /✓\s*Garder la colonne \?\s*La garder/);
  await click(buttons()[0]!);
  assert.equal(progress(find), "Question 1 / 2");
  await click(buttons()[2]!);
  assert.ok(find("[data-test=card-recap]"));
});

test("`compact`: « ‹ Précédente » and « Suivante · i/N › » say where the Director is on one line", async () => {
  const { find } = await mount(QuestionSteps, { ...base, compact: true });
  assert.equal(find("[data-test=card-prev]")!.textContent, "‹ Précédente");
  assert.equal(find("[data-test=card-next]")!.textContent, "Suivante · 2/2 ›");
  await click(find("[data-test=card-next]"));
  assert.equal(find("[data-test=card-next]")!.textContent, "Revoir et envoyer ›");
});

test("the advised option carries « Conseillée » and its reason in its own row, nowhere else", async () => {
  const { find } = await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null })) });
  const row = find("label:has([data-test=card-answer-mobile-keep])")!;
  assert.match(row.textContent!, /Conseillée/);
  assert.equal(row.querySelector(".card-opt__why")?.textContent, "Elle sert à trier.");
  assert.equal(find("[data-test=card-question-mobile] .card-question__why"), null);
});

const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("the files of a send go up with the closing word, one list, from the closing composer alone", async () => {
  const { find, findAll, emitted } = await mount(QuestionSteps, base);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-next]"));
  assert.equal(findAll("[data-test=composer]").length, 1, "the recap has the one composer with a clip");
  await drop(find("[data-test=composer]"));
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.send![0]!.slice(1), ["", [photo]]);
});

test("`inline`: no note field and no closing word; « Autre… » asks the field (`other`) and sets no draft itself", async () => {
  const open = questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null }));
  const { find, emitted } = await mount(QuestionSteps, { ...base, inline: true, questions: open });
  assert.equal(find("[data-test=composer]"), null, "no BaseComposer at a question");
  await click(find("[data-test=card-answer-other-mobile]"));
  assert.deepEqual(emitted.other?.map((a) => (a[0] as { id: string }).id), ["mobile"]);
  assert.equal((find("[data-test=card-answer-other-mobile]") as HTMLInputElement).checked, false);
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-tri-a]"));
  assert.ok(find("[data-test=card-recap]"));
  assert.equal(find("[data-test=card-closing]"), null, "no closing word at the recap");
  assert.ok(find("[data-test=card-send]"));
});

test("`inline`: a choice still moves on at once, the bubble has no « Suivant » to wait for", async () => {
  const open = questionsOf(QUESTIONS).map((q) => ({ ...q, answer: null }));
  const { find } = await mount(QuestionSteps, { ...base, inline: true, questions: open });
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.equal(progress(find), "Question 2 / 2");
});

test("the answers given are changed by a gesture said in the reader's own words, or another's, or by none once they prepared a verdict (UX 42)", async () => {
  const edit = async (editable: "mine" | "theirs" | "none") => (await mount(QuestionSteps, { ...base, questions: questionsOf(QUESTIONS_DONE), editable })).find("[data-test=card-edit]")?.textContent?.trim();
  assert.deepEqual([await edit("mine"), await edit("theirs"), await edit("none")], ["Modifier mes réponses", "Modifier les réponses", undefined]);
  await inLanguage("en", async () => { assert.equal(await edit("theirs"), "Edit the answers"); });
});
