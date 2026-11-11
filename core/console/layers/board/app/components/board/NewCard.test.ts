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
    busy: false, error: "", open: true, form: { title: "", brief: "", type: "", ask: ASK }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);   // no title, nothing to send
  await fill(find("[data-test=board-new-card-title]"), "Le tableau");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "", type: "", ask: ASK });
  await set({ form: { title: "Le tableau", brief: "", type: "", ask: ASK } });
  await fill(find("[data-test=board-new-card-brief]"), "Une page.");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "Une page.", type: "", ask: ASK });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "titre trop long", open: true, form: { title: "x", brief: "", type: "", ask: ASK } });
  assert.equal(find("[role=alert]")!.textContent, "titre trop long");
});

test("a board with several card types offers them, the first being the default", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée" }, { id: "fix", label: "Correction" }].map((x) => ({ ...x, artifacts: [], decisions: [], journal: [], orchestrator: null }));
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", ask: ASK }, types: types.slice(0, 1) });
  assert.equal(find("[data-test=board-new-card-type]"), null); // one type: nothing to choose
  await set({ types, "onUpdate:form": (f: unknown) => forms.push(f) });
  const select = find("[data-test=board-new-card-type]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => [o.value, o.textContent]), [["", "Idée"], ["fix", "Correction"]]);
  select.value = "fix";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { title: "", brief: "", type: "fix", ask: ASK });
});

test("the form says in which state the card is born", async () => {
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "", ask: ASK }, born: "Cadrage" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « Cadrage »/);
  await set({ born: "" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /état de naissance du board/);
});

test("the types of artifact the card's type declares can be asked for its next step, and the pick goes up in the form", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée", artifacts: [{ id: "proto", label: "Le prototype" }], decisions: [], journal: [], orchestrator: null }];
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", ask: ASK }, types, "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour l'étape suivante/);
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await nextTick();
  assert.match(find("[data-test=ask]")!.textContent!, /Le prototype/);
  (find("[data-test=ask-proto]")!.querySelectorAll("button")[0] as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { title: "x", brief: "", type: "", ask: { to: "", picks: { proto: "optional" } } });
});

test("a board whose card type declares no artifact offers no demand", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", ask: ASK } });
  assert.equal(find("[data-test=ask]"), null);
});

test("what was asked is forgotten when the card's type changes: the other type may not declare it", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée", artifacts: [{ id: "proto", label: "Le prototype" }] }, { id: "fix", label: "Correction", artifacts: [{ id: "patch", label: "Le correctif" }] }]
    .map((x) => ({ ...x, decisions: [], journal: [], orchestrator: null }));
  const { find } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "x", brief: "", type: "", ask: { to: "", picks: { proto: "required" } } }, types, "onUpdate:form": (f: unknown) => forms.push(f) });
  const select = find("[data-test=board-new-card-type]") as HTMLSelectElement;
  select.value = "fix";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { title: "x", brief: "", type: "fix", ask: ASK });
});

test("a request's form takes its words from the page: its trigger and its title", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "", open: false, form: { title: "", brief: "", type: "", ask: ASK }, trigger: "Nouvelle requête", title: "Nouvelle requête" });
  assert.match(find("[data-test=board-new-card]")!.textContent!, /Nouvelle requête/);
  assert.doesNotMatch(find("[data-test=board-new-card]")!.textContent!, /Nouvelle carte/);
});
