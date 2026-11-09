import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import NewCard from "./NewCard.vue";

const fill = async (el: Element | null, value: string) => {
  (el as HTMLInputElement).value = value;
  el!.dispatchEvent(new Event("input"));
  await nextTick();
};

test("a card's form updates the page's model, field by field, and is sent once it has a title", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(NewCard, {
    busy: false, error: "", open: true, form: { title: "", brief: "", type: "" }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);   // no title, nothing to send
  await fill(find("[data-test=board-new-card-title]"), "Le tableau");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "", type: "" });
  await set({ form: { title: "Le tableau", brief: "", type: "" } });
  await fill(find("[data-test=board-new-card-brief]"), "Une page.");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "Une page.", type: "" });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(NewCard, { busy: false, error: "titre trop long", open: true, form: { title: "x", brief: "", type: "" } });
  assert.equal(find("[role=alert]")!.textContent, "titre trop long");
});

test("a board with several card types offers them, the first being the default", async () => {
  const forms: unknown[] = [];
  const types = [{ id: "idea", label: "Idée" }, { id: "fix", label: "Correction" }].map((x) => ({ ...x, artifacts: [], decisions: [], journal: [], orchestrator: null }));
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "" }, types: types.slice(0, 1) });
  assert.equal(find("[data-test=board-new-card-type]"), null); // one type: nothing to choose
  await set({ types, "onUpdate:form": (f: unknown) => forms.push(f) });
  const select = find("[data-test=board-new-card-type]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => [o.value, o.textContent]), [["", "Idée"], ["fix", "Correction"]]);
  select.value = "fix";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { title: "", brief: "", type: "fix" });
});

test("the form says in which state the card is born", async () => {
  const { find, set } = await mount(NewCard, { busy: false, error: "", open: true, form: { title: "", brief: "", type: "" }, born: "Cadrage" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « Cadrage »/);
  await set({ born: "" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /état de naissance du board/);
});
