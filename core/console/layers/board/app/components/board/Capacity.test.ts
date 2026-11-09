import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Capacity from "./Capacity.vue";

const TURNS = { capacity: 3, active: [1, 2], queue: [4] };
const props = (more = {}) => ({ turns: TURNS, awaiting: [2], busy: false, ...more });
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement;

test("the pill has a square per place: a card at work (ringed when it awaits the Director) and the free places, with what waits", async () => {
  const { find, findAll } = await mount(Capacity, props());
  assert.equal(find("[data-test=board-capacity-text]")!.textContent, "2 / 3 actives · 1 en file");
  assert.deepEqual(findAll("[data-test=board-capacity-slot]").map((s) => s.hasAttribute("data-awaits")), [false, true]);
  assert.equal(findAll("[data-test=board-capacity-free]").length, 1);
});

test("a board without a limit draws no place, only who works, and its minus has nothing to take away", async () => {
  const { find, findAll } = await mount(Capacity, props({ turns: { capacity: 0, active: [1], queue: [] } }));
  assert.equal(find("[data-test=board-capacity-text]")!.textContent, "Capacité : aucune · 1 actives");
  assert.equal(findAll("[data-test=board-capacity-free]").length, 0);
  assert.equal(button(find, "board-capacity-less").disabled, true);
});

test("the plus and the minus beside the pill ask for the capacity one card more or less", async () => {
  const { find, emitted } = await mount(Capacity, props());
  button(find, "board-capacity-more").click();
  button(find, "board-capacity-less").click();
  assert.deepEqual(emitted.set, [[4], [2]]);
});

test("while the capacity is being set, neither button answers", async () => {
  const { find, set } = await mount(Capacity, props({ busy: true }));
  assert.deepEqual([button(find, "board-capacity-less").disabled, button(find, "board-capacity-more").disabled], [true, true]);
  await set({ busy: false });
  assert.deepEqual([button(find, "board-capacity-less").disabled, button(find, "board-capacity-more").disabled], [false, false]);
});
