import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Capacity from "./Capacity.vue";

const TURNS = { capacity: 3, active: [1, 2], queue: [4] };
const props = (more = {}) => ({ turns: TURNS, awaiting: [2], preview: null, busy: false, failure: "", draft: 3, ...more });

test("a square per place: a card at work (ringed when it awaits the Director) and the free places, with what waits", async () => {
  const { find, findAll } = await mount(Capacity, props());
  assert.equal(find("[data-test=board-capacity-text]")!.textContent, "2 / 3 actives · 1 en file");
  assert.deepEqual(findAll("[data-test=board-capacity-slot]").map((s) => s.hasAttribute("data-awaits")), [false, true]);
  assert.equal(findAll("[data-test=board-capacity-free]").length, 1);
});

test("a board without a limit draws no place, only who works", async () => {
  const { find, findAll } = await mount(Capacity, props({ turns: { capacity: 0, active: [1], queue: [] }, draft: 0 }));
  assert.equal(find("[data-test=board-capacity-text]")!.textContent, "Capacité : aucune · 1 actives");
  assert.equal(findAll("[data-test=board-capacity-free]").length, 0);
});

test("the lever moves its value by one, never below 0, and applies it only once it differs from the capacity", async () => {
  const drafts: number[] = [];
  const { find, emitted, set } = await mount(Capacity, props({ "onUpdate:draft": (n: number) => drafts.push(n) }));
  assert.equal((find("[data-test=board-lever-save]") as HTMLButtonElement).disabled, true);   // nothing changed
  (find("[data-test=board-lever-more]") as HTMLButtonElement).click();
  (find("[data-test=board-lever-less]") as HTMLButtonElement).click();
  assert.deepEqual(drafts, [4, 2]);
  await set({ draft: 4 });
  assert.equal(find("[data-test=board-lever-value]")!.textContent, "4");
  (find("[data-test=board-lever-save]") as HTMLButtonElement).click();
  assert.equal(emitted.save?.length, 1);
  await set({ draft: 0 });
  assert.equal((find("[data-test=board-lever-less]") as HTMLButtonElement).disabled, true);
});

test("the preview of a value moved, and a failure, are shown; the preview of the value in force is not", async () => {
  const preview = { capacity: 5, active: 2, starts: 1, over: 0 };
  const { find, set } = await mount(Capacity, props({ draft: 5, preview }));
  assert.equal(find("[data-test=board-lever-preview]")!.textContent, "1 carte(s) en file vont démarrer.");
  await set({ draft: 3 });
  assert.equal(find("[data-test=board-lever-preview]"), null);
  await set({ failure: "capacité invalide" });
  assert.match(find("[data-test=board-lever-error]")!.textContent!, /capacité invalide/);
});
