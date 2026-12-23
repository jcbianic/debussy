import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Bars from "./Bars.vue";

const bars = [{ key: 1, label: "a", value: 2, text: "2 sessions" }, { key: 2, label: "b", value: 4, text: "4 sessions" }, { key: 3, label: "c", value: 0, text: "aucune" }];

test("each bar is as tall as its share of the greatest, set as a CSS variable, and says what it is when hovered", async () => {
  const { findAll, find } = await mount(Bars, { bars, from: "début", to: "fin", label: "Sessions" });
  assert.deepEqual(findAll("[data-test=bar]").map((b) => (b as HTMLElement).style.getPropertyValue("--sk-bar")), ["0.5", "1", "0"]);
  assert.equal(findAll("[data-test=bar]")[1]!.getAttribute("title"), "b : 4 sessions");
  assert.deepEqual(findAll(".bars__axis span").map((s) => s.textContent), ["début", "fin"]);
  assert.equal(find(".bars__plot")!.getAttribute("aria-label"), "Sessions");
  assert.equal(find(".bars__value"), null);
});

test("the values are written above the bars when asked, and no bar is drawn tall when all are zero", async () => {
  const { findAll, set } = await mount(Bars, { bars, from: "", to: "", label: "x", values: true });
  assert.deepEqual(findAll(".bars__value").map((s) => s.textContent), ["2 sessions", "4 sessions"]);
  await set({ bars: [{ key: 1, label: "a", value: 0, text: "0" }] });
  assert.equal((findAll("[data-test=bar]")[0] as HTMLElement).style.getPropertyValue("--sk-bar"), "0");
});

test("a bar under 5 % of the whole keeps its value for its title; with no bounds there is no axis (UX 55)", async () => {
  const { findAll, find } = await mount(Bars, { bars: [{ key: 1, label: "a", value: 96, text: "9,60 $US" }, { key: 2, label: "b", value: 4, text: "0,40 $US" }], label: "x", values: true });
  assert.deepEqual(findAll(".bars__value").map((s) => s.textContent), ["9,60 $US"]);
  assert.equal(findAll("[data-test=bar]")[1]!.getAttribute("title"), "b : 0,40 $US");
  assert.equal(find(".bars__axis"), null);
});
