import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StateCapacity from "./StateCapacity.vue";

const STATES = [{ id: "build", label: "Construction" }, { id: "landing", label: "Atterrissage" }];
const LINES = { landing: { capacity: 1, placed: [3], queue: [5, 6] } };
const props = (more = {}) => ({ states: STATES, lines: LINES, busy: false, ...more });
const row = (find: (s: string) => Element | null, state: string, part: string) => find(`[data-test=board-state-capacity-${state}] [data-test=board-state-capacity-${part}]`) as HTMLButtonElement;

test("a state with a limit says its places taken and what is in line; one without says it has none", async () => {
  const { find } = await mount(StateCapacity, props());
  assert.equal(row(find, "landing", "text").textContent, "1 / 1 places · 2 en file");
  assert.equal(row(find, "build", "text").textContent, "aucune limite");
});

test("the plus and the minus ask for the state's capacity one card more or less, from none to one included", async () => {
  const { find, emitted } = await mount(StateCapacity, props());
  row(find, "landing", "more").click();
  row(find, "landing", "less").click();
  row(find, "build", "more").click();
  assert.deepEqual(emitted.set, [["landing", 2], ["landing", 0], ["build", 1]]);
  assert.equal(row(find, "build", "less").disabled, true);
});

test("while a capacity is being set, no button answers", async () => {
  const { find } = await mount(StateCapacity, props({ busy: true }));
  assert.deepEqual([row(find, "landing", "less").disabled, row(find, "landing", "more").disabled], [true, true]);
});
