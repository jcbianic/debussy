import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureChoice from "./CaptureChoice.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const axes = [
  { axis: "device", values: [{ value: "desktop", count: 3, on: true }, { value: "mobile", count: 1, on: false }] },
  { axis: "theme", values: [{ value: "light", count: 3, on: true }, { value: "dark", count: 1, on: false }] },
];
const props = { axes, kept: 2, aside: 2, noted: 0, reference: true };
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("649:C1 the button says the choice and how many are set aside", async () => {
  const { find, set } = await mount(CaptureChoice, props);
  const button = find("[data-test=capture-choice]")!;
  assert.equal(button.getAttribute("aria-label"), "Configurations regardées : desktop, light ; 2 écartées");
  assert.match(text(button), /2 écartées$/);
  assert.equal(button.getAttribute("aria-expanded"), "false");
  await set({ noted: 1 });
  assert.match(text(button), /2 écartées, 1 avec avis$/);
  await set({ aside: 0, noted: 0 });
  assert.doesNotMatch(text(button), /écartée/);
});

test("649:C2 each value is checked or not with its count, the last of an axis says it stays", async () => {
  const { find, emitted } = await mount(CaptureChoice, props);
  const value = (axis: string, v: string) => find(`[data-test=capture-choice-${axis}-${v}]`)!;
  assert.equal(value("device", "desktop").getAttribute("aria-pressed"), "true");
  assert.equal(value("device", "desktop").getAttribute("aria-disabled"), "true");
  assert.equal(value("device", "mobile").getAttribute("aria-pressed"), "false");
  assert.equal(value("device", "mobile").getAttribute("aria-disabled"), null);
  assert.match(text(value("device", "desktop")), /desktop 3/);
  click(value("theme", "dark"));
  assert.deepEqual(emitted.choose, [[{ device: ["desktop"], theme: ["light", "dark"] }]]);
});

test("649:C3 « Tout montrer » takes every value, « Référence » goes back to the start", async () => {
  const { find, emitted, set } = await mount(CaptureChoice, props);
  const off = (name: string) => { const b = find(`[data-test=capture-choice-${name}]`) as HTMLButtonElement; assert.equal(b.disabled, false, `${name} keeps the focus it has: Escape still reaches the choice`); return b.getAttribute("aria-disabled"); };
  assert.equal(off("reference"), "true");
  click(find("[data-test=capture-choice-reference]"));
  click(find("[data-test=capture-choice-all]"));
  await set({ reference: false, aside: 0 });
  assert.equal(off("all"), "true");
  click(find("[data-test=capture-choice-all]"));
  click(find("[data-test=capture-choice-reference]"));
  assert.deepEqual(emitted.choose, [[{ device: ["desktop", "mobile"], theme: ["light", "dark"] }], [{}]]);
});

test("649:C4 with no axis to choose on, there is no button", async () => {
  const { find } = await mount(CaptureChoice, { ...props, axes: [] });
  assert.equal(find("[data-test=capture-choice]"), null);
});
