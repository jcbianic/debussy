import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import State from "./State.vue";

test("a card's state is shown as its word, untinted", async () => {
  const { find } = await mount(State, { state: "en-revue" });
  const pill = find("[data-test=card-state]")!;
  assert.equal(pill.textContent, "en-revue");
  assert.equal(pill.getAttribute("data-tone"), null);
  assert.equal(pill.getAttribute("data-outline"), null);
});

test("a card with no state yet says so, outlined", async () => {
  const pill = (await mount(State, { state: "" })).find("[data-test=card-state]")!;
  assert.equal(pill.textContent, "sans état");
  assert.equal(pill.getAttribute("data-outline"), "true");
});
