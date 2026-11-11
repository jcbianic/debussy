import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Ask from "./Ask.vue";

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }, { id: "plan", label: "Le plan" }];
const steps = [{ state: "build", label: "Construction", demandable: ["shots", "proto"] }, { state: "validation", label: "À valider", demandable: ["proto", "plan"] }];
const pressed = (find: (s: string) => Element | null, type: string) =>
  [...find(`[data-test=ask-${type}]`)!.querySelectorAll("button")].filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.textContent);
const offered = (findAll: (s: string) => Element[]) => findAll("[data-test^=ask-]:not([data-test=ask]):not([data-test=ask-step])").map((e) => e.getAttribute("data-test"));

test("each type the step makes demandable is offered with three states, none until it is picked", async () => {
  const { find } = await mount(Ask, { types, steps, form: { to: "build", picks: {} } });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour une étape à venir/);
  assert.deepEqual([...find("[data-test=ask-shots]")!.querySelectorAll("button")].map((b) => b.textContent), ["Non", "Facultatif", "Obligatoire"]);
  assert.deepEqual(pressed(find, "shots"), ["Non"]);
});

test("only the types the aimed step makes demandable are offered, and the form follows the step", async () => {
  const forms: { to: string; picks: Record<string, string> }[] = [];
  const { find, findAll, set } = await mount(Ask, { types, steps, form: { to: "", picks: {} }, "onUpdate:form": (f: never) => forms.push(f) });
  assert.deepEqual(forms.at(-1), { to: "build", picks: {} });   // no step aimed at yet: the first one
  assert.deepEqual(offered(findAll), ["ask-shots", "ask-proto"]);
  await set({ form: { to: "validation", picks: {} } });
  assert.deepEqual(offered(findAll), ["ask-proto", "ask-plan"]);
  assert.deepEqual([...(find("[data-test=ask-step]") as HTMLSelectElement).options].map((o) => [o.value, o.textContent]), [["build", "Construction"], ["validation", "À valider"]]);
});

test("a pick goes up as the page's form, the others kept", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, steps, form: { to: "build", picks: { proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.deepEqual(pressed(find, "proto"), ["Facultatif"]);
  (find("[data-test=ask-shots]")!.querySelectorAll("button")[2] as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { to: "build", picks: { proto: "optional", shots: "required" } });
  await set({ form: { to: "build", picks: { proto: "optional", shots: "required" } } });
  assert.deepEqual(pressed(find, "shots"), ["Obligatoire"]);
});

test("choosing another step drops what it does not make demandable, and keeps the rest", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, steps, form: { to: "build", picks: { shots: "required", proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  const select = find("[data-test=ask-step]") as HTMLSelectElement;
  select.value = "validation";
  select.dispatchEvent(new Event("change"));
  await set({ form: forms.at(-1) });
  assert.deepEqual(forms.at(-1), { to: "validation", picks: { proto: "optional" } });
});

test("a step that makes nothing demandable, or no step at all, offers nothing", async () => {
  const { find, set } = await mount(Ask, { types, steps: [{ state: "build", label: "Construction", demandable: [] }], form: { to: "", picks: {} } });
  assert.equal(find("[data-test=ask]"), null);
  await set({ steps: [] });
  assert.equal(find("[data-test=ask]"), null);
});

test("a card type that declares no artifact has nothing to ask", async () => {
  const { find } = await mount(Ask, { types: [], steps, form: { to: "", picks: {} } });
  assert.equal(find("[data-test=ask]"), null);
});
