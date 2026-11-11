import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Ask from "./Ask.vue";

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }];
const steps = [{ state: "build", label: "Construction" }, { state: "validation", label: "À valider" }];
const pressed = (find: (s: string) => Element | null, type: string) =>
  [...find(`[data-test=ask-${type}]`)!.querySelectorAll("button")].filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.textContent);

test("each type is offered with three states, none until it is picked", async () => {
  const { find } = await mount(Ask, { types, form: { to: "", picks: {} } });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour l'étape suivante/);
  assert.deepEqual([...find("[data-test=ask-shots]")!.querySelectorAll("button")].map((b) => b.textContent), ["Non", "Facultatif", "Obligatoire"]);
  assert.deepEqual(pressed(find, "shots"), ["Non"]);
});

test("a pick goes up as the page's form, the others kept", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, form: { to: "", picks: { proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.deepEqual(pressed(find, "proto"), ["Facultatif"]);
  (find("[data-test=ask-shots]")!.querySelectorAll("button")[2] as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { to: "", picks: { proto: "optional", shots: "required" } });
  await set({ form: { to: "", picks: { proto: "optional", shots: "required" } } });
  assert.deepEqual(pressed(find, "shots"), ["Obligatoire"]);
});

test("the step is chosen only where steps are given, the next one being the default", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, form: { to: "", picks: {} }, "onUpdate:form": (f: unknown) => forms.push(f) });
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
