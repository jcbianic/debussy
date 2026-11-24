import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Ask from "./Ask.vue";

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }, { id: "plan", label: "Le plan" }];
const steps = [{ state: "build", label: "Construction", demandable: ["shots", "proto"] }, { state: "validation", label: "À valider", demandable: ["proto", "plan"] }];
const unfold = async (find: (s: string) => Element | null) => { (find("[data-test=ask-toggle]") as HTMLButtonElement).click(); await nextTick(); };
const buttons = (find: (s: string) => Element | null, type: string) => [...find(`[data-test=ask-${type}]`)!.querySelectorAll("button")] as HTMLButtonElement[];
const offered = (findAll: (s: string) => Element[]) => findAll("[data-test^=ask-]:not([data-test=ask]):not([data-test=ask-step]):not([data-test=ask-toggle]):not([data-test=ask-summary])").map((e) => e.getAttribute("data-test"));

test("it is folded by default, a line saying what is asked", async () => {
  const { find, set } = await mount(Ask, { types, steps, form: { to: "build", picks: {} } });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour une étape à venir/);
  assert.equal(find("[data-test=ask-summary]")!.textContent, "rien");
  assert.equal(find("[data-test=ask-shots]"), null);
  assert.equal(find("[data-test=ask-step]"), null);
  await set({ form: { to: "build", picks: { shots: "required", proto: "optional" } } });
  assert.equal(find("[data-test=ask-summary]")!.textContent, "1 facultatif, 1 obligatoire");
});

test("the summary counts in the singular or the plural of the language, at 0, 1 and 2", async () => {
  const wide = [...types, { id: "extra", label: "Un autre" }];
  const steps2 = [{ state: "build", label: "Construction", demandable: ["shots", "proto", "extra"] }];
  const summary = async (picks: Record<string, string>) => (await mount(Ask, { types: wide, steps: steps2, form: { to: "build", picks } })).find("[data-test=ask-summary]")!.textContent;
  assert.equal(await summary({}), "rien");
  assert.equal(await summary({ shots: "optional" }), "1 facultatif");
  assert.equal(await summary({ shots: "optional", proto: "optional", extra: "required" }), "2 facultatifs, 1 obligatoire");
  assert.equal(await summary({ shots: "required", proto: "required" }), "2 obligatoires");
  await inLanguage("en", async () => {
    assert.equal(await summary({ shots: "optional" }), "1 optional");
    assert.equal(await summary({ shots: "optional", proto: "optional", extra: "required" }), "2 optional, 1 required");
    assert.equal(await summary({ shots: "required", proto: "required" }), "2 required");
  });
});

test("unfolded, each type the step makes demandable is a chip that says its state, none until it is picked", async () => {
  const { find } = await mount(Ask, { types, steps, form: { to: "build", picks: { proto: "optional" } } });
  await unfold(find);
  assert.equal(find("[data-test=ask-shots]")!.getAttribute("data-how"), "");
  assert.equal(find("[data-test=ask-proto]")!.getAttribute("data-how"), "optional");
  assert.equal(buttons(find, "shots")[0]!.textContent, "Les captures");
});

