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
    types: [], busy: false, error: "", open: true, form: { title: "", brief: "", type: "" }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);   // no title, nothing to send
  await fill(find("[data-test=board-new-card-title]"), "Le tableau");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "", type: "" });
  await set({ form: { title: "Le tableau", brief: "", type: "" } });
  await fill(find("[data-test=board-new-card-brief]"), "Une page.");
  assert.deepEqual(forms.at(-1), { title: "Le tableau", brief: "Une page.", type: "" });
  assert.equal(find("[data-test=board-new-card-type]"), null);   // one type at most: nothing to choose
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(NewCard, { types: [], busy: false, error: "titre trop long", open: true, form: { title: "x", brief: "", type: "" } });
  assert.equal(find("[role=alert]")!.textContent, "titre trop long");
});

test("with several types, the card's type is chosen, the first by default", async () => {
  const forms: unknown[] = [];
  const type = (id: string, label: string) => ({ id, label, description: "", states: ["todo", "done"], birth: "todo", sources: {}, success: ["done"], failure: [] });
  const { find } = await mount(NewCard, {
    types: [type("rapide", "Rapide"), type("analyse", "Analyse")], busy: false, error: "", open: true,
    form: { title: "T", brief: "", type: "" }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const pick = find("[data-test=board-new-card-type]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => [o.value, o.textContent]), [["", "Rapide — todo → done"], ["analyse", "Analyse — todo → done"]]);
  pick.value = "analyse";
  pick.dispatchEvent(new Event("change"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { title: "T", brief: "", type: "analyse" });
});
