import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Add from "./Add.vue";

const candidates = [{ id: 1, title: "Le tableau", state: "todo" }, { id: 3, title: "Les filtres", state: "doing" }];
const props = { open: true, candidates, chosen: [] as number[], move: false, busy: false, error: "", reading: false };
const tick = async (el: Element | null) => { (el as HTMLElement).click(); await nextTick(); };

test("the board's cards that the lane does not hold are offered, and each one ticked is added to the choice", async () => {
  const chosen: unknown[] = [];
  const { findAll, find } = await mount(Add, { ...props, "onUpdate:chosen": (c: unknown) => chosen.push(c) });
  assert.equal(findAll("[data-test=lane-add-card]").length, 2);
  assert.match(find("[data-test=lane-add-card]")!.textContent!, /1.*Le tableau/s);
  await tick(find("[data-test=lane-add-card] input"));
  assert.deepEqual(chosen.at(-1), [1]);
});

test("a card ticked is unticked by a second click", async () => {
  const chosen: unknown[] = [];
  const { find } = await mount(Add, { ...props, chosen: [1], "onUpdate:chosen": (c: unknown) => chosen.push(c) });
  await tick(find("[data-test=lane-add-card] input"));
  assert.deepEqual(chosen.at(-1), []);
});

test("moving a card out of its other lane is a choice of its own, off by default", async () => {
  const moves: unknown[] = [];
  const { find } = await mount(Add, { ...props, "onUpdate:move": (m: unknown) => moves.push(m) });
  assert.equal((find("[data-test=lane-add-move]") as HTMLInputElement).checked, false);
  await tick(find("[data-test=lane-add-move]"));
  assert.deepEqual(moves.at(-1), true);
});

test("nothing is sent until a card is chosen; then the form is sent once", async () => {
  const { find, set, emitted } = await mount(Add, props);
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  await set({ chosen: [1] });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("when the board has no card to offer, it says so", async () => {
  const { find } = await mount(Add, { ...props, candidates: [] });
  assert.ok(find("[data-test=lane-add-none]"));
});

test("when the list is capped, the dialog says how many cards it does not offer", async () => {
  const { find, set } = await mount(Add, props);
  assert.equal(find("[data-test=lane-add-more]"), null);
  await set({ unoffered: 51 });
  assert.match(find("[data-test=lane-add-more]")!.textContent!, /^51 autre/);
});
