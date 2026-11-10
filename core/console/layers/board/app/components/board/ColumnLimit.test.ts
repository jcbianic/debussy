import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ColumnLimit from "./ColumnLimit.vue";

const STATE = { id: "landing", label: "Atterrissage" };
const LINE = { capacity: 2, placed: [3], queue: [5, 6], paused: false };
const props = (more = {}) => ({ state: STATE, line: LINE, busy: false, ...more });
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement;

test("the chip says the cards placed over the places, and how many are in line, in a few characters", async () => {
  const { find } = await mount(ColumnLimit, props());
  assert.equal(find("[data-test=column-limit-chip]")!.textContent, "1/2 +2");
  assert.equal(find("[data-test=column-limit-text]")!.textContent, "Atterrissage : 1 / 2 places · 2 en file");
});

test("a state without a line has no figure in its chip, says no limit, and its minus has nothing to take away", async () => {
  const { find } = await mount(ColumnLimit, props({ line: undefined }));
  assert.equal(find("[data-test=column-limit-chip]"), null);
  assert.equal(find("[data-test=column-limit-value]")!.textContent, "∞");
  assert.equal(button(find, "column-limit-less").disabled, true);
  assert.match(find("[data-test=column-limit-landing]")!.getAttribute("aria-label")!, /aucune limite/);
});

test("the plus and the minus in the popover ask for the state's capacity one card more or less, from none to one included", async () => {
  const { find, emitted, set } = await mount(ColumnLimit, props());
  button(find, "column-limit-more").click();
  button(find, "column-limit-less").click();
  assert.deepEqual(emitted.capacity, [["landing", 3], ["landing", 1]]);
  await set({ line: undefined });
  button(find, "column-limit-more").click();
  assert.deepEqual(emitted.capacity?.[2], ["landing", 1]);
});

test("the pause asks to hold the state, and once held to lift it, and the chip shows the pause", async () => {
  const { find, emitted, set } = await mount(ColumnLimit, props());
  assert.equal(find("[data-test=column-limit-paused]"), null);
  button(find, "column-limit-pause").click();
  await set({ line: { ...LINE, paused: true } });
  assert.ok(find("[data-test=column-limit-paused]"));
  assert.equal(find("[data-test=column-limit-landing]")!.hasAttribute("data-paused"), true);
  assert.match(find("[data-test=column-limit-pause]")!.textContent!, /Reprendre/);
  assert.match(find("[data-test=column-limit-text]")!.textContent!, /en pause/);
  button(find, "column-limit-pause").click();
  assert.deepEqual(emitted.pause, [["landing", true], ["landing", false]]);
});

test("while a setting is being made, no button answers", async () => {
  const { find } = await mount(ColumnLimit, props({ busy: true }));
  assert.deepEqual(["less", "more", "pause"].map((n) => button(find, `column-limit-${n}`).disabled), [true, true, true]);
});
