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

test("an option with a level draws a gauge of five bars, level of them full, with its label said to screen readers only", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "b", options: [{ id: "a", label: "Bas", level: 1 }, { id: "b", label: "Haut", level: 3 }], label: "Effort" });
  const [low, high] = findAll("button");
  const bars = (b: Element) => [...b.querySelectorAll(".segmented__gauge i")].map((i) => i.hasAttribute("data-on"));
  assert.deepEqual(bars(low!), [true, false, false, false, false]);
  assert.deepEqual(bars(high!), [true, true, true, false, false]);
  assert.equal(high!.querySelector(".segmented__gauge")!.getAttribute("aria-hidden"), "true");
  assert.equal(high!.querySelector(".sr-only")!.textContent, "Haut");
  assert.doesNotMatch(high!.textContent!.replace("Haut", ""), /\S/);   // the label is not drawn
});

test("busy disables every option and marks the chosen one as beating", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "b", options, label: "Pièces", busy: true });
  const [a, b] = findAll("button");
  assert.equal(a!.hasAttribute("disabled") && b!.hasAttribute("disabled"), true);
  assert.equal(b!.hasAttribute("data-busy"), true);
  assert.equal(a!.hasAttribute("data-busy"), false);
});

test("not busy, nothing is disabled nor beating", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "b", options, label: "Pièces" });
  assert.equal(findAll("button").some((b) => b.hasAttribute("disabled") || b.hasAttribute("data-busy")), false);
});

test("an option with an image draws it as a decorative <img>, its label beside it", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "a", options: [{ id: "a", label: "Claude Code", image: "/providers/claude.svg" }, { id: "b", label: "Mistral Vibe" }], label: "Harnais" });
  const [withImage, plain] = findAll("button");
  const img = withImage!.querySelector("img")!;
  assert.equal(img.getAttribute("src"), "/providers/claude.svg");
  assert.equal(img.getAttribute("alt"), "");
  assert.match(withImage!.textContent!, /Claude Code/);
  assert.equal(plain!.querySelector("img"), null);
});

test("a disabled option with an image says its hint in a tooltip and to screen readers; one without keeps its label alone", async () => {
  const { findAll } = await mount(Segmented, { modelValue: "a", options: [{ id: "a", label: "A" }, { id: "b", label: "B", image: "/b.svg", disabled: true, hint: "Clé manquante" }, { id: "c", label: "C", disabled: true, hint: "Non" }], label: "Pièces" });
  const [, b, c] = findAll("button") as [Element, Element, Element];
  assert.equal(c.textContent, "C");
  assert.equal(b.getAttribute("title"), "Clé manquante");
  assert.equal(b.querySelector(".sr-only")!.textContent!.trim(), "(Clé manquante)");
});
