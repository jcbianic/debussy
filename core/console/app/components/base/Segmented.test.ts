import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Segmented from "./Segmented.vue";

const options = [{ id: "a", label: "Cadrage" }, { id: "b", label: "Plan", icon: "i-lucide-gavel", iconLabel: "Objet du verdict" }];

test("an option with an icon draws it, hidden from screen readers, with its accessible label beside it", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "a", options, label: "Pièces" });
  const [plain, marked] = findAll("button");
  const icon = marked!.querySelector("[data-icon]")!;
  assert.equal(icon.getAttribute("data-icon"), "i-lucide-gavel");
  assert.equal(icon.getAttribute("aria-hidden"), "true");
  assert.equal(marked!.querySelector(".sr-only")!.textContent!.trim(), "Objet du verdict");
  assert.match(marked!.textContent!, /^Plan\s+Objet du verdict$/);
  assert.equal(plain!.querySelector("[data-icon]"), null);
});

test("an option without an icon is drawn as before: its label and nothing else", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "a", options, label: "Pièces" });
  const plain = findAll("button")[0]!;
  assert.equal(plain.textContent, "Cadrage");
  assert.equal(plain.children.length, 0);
  assert.equal(plain.getAttribute("aria-pressed"), "true");
});

test("an option with an alert draws a dot, hidden from screen readers, and says its text to them", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "a", options: [{ id: "a", label: "Skills" }, { id: "b", label: "Connecteurs", alert: "2 à régler" }], label: "Vues" });
  const [plain, alerted] = findAll("button");
  assert.equal(alerted!.querySelector(".segmented__dot")!.getAttribute("aria-hidden"), "true");
  assert.match(alerted!.querySelector(".sr-only")!.textContent!, /^, 2 à régler$/);
  assert.equal(plain!.querySelector(".segmented__dot"), null);
});

// The test DOM has no layout: the boxes are given by hand, and the group's scroll is a plain number.
function laidOut(el: Element, box: { left: number; right: number }) {
  el.getBoundingClientRect = () => ({ left: box.left, right: box.right, top: 0, bottom: 20, width: box.right - box.left, height: 20, x: box.left, y: 0, toJSON: () => ({}) });
}

test("a chosen option out of the group's view scrolls the group itself, never the window nor an ancestor", async () => {
  const called: string[] = [];
  const original = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function () { called.push("scrollIntoView"); };
  try {
    const { find, findAll, set } = await mount(Segmented, { modelValue: "a", options, label: "Pièces" });
    const group = find(".segmented")! as HTMLElement;
    let scroll = 0;
    Object.defineProperty(group, "scrollLeft", { get: () => scroll, set: (v: number) => { scroll = v; }, configurable: true });
    laidOut(group, { left: 100, right: 300 });
    const [cadrage, plan] = findAll("button");
    laidOut(cadrage!, { left: 100, right: 180 });   // in view
    laidOut(plan!, { left: 320, right: 400 });   // 100 px beyond the group's right edge
    await set({ modelValue: "b" });
    await new Promise((r) => setTimeout(r, 2));
    assert.equal(scroll, 100);
    laidOut(plan!, { left: 60, right: 140 });   // now 40 px before its left edge
    await set({ modelValue: "a" });
    await set({ modelValue: "b" });
    await new Promise((r) => setTimeout(r, 2));
    assert.equal(scroll, 60);
    assert.deepEqual(called, []);
  } finally { Element.prototype.scrollIntoView = original; }
});
