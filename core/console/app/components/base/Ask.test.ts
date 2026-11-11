import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import Ask from "./Ask.vue";

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }];
const steps = [{ state: "build", label: "Construction" }, { state: "validation", label: "À valider" }];
const unfold = async (find: (s: string) => Element | null) => { (find("[data-test=ask-toggle]") as HTMLButtonElement).click(); await nextTick(); };
const buttons = (find: (s: string) => Element | null, type: string) => [...find(`[data-test=ask-${type}]`)!.querySelectorAll("button")] as HTMLButtonElement[];

test("it is folded by default, a line saying what is asked", async () => {
  const { find, set } = await mount(Ask, { types, steps, form: { to: "", picks: {} } });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour l'étape suivante/);
  assert.equal(find("[data-test=ask-summary]")!.textContent, "rien");
  assert.equal(find("[data-test=ask-shots]"), null);
  assert.equal(find("[data-test=ask-step]"), null);
  await set({ form: { to: "", picks: { shots: "required", proto: "optional" } } });
  assert.equal(find("[data-test=ask-summary]")!.textContent, "1 facultatif, 1 obligatoire");
});

test("unfolded, each type is a chip that says its state, none until it is picked", async () => {
  const { find } = await mount(Ask, { types, form: { to: "", picks: { proto: "optional" } } });
  await unfold(find);
  assert.equal(find("[data-test=ask-shots]")!.getAttribute("data-how"), "");
  assert.equal(find("[data-test=ask-proto]")!.getAttribute("data-how"), "optional");
  assert.equal(buttons(find, "shots")[0]!.textContent, "Les captures");
});

test("the chip toggles none and optional; the padlock toggles required; the others are kept", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, form: { to: "", picks: { proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  await unfold(find);
  buttons(find, "shots")[0]!.click();
  assert.deepEqual(forms.at(-1), { to: "", picks: { proto: "optional", shots: "optional" } });
  buttons(find, "shots")[1]!.click();   // the padlock, from none: required
  assert.deepEqual(forms.at(-1), { to: "", picks: { proto: "optional", shots: "required" } });
  await set({ form: { to: "", picks: { proto: "optional", shots: "required" } } });
  assert.equal(buttons(find, "shots")[1]!.getAttribute("aria-pressed"), "true");
  buttons(find, "shots")[1]!.click();   // the padlock again: back to optional
  assert.deepEqual(forms.at(-1), { to: "", picks: { proto: "optional", shots: "optional" } });
  buttons(find, "shots")[0]!.click();   // the chip of a required type: none
  assert.deepEqual(forms.at(-1), { to: "", picks: { proto: "optional", shots: "" } });
});

test("the step is chosen only where steps are given, the next one being the default", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, form: { to: "", picks: {} }, "onUpdate:form": (f: unknown) => forms.push(f) });
  await unfold(find);
  assert.equal(find("[data-test=ask-step]"), null);
  await set({ steps });
  const select = find("[data-test=ask-step]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => [o.value, o.textContent]), [["", "l'étape suivante"], ["build", "Construction"], ["validation", "À valider"]]);
  select.value = "validation";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { to: "validation", picks: {} });
});

test("a card type that declares no artifact has nothing to ask", async () => {
  const { find } = await mount(Ask, { types: [], form: { to: "", picks: {} } });
  assert.equal(find("[data-test=ask]"), null);
});
