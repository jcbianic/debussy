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

test("one pill says the state by its board's label and for how long, its id in the title (UX 43)", async () => {
  const pill = (await mount(State, { state: "go", label: "En attente du Go", since: "2 j 6 h" })).find("[data-test=card-state]")!;
  assert.deepEqual([pill.textContent, pill.getAttribute("title")], ["En attente du Go · 2 j 6 h", "go"]);
  assert.equal((await mount(State, { state: "", since: "3 j" })).find("[data-test=card-state]")!.textContent, "sans état", "no state, nothing to count");
});

test("a state is shown by its board's label, its id in the title", async () => {
  const pill = (await mount(State, { state: "validation", label: "À valider" })).find("[data-test=card-state]")!;
  assert.deepEqual([pill.textContent, pill.getAttribute("title")], ["À valider", "validation"]);
});
