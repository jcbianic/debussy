import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Capacity from "./Capacity.vue";

const TURNS = { capacity: 3, active: [1, 2], queue: [4], paused: false };
const props = (more = {}) => ({ turns: TURNS, awaiting: [2], busy: false, ...more });
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement;

test("the pill has a square per place: a card at work (ringed when it awaits the Director) and the free places, with what waits", async () => {
  const { find, findAll } = await mount(Capacity, props());
  assert.equal(find("[data-test=board-capacity-text]")!.textContent, "2 / 3 actives · 1 en file");
  assert.deepEqual(findAll("[data-test=board-capacity-slot]").map((s) => s.hasAttribute("data-awaits")), [false, true]);
  assert.equal(findAll("[data-test=board-capacity-free]").length, 1);
});

test("a board without a limit draws no place, only who works, and its minus has nothing to take away", async () => {
  const { find, findAll } = await mount(Capacity, props({ turns: { capacity: 0, active: [1], queue: [], paused: false } }));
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

test("the pause button asks to pause a running board and to resume a paused one", async () => {
  const running = await mount(Capacity, props());
  const pause = button(running.find, "board-capacity-pause");
  assert.equal(pause.getAttribute("aria-label"), "Mettre le board en pause");
  assert.equal(pause.hasAttribute("aria-pressed"), false);   // the label changes: a pressed state too would be said twice
  pause.click();
  assert.deepEqual(running.emitted.pause, [[true]]);
  const held = await mount(Capacity, props({ turns: { ...TURNS, paused: true } }));
  const resume = button(held.find, "board-capacity-pause");
  assert.equal(resume.getAttribute("aria-label"), "Reprendre le board");
  assert.equal(resume.hasAttribute("aria-pressed"), false);
  resume.click();
  assert.deepEqual(held.emitted.pause, [[false]]);
});

test("a paused board's pill says it and carries its state, its capacity as it was; a running one carries none", async () => {
  const held = await mount(Capacity, props({ turns: { ...TURNS, paused: true } }));
  assert.equal(held.find("[data-test=board-capacity-text]")!.textContent, "En pause · 2 / 3 actives · 1 en file");
  assert.equal(held.find(".board-capacity__pill")!.hasAttribute("data-paused"), true);
  assert.equal(held.findAll("[data-test=board-capacity-slot]").length, 2);   // the cards at work keep their squares
  assert.equal(held.findAll("[data-test=board-capacity-free]").length, 0);   // no place is free while it is paused
  const running = await mount(Capacity, props());
  assert.equal(running.find(".board-capacity__pill")!.hasAttribute("data-paused"), false);
});

test("while the capacity is being set, the pause button does not answer either", async () => {
  const { find } = await mount(Capacity, props({ busy: true }));
  assert.equal(button(find, "board-capacity-pause").disabled, true);
});
