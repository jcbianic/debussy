import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import State from "./State.vue";

test("a card's state is shown as its word, untinted", async () => {
  const { find } = await mount(State, { state: "on-hold" });
  const pill = find("[data-test=card-state]")!;
  assert.equal(pill.textContent, "on-hold");
  assert.equal(pill.getAttribute("data-tone"), null);
  assert.equal(pill.getAttribute("data-outline"), null);
});

test("a card with no state yet says so, outlined", async () => {
  const pill = (await mount(State, { state: "" })).find("[data-test=card-state]")!;
  assert.equal(pill.textContent, "sans état");
  assert.equal(pill.getAttribute("data-outline"), "true");
});

test("given how long it has been so, the pill carries that apart from its text, for the header to draw in it when it is narrow: its text stays the state's word", async () => {
  const { find } = await mount(State, { state: "on-hold", since: "3 j" });
  const pill = find("[data-test=card-state]")!;
  assert.equal(pill.getAttribute("data-since"), "3 j");
  assert.equal(pill.textContent, "on-hold");
  assert.equal((await mount(State, { state: "on-hold" })).find("[data-test=card-state]")!.getAttribute("data-since"), null);
});

test("a state is shown by its board's label, its id in the title", async () => {
  const pill = (await mount(State, { state: "validation", label: "À valider" })).find("[data-test=card-state]")!;
  assert.deepEqual([pill.textContent, pill.getAttribute("title")], ["À valider", "validation"]);
});
