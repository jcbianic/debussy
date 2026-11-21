import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DAG_NODES } from "../../../test/fixtures.ts";
import DagBox from "./DagBox.vue";

const node = (id: string, more = {}) => ({ ...DAG_NODES.find((n) => n.id === id)!, ...more });
const base = (id: string, more = {}) => ({ node: node(id), nodes: DAG_NODES, deposit: { id: 40 }, busy: false, failure: "", shortcut: true, ...more });
const tick = () => new Promise((r) => setTimeout(r, 0));
const click = async (el: Element | null) => { (el as HTMLElement).click(); await tick(); };

test("the head says the box's state, its title and how many of its questions are answered, and the box says what it decides", async () => {
  const { find } = await mount(DagBox, base("donnees"));
  const head = find("[data-test=card-dag-box-head]")!;
  assert.match(head.textContent!, /Prête.*Données.*0\/3 répondues/s);
  assert.match(find("[data-test=card-dag-context]")!.textContent!, /Où vivent les données\./);
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 3");
  assert.equal(find("[data-test=card-send]"), null);   // nothing leaves before the recap
});

test("the questions are the steps, the send names the box, and one send carries every answer of it", async () => {
  const { find, emitted } = await mount(DagBox, base("canal"));
  await click(find("[data-test=card-answer-canal1-x]"));
  await click(find("[data-test=card-answer-canal2-y]"));
  assert.equal(find("[data-test=card-send]")!.textContent, "Envoyer la boîte");
  await click(find("[data-test=card-send]"));
  const [answers, closing] = emitted.send![0]! as [{ question: string; option: string; note: string }[], string];
  assert.deepEqual(answers, [{ question: "canal1", option: "x", note: "" }, { question: "canal2", option: "y", note: "" }]);
  assert.equal(closing, "");
});

test("the head counts a draft as « Brouillon a/N »", async () => {
  const { find } = await mount(DagBox, base("donnees", { drafts: { donnees1: { option: "x", other: false, note: "" }, donnees2: { option: "", other: true, note: "   " } } }));
  assert.match(find("[data-test=card-dag-box-head]")!.textContent!, /Brouillon 1\/3/);
});

test("a reopened box arrives filled with the answers kept on the questions that did not change", async () => {
  const reopened = node("canal", { state: "reopened", questions: [{ ...node("canal").questions[0]!, answer: { option: "y", label: "Y", note: "Déjà dit.", at: "2026-11-20T09:12:00", actor: "director", actor_name: "Directeur" } }, node("canal").questions[1]!] });
  const { find, emitted } = await mount(DagBox, base("canal", { node: reopened }));
  assert.match(find("[data-test=card-dag-box-head]")!.textContent!, /Rouverte.*1\/2 répondues/s);
  assert.equal((find("[data-test=card-answer-note-canal1]") as HTMLTextAreaElement).value, "Déjà dit.");
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-canal2-x]"));
  await click(find("[data-test=card-send]"));
  const [answers] = emitted.send![0]! as [{ question: string; option: string; note: string }[]];
  assert.deepEqual(answers[0], { question: "canal1", option: "y", note: "Déjà dit." });
});

test("a box treated reads as treated, with its answers", async () => {
  const { find } = await mount(DagBox, base("perimetre"));
  assert.match(find("[data-test=card-done]")!.textContent!, /Boîte traitée · 2 réponses/);
  assert.match(find("[data-test=card-dag-box-head]")!.textContent!, /Traitée.*2 réponses envoyées/s);
});

