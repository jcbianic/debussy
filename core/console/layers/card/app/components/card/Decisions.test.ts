import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, detail } from "../../../test/fixtures.ts";
import Decisions from "./Decisions.vue";

const BASE = { decisions: [AWAITED], busy: false, failure: "", card: detail().card, boardIcon: "rocket" };

test("the band says whose decisions they are: one line of pills (board, number, state), then the title, large", async () => {
  const { find, set } = await mount(Decisions, { ...BASE, boardName: "Debussy" });
  const card = detail().card;
  const pills = find(".card-ask__pills")!;
  const order = [...pills.children].map((e) => e.getAttribute("data-test") ?? e.className);
  assert.deepEqual(order.slice(0, 3), ["card-decisions-board", "card-decisions-id", "card-decisions-state"]);
  assert.equal(find("[data-test=card-decisions-board]")!.textContent!.trim(), "Debussy");
  assert.equal(find("[data-test=card-decisions-board] [data-icon]")!.getAttribute("data-icon"), "i-lucide-rocket");
  assert.equal(find("[data-test=card-decisions-id]")!.textContent!.trim(), `n° ${card.id}`);
  assert.equal(find("[data-test=card-decisions-state]")!.textContent!.trim(), card.state);
  assert.equal(find("[data-test=card-decisions-title]")!.textContent!.trim(), card.title);
  assert.ok(pills.contains(find("[data-decision-label=validation]")), "the decision and its waiting time sit on the same line");
  await set({ boardIcon: "", boardName: "" });
  assert.equal(find("[data-test=card-decisions-board]"), null);
});

test("a decision awaited says on which deposits and since when; a deposit opens its tab", async () => {
  const { find, findAll, emitted } = await mount(Decisions, { ...BASE });
  assert.match(find("[data-decision-label=validation]")!.textContent!, /Validation\s*sur\s*avant\.png\s*apres\.png.*attendue depuis 1 h 12/);
  assert.doesNotMatch(find("[data-decision-label=validation]")!.textContent!, /du Directeur/);  // every decision is his (ADR 0065)
  (findAll(".card-decision__on")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), ["demo"]);
});

test("an option that asks for a note is chosen once it is written, and the choice goes up with its note", async () => {
  const { find, emitted, set } = await mount(Decisions, { ...BASE });
  const fix = find("[data-test=card-option-validation-fix]") as HTMLButtonElement;
  assert.ok(fix.disabled);
  assert.equal(fix.dataset.note, "true");   // marked: it waits for a note, not for a state
  assert.match(find("[data-test=card-note-hint-validation]")!.textContent!, /demande une note pour le handler/);   // the disabled button says why under the note
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  note.value = "Trop lent.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-note-hint-validation]"), null);   // written: the hint goes
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
  await set({ decisions: [{ ...AWAITED, deposits: [], since: "" }], failure: "refusé" });
  assert.match(find("[data-decision-label=validation]")!.textContent!, /sur demo/);
  assert.match(find("[data-test=card-decisions]")!.textContent!, /refusé/);
});

test("the main button is the green option until a note is written, then the one that sends the card back", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  const solid = (id: string) => find(`[data-test=card-option-validation-${id}]`)!.getAttribute("variant") === "solid";
  assert.ok(solid("ok") && !solid("fix"));
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  note.value = "Trop lent.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  await Promise.resolve();
  assert.ok(solid("fix") && !solid("ok"));
});

const chord = (el: Element) => el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));

test("the note is the common field in form mode: Ctrl+Enter takes the main option, once it may be chosen", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  assert.ok(find("[data-test=composer][data-mode=form]"));
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  chord(note);
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
  note.value = "Trop lent.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  await Promise.resolve();
  chord(note);
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
});

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }];
const steps = [{ state: "validation", label: "À valider", demandable: ["shots", "proto"] }];

test("a decision with nothing asked for the next step goes up as it is", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour une étape à venir/);
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});

test("what is asked for the next step goes up with the decision, and the block is empty again", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=ask-shots]")!.querySelectorAll("button")[1] as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=ask-proto]")!.querySelectorAll("button")[0] as HTMLButtonElement).click();
  await nextTick();
  const step = find("[data-test=ask-step]") as HTMLSelectElement;
  step.value = "validation";
  step.dispatchEvent(new Event("change"));
  await nextTick();
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "", ask: { to: "validation", required: ["shots"], optional: ["proto"] } }]);
  await Promise.resolve();
  assert.equal(find("[data-test=ask-summary]")!.textContent, "rien");
});

test("a pick taken back asks nothing: the decision goes up without a demand", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await nextTick();
  const buttons = () => find("[data-test=ask-shots]")!.querySelectorAll("button");
  (buttons()[1] as HTMLButtonElement).click();
  await nextTick();
  (buttons()[0] as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});
const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("a file dropped on a note goes up with the decision, and the note and its files are empty again", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  await drop(find("[data-test=composer]"));
  assert.equal(find("[data-test=chip]")!.textContent!.includes("photo.png"), true);
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "", files: [photo] }]);
  await new Promise((r) => setTimeout(r, 0));   // drawn again: the files are the note's, empty once chosen
  assert.equal(find("[data-test=chip]"), null);
});
