import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import About from "./About.vue";

test("a board with a description has a « ? » button, named for a reader", async () => {
  const { find } = await mount(About, { text: "Ce que fait le board." });
  const button = find("[data-test=board-about]")!;
  assert.ok(button);
  assert.ok(button.getAttribute("aria-label"));
});

test("a board with no description has no « ? »", async () => {
  const { find } = await mount(About, { text: "" });
  assert.equal(find("[data-test=board-about]"), null);
});