test("the chip toggles none and optional; the padlock toggles required; the others are kept", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, steps, form: { to: "build", picks: { proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  await unfold(find);
  buttons(find, "shots")[0]!.click();
  assert.deepEqual(forms.at(-1), { to: "build", picks: { proto: "optional", shots: "optional" } });
  buttons(find, "shots")[1]!.click();   // the padlock, from none: required
  assert.deepEqual(forms.at(-1), { to: "build", picks: { proto: "optional", shots: "required" } });
  await set({ form: { to: "build", picks: { proto: "optional", shots: "required" } } });
  assert.equal(buttons(find, "shots")[1]!.getAttribute("aria-pressed"), "true");
  buttons(find, "shots")[1]!.click();   // the padlock again: back to optional
  assert.deepEqual(forms.at(-1), { to: "build", picks: { proto: "optional", shots: "optional" } });
  buttons(find, "shots")[0]!.click();   // the chip of a required type: none
  assert.deepEqual(forms.at(-1), { to: "build", picks: { proto: "optional", shots: "" } });
});

test("only the types the aimed step makes demandable are offered, and the form follows the step", async () => {
  const forms: { to: string; picks: Record<string, string> }[] = [];
  const { find, findAll, set } = await mount(Ask, { types, steps, form: { to: "", picks: {} }, "onUpdate:form": (f: never) => forms.push(f) });
  assert.deepEqual(forms.at(-1), { to: "build", picks: {} });   // no step aimed at yet: the first one
  await unfold(find);
  assert.deepEqual(offered(findAll), ["ask-shots", "ask-proto"]);
  await set({ form: { to: "validation", picks: {} } });
  assert.deepEqual(offered(findAll), ["ask-proto", "ask-plan"]);
  assert.deepEqual([...(find("[data-test=ask-step]") as HTMLSelectElement).options].map((o) => [o.value, o.textContent]), [["build", "Construction"], ["validation", "À valider"]]);
});

test("choosing another step drops what it does not make demandable, and keeps the rest", async () => {
  const forms: unknown[] = [];
  const { find, set } = await mount(Ask, { types, steps, form: { to: "build", picks: { shots: "required", proto: "optional" } }, "onUpdate:form": (f: unknown) => forms.push(f) });
  await unfold(find);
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

test("flat: no fold, no summary, no step choice; the chips are there at once and the form aims at the first step", async () => {
  const forms: unknown[] = [];
  const { find } = await mount(Ask, { types, steps, flat: true, title: "À demander", form: { to: "", picks: {} }, "onUpdate:form": (f: unknown) => forms.push(f) });
  for (const gone of ["ask-toggle", "ask-summary", "ask-step"]) assert.equal(find(`[data-test=${gone}]`), null);
  assert.ok(find("[data-test=ask-shots]"));
  assert.ok(find("[data-test=ask-proto]"));
  assert.equal(find("[data-test=ask-label]")!.textContent, "À demander");
  assert.deepEqual(forms.at(-1), { to: "build", picks: {} });
});

test("flat: the help says the padlock requires it before the step, in the reader's language", async () => {
  const { find } = await mount(Ask, { types, steps, flat: true, form: { to: "build", picks: {} } });
  assert.equal(find("[data-test=ask-help]")!.textContent, "facultatif ; le cadenas l'exige avant « Construction »");
  await inLanguage("en", async () => {
    const en = await mount(Ask, { types, steps, flat: true, form: { to: "build", picks: {} } });
    assert.equal(en.find("[data-test=ask-help]")!.textContent, "optional; the padlock requires it before “Construction”");
  });
});

test("flat: the chips form a group named by the label and described by the help", async () => {
  const { find } = await mount(Ask, { types, steps, flat: true, form: { to: "build", picks: {} } });
  const group = find("[role=group][aria-labelledby]")!;
  assert.equal(group.getAttribute("aria-labelledby"), find("[data-test=ask-label]")!.id);
  assert.equal(group.getAttribute("aria-describedby"), find("[data-test=ask-help]")!.id);
  assert.ok(find("[data-test=ask-label]")!.id);
});

test("flat: the chip and the padlock do what they do folded", async () => {
  const forms: unknown[] = [];
  const { find } = await mount(Ask, { types, steps, flat: true, form: { to: "build", picks: {} }, "onUpdate:form": (f: unknown) => forms.push(f) });
  buttons(find, "shots")[0]!.click();
  assert.deepEqual(forms.at(-1), { to: "build", picks: { shots: "optional" } });
  buttons(find, "shots")[1]!.click();
  assert.deepEqual(forms.at(-1), { to: "build", picks: { shots: "required" } });
});

test("flat: a step that makes nothing demandable draws nothing", async () => {
  const { find } = await mount(Ask, { types, steps: [{ state: "build", label: "Construction", demandable: [] }], flat: true, form: { to: "build", picks: {} } });
  assert.equal(find("[data-test=ask]"), null);
});
