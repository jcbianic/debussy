import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, GROUPS } from "../../../test/fixtures.ts";
import Decisions from "./Decisions.vue";

const BASE = { decisions: [AWAITED], busy: false, failure: "", groups: GROUPS, viewing: "demo" };
const toggle = (find: (s: string) => Element | null) => find("[data-test=card-decision-toggle]") as HTMLButtonElement;
const type = async (el: Element, text: string) => {
  (el as HTMLTextAreaElement).value = text;
  el.dispatchEvent(new Event("input"));
  await nextTick();
  await nextTick();
};

test("at rest it is one line: the decision's name, the piece it is taken on, the options; the rest is folded", async () => {
  const { find, findAll } = await mount(Decisions, { ...BASE, open: false });
  const bar = find("[data-test=card-decision-bar]")!;
  assert.equal(toggle(find).getAttribute("aria-expanded"), "false");
  assert.equal(toggle(find).textContent!.trim(), "Validation");
  assert.equal(find("[data-test=card-decision-on]")!.textContent!.trim(), "sur La démo v1");
  assert.equal(bar.querySelectorAll("[data-test^=card-option-validation-]").length, 2);   // the options are on the line
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  assert.ok(find("[data-test=card-decision-body]")!.hasAttribute("inert"), "folded: nothing in it is reachable");
  assert.equal(findAll("[data-test=card-note-validation]").length, 0);   // no note field before an option asks for it
});

test("unfolded, it says the piece: version, when and by whom it was deposited, since when it waits; the buttons have not moved", async () => {
  const { find, set } = await mount(Decisions, { ...BASE, open: false });
  const before = find("[data-test=card-decision-bar]")!.contains(find("[data-test=card-option-validation-ok]"));
  await set({ open: true });
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "true");
  assert.ok(!find("[data-test=card-decision-body]")!.hasAttribute("inert"));
  assert.ok(before && find("[data-test=card-decision-bar]")!.contains(find("[data-test=card-option-validation-ok]")));
  assert.match(find("[data-test=card-decision-deposit]")!.textContent!, /Déposée le .* par card-1/);
  assert.match(find("[data-test=card-decision-since]")!.textContent!, /attendue depuis 1 h 12/);
  assert.doesNotMatch(find("[data-test=card-decisions]")!.textContent!, /du Directeur/);   // every decision is his (ADR 0065)
});

test("it is unfolded by default; a click on the title, or on the band's ground, folds it and unfolds it, but not a click on an option", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  const open = () => find("[data-test=card-decisions]")!.getAttribute("data-open");
  assert.equal(open(), "true");
  toggle(find).click();
  await nextTick();
  assert.equal(open(), "false");
  assert.deepEqual(emitted["update:open"]?.at(-1), [false]);
  (find("[data-test=card-decision-bar]") as HTMLElement).click();   // its ground
  await nextTick();
  assert.equal(open(), "true");
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(open(), "true", "an option decides, it does not fold");
  (find("[data-test=card-decisions]") as HTMLElement).click();   // the band's own margin, around its line
  await nextTick();
  assert.equal(open(), "false", "a click in the margin is a click on the band");
  (find(".card-decision") as HTMLElement).click();
  await nextTick();
  assert.equal(open(), "true");
});

test("Échap folds it and puts the focus back on the title", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  find("[data-test=card-option-validation-ok]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await nextTick();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  assert.equal(document.activeElement, toggle(find));
});

test("the piece's « Ouvrir » is offered when the reading shows another piece, and opens its tab", async () => {
  const { find, emitted, set } = await mount(Decisions, { ...BASE });
  assert.equal(find("[data-test=card-decision-open]"), null);   // already reading it
  await set({ viewing: "framing" });
  (find("[data-test=card-decision-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), ["demo"]);
});

test("a decision that names no deposit says on what it is taken, in words", async () => {
  const { find } = await mount(Decisions, { ...BASE, decisions: [{ ...AWAITED, deposits: [], since: "" }] });
  assert.equal(find("[data-test=card-decision-on]")!.textContent!.trim(), "sur demo");
  assert.equal(find("[data-test=card-decision-deposit]"), null);
});

test("an option without a note goes up at once, as it is", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, open: false });
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});

test("an option that asks for a note is not disabled: it opens the note, which goes up with Envoyer once it is written; Annuler takes the field away", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  const fix = find("[data-test=card-option-validation-fix]") as HTMLButtonElement;
  assert.ok(!fix.disabled);
  assert.equal(fix.dataset.note, "true");
  fix.click();
  await nextTick();
  assert.equal(emitted.decide?.length ?? 0, 0, "nothing goes up before the note");
  const send = () => find("[data-test=card-note-send-validation]") as HTMLButtonElement;
  assert.ok(send().disabled, "Envoyer waits for a note");
  await type(find("[data-test=card-note-validation]")!, "Trop lent.");
  assert.ok(!send().disabled);
  send().click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
  await nextTick();
  assert.equal(find("[data-test=card-note-validation]"), null, "sent: the field is gone");
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=card-note-cancel-validation]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find("[data-test=card-note-validation]"), null, "Annuler: the field is gone");
  assert.equal(emitted.decide?.length ?? 0, 1);
});

