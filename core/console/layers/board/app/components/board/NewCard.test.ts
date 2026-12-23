import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import NewCard from "./NewCard.vue";

const ASK = { to: "", picks: {} };
const fill = async (el: Element | null, value: string) => {
  (el as HTMLInputElement).value = value;
  el!.dispatchEvent(new Event("input"));
  await nextTick();
};

test("a card's form updates the page's model, field by field, and is sent once it has a title", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(NewCard, {
    busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  assert.equal(send.textContent!.trim(), "Créer la carte");
  await fill(find("[data-test=board-new-card-title]"), "Le tableau");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "", type: "", files: [], ask: ASK });
  await set({ form: { title: "Le tableau", brief: "", type: "", files: [], ask: ASK } });
  assert.equal(send.disabled, false);
  await fill(find("[data-test=board-new-card-brief]"), "Une page.");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "Une page.", type: "", files: [], ask: ASK });
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "titre trop long", open: true, form: { title: "x", brief: "", type: "", files: [], ask: ASK } });
  assert.equal(find("[role=alert]")!.textContent, "titre trop long");
});

test("a board with several card types offers them, the first being the default", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée" }, { id: "fix", label: "Correction" }].map((x) => ({ ...x, artifacts: [], decisions: [], journal: [], handler: null }));
  const { find, findAll, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK }, types: types.slice(0, 1) });
  assert.equal(find("[data-test=board-new-card-type]"), null);
  await set({ types, "onUpdate:form": (f: unknown) => forms.push(f) });
  const tabs = () => findAll("[data-test=board-new-card-type] button");
  assert.deepEqual(tabs().map((b) => b.textContent), ["Idée", "Correction"]);
  assert.deepEqual(tabs().map((b) => b.getAttribute("aria-pressed")), ["true", "false"]);
  assert.equal(find("[data-test=board-new-card-type]")!.getAttribute("aria-label"), "Type");
  (tabs()[1] as HTMLButtonElement).click();
  assert.deepEqual(forms.find((f) => (f as { type: string }).type), { title: "", brief: "", type: "fix", files: [], ask: ASK });
  await set({ form: { title: "", brief: "", type: "fix", files: [], ask: ASK } });
  assert.deepEqual(tabs().map((b) => b.getAttribute("aria-pressed")), ["false", "true"]);
});

test("the card's type comes before what is asked", async () => {
  const types = [{ id: "idea", label: "Idée" }, { id: "fix", label: "Correction" }].map((x) => ({ ...x, artifacts: [], decisions: [], journal: [], handler: null }));
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK }, types });
  assert.ok(find("[data-test=board-new-card-type]")!.compareDocumentPosition(find("[data-test=board-new-card-brief]")!) & Node.DOCUMENT_POSITION_FOLLOWING);
});

test("the form says in which state the card is born", async () => {
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK }, born: "Cadrage" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « Cadrage »/);
  await set({ born: "" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /état de naissance du board/);
});

test("a state with no label of its own is never said by its id", async () => {
  const state = (label: string) => ({ id: "framing", label, start: true, demandable: [] });
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK }, states: [state("framing")], born: "framing" });
  const help = () => find("[data-label=Titre]")!.getAttribute("help")!;
  assert.match(help(), /état de naissance du board/);
  assert.doesNotMatch(help(), /framing/);
  await set({ states: [state("Cadrage")], born: "Cadrage" });
  assert.match(help(), /dans l'état « Cadrage »/);
});

const STATES = [
  { id: "idea", label: "Idée", start: true, demandable: [] },
  { id: "build", label: "Construction", demandable: ["proto", "shots"] },
  { id: "review", label: "Revue", demandable: ["shots"] },
  { id: "done", label: "Livrée", demandable: [] },
].map((s) => ({ start: false, sources: null, when: "", end: "", fold: false, steward: null, ...s }));
const ARTIFACTS = [{ id: "proto", label: "Le prototype" }, { id: "shots", label: "Les captures" }, { id: "plan", label: "Le plan" }];
const idea = { id: "idea", label: "Idée", states: ["idea", "build", "review", "done"], birth: "idea", artifacts: ARTIFACTS, decisions: [], journal: [], handler: null };
const asks = (find: (s: string) => Element | null) => ["proto", "shots", "plan"].filter((t) => find(`[data-test=ask-${t}]`));

test("the step after the card's birth is implicit: what it makes demandable is offered at once, with no fold and no step choice", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", files: [], ask: { to: "", picks: {} } }, types: [idea], states: STATES, "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.deepEqual(asks(find), ["proto", "shots"]);
  assert.equal(find("[data-test=ask-toggle]"), null);
  assert.equal(find("[data-test=ask-step]"), null);
  assert.equal(find("[data-test=ask-label]")!.textContent, "À demander");
  assert.match(find("[data-test=ask-help]")!.textContent!, /Construction/);
  assert.equal((forms[0] as { ask: { to: string } }).ask.to, "build");
  await set({ form: { title: "x", brief: "", type: "", files: [], ask: { to: "build", picks: {} } } });
  (find("[data-test=ask-proto]")!.querySelectorAll("button")[0] as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { title: "x", brief: "", type: "", files: [], ask: { to: "build", picks: { proto: "optional" } } });
  (find("[data-test=ask-proto] input") as HTMLInputElement).click();
  assert.deepEqual(forms.at(-1), { title: "x", brief: "", type: "", files: [], ask: { to: "build", picks: { proto: "required" } } });
});

test("the implicit step is the first of the card type's path after its birth, not the board's", async () => {
  const late = { ...idea, id: "late", states: ["idea", "review", "done"] };
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "late", files: [], ask: ASK }, types: [idea, late], states: STATES });
  assert.deepEqual(asks(find), ["shots"]);
  assert.match(find("[data-test=ask-help]")!.textContent!, /Revue/);
  assert.equal(find("[data-test=ask-step]"), null);
});

