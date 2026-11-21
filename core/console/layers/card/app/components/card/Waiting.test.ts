import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { ADVICE, WAITING } from "../../../test/fixtures.ts";
import Waiting from "./Waiting.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const props = (more = {}) => ({ lines: [WAITING], now: NOW, busy: false, failure: "", ...more });

async function write(find: (s: string) => Element | null, test: string, value: string) {
  const field = find(`[data-test=${test}]`) as HTMLTextAreaElement;
  field.value = value;
  field.dispatchEvent(new Event("input"));
  await Promise.resolve();
}

test("a line that waits is a ticket: its kind's label, who wrote it and since when, what it says", async () => {
  const { find } = await mount(Waiting, props());
  const ticket = find("[data-test=card-ticket-14]")!;
  assert.match(ticket.querySelector(".card-ticket__title")!.textContent!, /Question au Directeur\s*· card-42, depuis 12 min/);
  assert.match(ticket.querySelector(".card-ticket__text")!.textContent!, /Une page ou deux \?\s*Le tri change selon le choix\./);
  assert.ok(ticket.querySelector(".card-ticket__text strong"), "what an agent writes is drawn as markdown");
});

test("an answer is written once there is a text, and goes up naming the line it answers", async () => {
  const { find, emitted } = await mount(Waiting, props());
  const button = () => find("[data-test=card-reply-14-answer]") as HTMLButtonElement;
  assert.equal(button().textContent!.trim(), "Répondre"); // one kind to answer with: no choice
  assert.ok(button().disabled);
  await write(find, "card-reply-14", "  Une seule.  ");
  button().click();
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 14, text: "Une seule." }]]);
});

test("each kind the Director may answer with is a button, labelled by the kind", async () => {
  const line = { ...WAITING, answerable: [...WAITING.answerable, { id: "drop", label: "Écarter la question", by: "", answers: "question" }] };
  const { find, findAll, emitted } = await mount(Waiting, props({ lines: [line] }));
  assert.deepEqual(findAll("[data-test^=card-reply-14-]").map((b) => b.textContent!.trim()), ["Réponse du Directeur", "Écarter la question"]);
  await write(find, "card-reply-14", "Sans objet.");
  (find("[data-test=card-reply-14-drop]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.reply, [[{ kind: "drop", to: 14, text: "Sans objet." }]]);
});

test("a line that a session answers has no way to answer: it says so", async () => {
  const { find } = await mount(Waiting, props({ lines: [WAITING, ADVICE] }));
  assert.ok(find("[data-test=card-reply-14]") && find("[data-test=card-ticket-14][data-answerable]"));
  assert.equal(find("[data-test=card-reply-16]"), null);
  assert.equal(find("[data-test=card-ticket-16][data-answerable]"), null);
  assert.match(find("[data-test=card-ticket-16] [data-test=card-ticket-other]")!.textContent!, /Une session répond/);
});

test("a refusal is shown under the tickets", async () => {
  const { find, set } = await mount(Waiting, props());
  assert.doesNotMatch(find("[data-test=card-waiting]")!.textContent!, /déjà sa réponse/);
  await set({ failure: "la ligne 14 a déjà sa réponse" });
  assert.match(find("[data-test=card-waiting]")!.textContent!, /la ligne 14 a déjà sa réponse/);
});

test("Ctrl+Enter in a reply sends it as the first kind, and an empty reply sends nothing", async () => {
  const { find, emitted } = await mount(Waiting, props());
  const field = () => find("[data-test=card-reply-14]")!;
  const chord = () => field().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true, cancelable: true }));
  chord();
  assert.equal(emitted.reply, undefined);
  await write(find, "card-reply-14", " Une seule. ");
  chord();
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 14, text: "Une seule." }]]);
});
const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("a file dropped on a reply goes up with it", async () => {
  const { find, emitted } = await mount(Waiting, props());
  await write(find, "card-reply-14", "Voir ceci.");
  await drop(find("[data-test=composer]"));
  (find("[data-test=card-reply-14-answer]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 14, text: "Voir ceci.", files: [photo] }]]);
});