test("choosing an option that asks for a note unfolds the band, and the note typed is kept when it is folded", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  toggle(find).click();   // folded
  await nextTick();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "true");
  await type(find("[data-test=card-note-validation]")!, "Trop lent.");
  toggle(find).click();
  await nextTick();
  toggle(find).click();
  await nextTick();
  assert.equal((find("[data-test=card-note-validation]") as HTMLTextAreaElement).value, "Trop lent.");
});

test("the main button is the green option, until one that asks for a note is chosen", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  const solid = (id: string) => find(`[data-test=card-option-validation-${id}]`)!.getAttribute("variant") === "solid";
  assert.ok(solid("ok") && !solid("fix"));
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  await nextTick();
  assert.ok(solid("fix") && !solid("ok"));
});

const chord = (el: Element) => el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));

test("the note is the common field in form mode: Ctrl+Enter sends it, once it is written", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  await nextTick();
  assert.ok(find("[data-test=composer][data-mode=form]"));
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  chord(note);
  assert.equal(emitted.decide?.length ?? 0, 0);   // empty: not yet
  await type(note, "Trop lent.");
  chord(note);
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
});

test("the consequences are a button, folded by default; opened, they say what each option does", async () => {
  const { find, emitted, unmount } = await mount(Decisions, { ...BASE });
  const button = () => find("[data-test=card-consequences-toggle]") as HTMLButtonElement;
  assert.equal(button().getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=card-consequences]"), null);
  assert.ok(find("[data-test=card-decision-piece]")!.contains(button()), "on the piece's line");
  button().click();
  await nextTick();
  assert.deepEqual(emitted["update:consequences"]?.at(-1), [true]);
  assert.equal(button().getAttribute("aria-expanded"), "true");
  const text = find("[data-test=card-consequences]")!.textContent!;
  assert.match(text, /Validé.*Ouvre la suite\. Note facultative\./);
  assert.match(text, /Corriger.*Renvoie au handler avec la note.*redemandé après un nouveau dépôt\. Note requise\./);
  unmount();
  const again = await mount(Decisions, { ...BASE, consequences: true });   // the page holds it, in a session cookie: it comes back open
  assert.ok(again.find("[data-test=card-consequences]"));
});

test("the consequence of the green option names the stage the course says it opens; the other one says what it always says", async () => {
  const { find } = await mount(Decisions, { ...BASE, consequences: true, opens: { validation: "Atterrissage" } });
  const text = find("[data-test=card-consequences]")!.textContent!;
  assert.match(text, /Validé.*Ouvre l'étape « Atterrissage »\. Note facultative\./);
  assert.match(text, /Corriger.*Renvoie au handler/);
});

test("the consequence of the green option of the decision that opens the stage the card is in says where the way goes on, or nothing of the way", async () => {
  const text = (lands: string) => mount(Decisions, { ...BASE, consequences: true, lands: { validation: lands } }).then(({ find }) => find("[data-test=card-consequences]")!.textContent!);
  assert.match(await text("Atterrissage"), /Validé.*Valide ; la suite part à « Atterrissage »\. Note facultative\./);
  const bare = await text("");
  assert.match(bare, /Validé.*Note facultative\./);
  assert.doesNotMatch(bare, /Ouvre/);
});

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }];
const steps = [{ state: "validation", label: "À valider", demandable: ["shots", "proto"] }];

test("what is asked for a coming step stays offered on its folded line, in the band unfolded", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour une étape à venir/);
  assert.ok(find("[data-test=card-decision-body]")!.contains(find("[data-test=ask]")));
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

test("a file dropped on a note goes up with the decision, and the note's files are empty again", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  await nextTick();
  await drop(find("[data-test=composer]"));
  assert.equal(find("[data-test=chip]")!.textContent!.includes("photo.png"), true);
  await type(find("[data-test=card-note-validation]")!, "Voir la capture.");
  (find("[data-test=card-note-send-validation]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Voir la capture.", files: [photo] }]);
});

test("several decisions awaited: each keeps its own line, with its own options and note", async () => {
  const other = { ...AWAITED, id: "release", label: "Mise en production", deposits: [], on: ["demo"], since: "" };
  const { find, findAll, emitted } = await mount(Decisions, { ...BASE, decisions: [AWAITED, other] });
  assert.equal(findAll("[data-test=card-decision-bar]").length, 2);
  (find("[data-test=card-option-release-fix]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find("[data-test=card-note-validation]"), null);
  await type(find("[data-test=card-note-release]")!, "Pas maintenant.");
  (find("[data-test=card-note-send-release]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "release", option: "fix", note: "Pas maintenant." }]);
});

test("a failure is said under the decisions", async () => {
  const { find } = await mount(Decisions, { ...BASE, failure: "refusé" });
  assert.match(find("[data-test=card-decisions]")!.textContent!, /refusé/);
});
