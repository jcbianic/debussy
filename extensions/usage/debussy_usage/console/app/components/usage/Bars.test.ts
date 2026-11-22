import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../../../core/console/test/mount.ts";
import Bars from "./Bars.vue";
import Depth from "./Depth.vue";

const rows = [
  { key: "a", name: "cards-id", label: "2 min · 3 visites", parts: [{ share: 1, tone: "accent" as const }], depth: 9 },
  { key: "b", name: "index", label: "1 min · 1 visite", parts: [{ share: 0.5, tone: "accent" as const }, { share: 0.25, tone: "info" as const }], depth: null },
];

test("a list: each row says its name and its figure in text, and its bars are decorative", async () => {
  const { find, findAll } = await mount(Bars, { rows });
  assert.equal(find("[data-test=usage-bars]")!.tagName, "UL");
  const [first] = findAll("[data-test=usage-row]");
  assert.equal(first!.tagName, "LI");
  assert.match(first!.textContent!, /cards-id/);
  assert.match(first!.textContent!, /2 min · 3 visites/);
  assert.equal(first!.querySelector(".usage-bars__track")!.getAttribute("aria-hidden"), "true");
});

test("a part's share is the width the CSS draws, and a split row has a part each", async () => {
  const { findAll } = await mount(Bars, { rows });
  const parts = findAll(".usage-bars__part") as HTMLElement[];
  assert.deepEqual(parts.map((p) => p.style.getPropertyValue("--sk-share")), ["1", "0.5", "0.25"]);
  assert.deepEqual(parts.map((p) => p.dataset.tone), ["accent", "accent", "info"]);
});

test("inline, it is spans, for a row inside a button", async () => {
  const { find } = await mount(Bars, { rows: [rows[0]], inline: true });
  assert.equal(find("[data-test=usage-bars]")!.tagName, "SPAN");
  assert.equal(find("[data-test=usage-row]")!.tagName, "SPAN");
});

test("a row with a depth draws the gauge, a row without draws none", async () => {
  const { findAll } = await mount(Bars, { rows: [{ ...rows[0]! }, { ...rows[1]!, depth: undefined }] });
  assert.equal(findAll("[data-test=usage-depth]").length, 1);
});

test("the gauge fills ten cells up to the median and says it to a screen reader", async () => {
  const { find, findAll } = await mount(Depth, { depth: 9 });
  assert.equal(findAll(".usage-depth__cell").length, 10);
  assert.equal(findAll(".usage-depth__cell[data-on]").length, 9);
  assert.equal(find("[data-test=usage-depth]")!.getAttribute("aria-label"), "Profondeur médiane 9 sur 10");
  assert.match(find(".usage-depth__value")!.textContent!, /9\/10/);
});

test("with no depth the gauge is empty and says a dash", async () => {
  const { find, findAll } = await mount(Depth, { depth: null });
  assert.equal(findAll(".usage-depth__cell[data-on]").length, 0);
  assert.match(find(".usage-depth__value")!.textContent!, /—/);
});