test("the follow-up of a send is told on the box: sent, the agent working, taken into account", async () => {
  const { find } = await mount(DagBox, base("perimetre", { node: node("perimetre", { progress: "taken", taken: 3 }) }));
  assert.match(find("[data-test=card-dag-track]")!.textContent!, /Envoyée 09:12.*L'agent y travaille.*Prise en compte \(v3\)/s);
  const { find: none } = await mount(DagBox, base("donnees"));
  assert.equal(none("[data-test=card-dag-track]"), null);
});

test("a box that is blocked is read: its questions show, the options are off, nothing is sent, and it says what to send first", async () => {
  const { find, findAll } = await mount(DagBox, base("stockage"));
  assert.match(find("[data-test=card-dag-waits]")!.textContent!, /Bloquée\. Envoyez d'abord « Données »\. Vous pouvez déjà lire les questions et commenter\./);
  assert.equal(find("[data-test=card-progress]")!.textContent, "Question 1 / 2");
  assert.equal(findAll("[data-test^=card-answer-stockage1-]").every((o) => (o as HTMLButtonElement).disabled), true);
  assert.equal(find("[data-test=card-send]"), null);
});

test("a box that is dashed says when the agent will fill it, shows what it decides, and has no question to read", async () => {
  const { find } = await mount(DagBox, base("rythme"));
  assert.match(find("[data-test=card-dag-waits]")!.textContent!, /L'agent y mettra ses questions quand « Stockage » sera envoyée/);
  assert.match(find("[data-test=card-dag-context]")!.textContent!, /Selon le stockage\./);
  assert.equal(find("[data-test=card-progress]"), null);
});

test("any box can be commented: the comment goes up alone, empty it cannot, and the label says what it is for", async () => {
  for (const [id, label] of [["donnees", /Commenter sans envoyer la boîte/], ["rythme", /Orienter ce qui reste à préciser/]] as const) {
    const { find, emitted } = await mount(DagBox, base(id));
    assert.match(find("[data-test=card-dag-comment-label]")!.textContent!, label);
    assert.equal((find("[data-test=card-dag-comment-send]") as HTMLButtonElement).disabled, true);
    const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
    area.value = "  Pensez au bruit.  ";
    area.dispatchEvent(new Event("input"));
    await tick();
    await click(find("[data-test=card-dag-comment-send]"));
    assert.deepEqual(emitted.comment, [["Pensez au bruit.", []]]);
    assert.equal(emitted.send, undefined);
  }
});

test("the thread lists the send and the comments of the box, or says there is none", async () => {
  const said = { text: "Sans bruit.", validated: false, line: 0, anchor: "", at: "2026-11-20T09:30:00", actor: "director", actor_name: "Directeur" };
  const { find } = await mount(DagBox, base("perimetre", { node: node("perimetre", { progress: "sent", comments: [said] }) }));
  assert.match(find("[data-test=card-dag-thread]")!.textContent!, /Vous · 09:12.*Boîte envoyée : 2 réponses.*Vous · 09:30.*Sans bruit\./s);
  const { find: none } = await mount(DagBox, base("canal"));
  assert.match(none("[data-test=card-dag-thread-empty]")!.textContent!, /Aucun échange sur cette boîte/);
});

test("a comment refused is told, the text stays; sent, the text is cleared", async () => {
  const { find, set } = await mount(DagBox, base("canal", { commenting: false, commentFailure: "" }));
  const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
  area.value = "Un mot.";
  area.dispatchEvent(new Event("input"));
  await tick();
  await set({ commenting: true });
  await set({ commenting: false, commentFailure: "Refusé." });
  assert.match(find("[data-test=card-dag-comment-failure]")!.textContent!, /Refusé\./);
  assert.equal((find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement).value, "Un mot.");
  await set({ commenting: true, commentFailure: "" });
  await set({ commenting: false });
  assert.equal((find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement).value, "");
});

test("a refusal is told and the draft stays", async () => {
  const { find } = await mount(DagBox, base("canal", { failure: "Cette boîte a été réécrite.", drafts: { canal1: { option: "x", other: false, note: "" } } }));
  assert.match(find("[data-test=card-dag-failure]")!.textContent!, /réécrite/);
  assert.match(find("[data-test=card-dag-box-head]")!.textContent!, /Brouillon 1\/2/);
});

test("the questions of a box are a list of radios with « Conseillée », a column of them at the left, and a foot that says « Suivante · i/N › »", async () => {
  const { find, findAll } = await mount(DagBox, base("donnees"));
  assert.equal(findAll("[data-test=card-question-donnees1] input[type=radio]").length > 2, true);
  assert.equal(find("[data-test=card-steps-col]")!.querySelectorAll("button").length, 4);   // three questions, then « Revoir et envoyer »
  assert.match(find("[data-test=card-next]")!.textContent!, /^Suivante · 2\/3 ›$/);
});

test("Ctrl+Enter sends the comment, once", async () => {
  const { find, emitted } = await mount(DagBox, base("canal", { commenting: false, commentFailure: "" }));
  const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
  const chord = () => area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  chord();
  assert.equal(emitted.comment, undefined);
  area.value = "Un mot.";
  area.dispatchEvent(new Event("input"));
  await tick();
  chord();
  assert.deepEqual(emitted.comment, [["Un mot.", []]]);
});
const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("a comment goes up with its files and clears them once sent", async () => {
  const { find, emitted, set } = await mount(DagBox, base("canal", { commenting: false, commentFailure: "" }));
  const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
  area.value = "Voir la capture.";
  area.dispatchEvent(new Event("input"));
  await drop(find("[data-test=card-dag-comment] [data-test=composer]"));
  await click(find("[data-test=card-dag-comment-send]"));
  assert.deepEqual(emitted.comment, [["Voir la capture.", [photo]]]);
  await set({ commenting: true });
  await set({ commenting: false });
  assert.equal(find("[data-test=card-dag-comment] [data-test=chip]"), null);
});