test("a form aimed at a farther step is brought back to the first, keeping what it still makes demandable", async () => {
  const forms: unknown[] = [];
  await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", files: [], ask: { to: "review", picks: { shots: "optional" } } }, types: [idea], states: STATES, "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.deepEqual((forms.at(-1) as { ask: unknown }).ask, { to: "build", picks: { shots: "optional" } });
});

test("a card type whose path has no demandable step after its birth offers no demand", async () => {
  const large = { ...idea, id: "large", states: ["idea", "done"] };
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "large", files: [], ask: ASK }, types: [idea, large], states: STATES });
  assert.equal(find("[data-test=ask]"), null);
});

test("a board whose states make nothing demandable offers no demand", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", files: [], ask: ASK }, types: [idea], states: STATES.map((s) => ({ ...s, demandable: [] })) });
  assert.equal(find("[data-test=ask]"), null);
});

test("a board whose card type declares no artifact offers no demand", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", files: [], ask: ASK } });
  assert.equal(find("[data-test=ask]"), null);
});

test("what was asked is forgotten when the card's type changes: the other type may not declare it", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée", artifacts: [{ id: "proto", label: "Le prototype" }] }, { id: "fix", label: "Correction", artifacts: [{ id: "patch", label: "Le correctif" }] }]
    .map((x) => ({ ...x, states: ["idea", "build"], birth: "idea", decisions: [], journal: [], handler: null }));
  const { findAll } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", files: [], ask: { to: "build", picks: { proto: "required" } } }, types, states: STATES, "onUpdate:form": (f: unknown) => forms.push(f) });
  (findAll("[data-test=board-new-card-type] button")[1] as HTMLButtonElement).click();
  assert.deepEqual(forms.find((f) => (f as { type: string }).type), { title: "x", brief: "", type: "fix", files: [], ask: ASK });
});

test("a request's form takes its words from the page: its trigger and its title", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "", open: false, form: { title: "", brief: "", type: "", files: [], ask: ASK }, trigger: "Nouvelle requête", title: "Nouvelle requête" });
  assert.match(find("[data-test=board-new-card]")!.textContent!, /Nouvelle requête/);
  assert.doesNotMatch(find("[data-test=board-new-card]")!.textContent!, /Nouvelle carte/);
});

test("what is asked comes first and takes the focus, the title follows and says it may be left empty, and what is asked alone is enough", async () => {
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK } });
  const brief = find("[data-test=board-new-card-brief]")!;
  const title = find("[data-test=board-new-card-title]")!;
  assert.ok(brief.compareDocumentPosition(title) & Node.DOCUMENT_POSITION_FOLLOWING);
  assert.ok(brief.hasAttribute("autofocus") && !title.hasAttribute("autofocus"));
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /Laissez vide : l'agent proposera un titre/);
  assert.equal(find("[data-label=Titre]")!.hasAttribute("required"), false);
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  await set({ form: { title: "", brief: "Une page.", type: "", files: [], ask: ASK } });
  assert.equal(send.disabled, false);
});

test("what is asked is the common field in form mode: Enter breaks the line, Ctrl+Enter sends the form once it is ready", async () => {
  const chord = (el: Element, init: KeyboardEventInit) => el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...init }));
  const empty = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", files: [], ask: ASK } });
  assert.ok(empty.find("[data-test=composer][data-mode=form]"));
  chord(empty.find("[data-test=board-new-card-brief]")!, { ctrlKey: true });
  assert.equal(empty.emitted.submit, undefined, "not ready: nothing leaves");
  const ready = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "Une page.", type: "", files: [], ask: ASK } });
  assert.equal(chord(ready.find("[data-test=board-new-card-brief]")!, {}), true, "Enter is left to the line break");
  chord(ready.find("[data-test=board-new-card-brief]")!, { ctrlKey: true });
  assert.deepEqual(ready.emitted.submit, [[]]);
});

test("what is asked takes files: chips under the field, each removable, written to the form's files", async () => {
  const forms: Array<{ files: File[] }> = [];
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, findAll } = await mount(NewCard, {
    busy: false, error: "", open: true, form: { title: "", brief: "Voir", type: "", files: [photo], ask: ASK }, "onUpdate:form": (f: { files: File[] }) => forms.push(f),
  });
  assert.deepEqual(findAll("[data-test=chip]").map((c) => c.textContent!.trim()), ["photo.png"]);
  (find("[data-test=chip-remove]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(forms.at(-1)!.files, []);
});

test("353:C1 what the page puts in the slot `last` comes after what is asked; 353:C2 another type empties the tuning, which is another agent's", async () => {
  const forms: Record<string, unknown>[] = [];
  const types = [{ id: "work", label: "Travail", artifacts: [], decisions: [], journal: [], handler: null }, { id: "quick", label: "Rapide", artifacts: [], decisions: [], journal: [], handler: null }];
  const { find, findAll } = await mount(NewCard, {
    busy: false, error: "", open: true, types, form: { title: "", brief: "", type: "", files: [], ask: ASK, tuning: { model: "sonnet" } }, "onUpdate:form": (f: Record<string, unknown>) => forms.push(f),
  }, { last: () => "LAST" });
  const body = find("form")!.textContent!; assert.ok(body.includes("LAST") && body.indexOf("LAST") > body.indexOf("À demander"), body);
  (findAll("[data-test=board-new-card-type] button")[1] as HTMLElement).click();
  const changed = forms.find((f) => f.type)!;
  assert.equal(changed.type, "quick");
  assert.equal("tuning" in changed, false);
});
