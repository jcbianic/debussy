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

test("the chosen option is brought into view, on mount and when it changes", async () => {
  const seen: string[] = [];
  const original = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function (this: Element) { seen.push(this.textContent!); };
  try {
    const { set } = await mount(Segmented, { modelValue: "a", options, label: "Pièces" });
    assert.deepEqual(seen, ["Cadrage"]);
    await set({ modelValue: "b" });
    await new Promise((r) => setTimeout(r, 2));
    assert.match(seen.at(-1)!, /^Plan/);
  } finally { Element.prototype.scrollIntoView = original; }
});
