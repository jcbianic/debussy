import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import { stubClipboard } from "../../../test/clipboard.ts";
import Bubble from "./Bubble.vue";

const slots = { default: () => h("p", "Salut.") };

test("a bubble with no text to copy has no copy button", async () => {
  const { find } = await mount(Bubble, { side: "in" }, slots);
  assert.equal(find("[data-test=bubble-copy]"), null);
});

test("the copy button writes the text it was given to the clipboard, and says so", async () => {
  const { find } = await mount(Bubble, { side: "out", copy: "Salut **toi**." }, slots);
  const button = find("[data-test=bubble-copy]") as HTMLElement;
  assert.equal(button.getAttribute("aria-label"), "Copier le message");
  assert.deepEqual(await stubClipboard(() => button.click()), ["Salut **toi**."]);
  assert.equal(button.getAttribute("title"), "Copié");
});

test("a typing bubble shows a status with its three dots", async () => {
  const { findAll, find } = await mount(Bubble, { side: "in", typing: true });
  assert.equal(find(".bubble__typing")?.getAttribute("role"), "status");
  assert.equal(findAll(".bubble__typing i").length, 3);
});

test("a bubble that is not typing shows no dots", async () => {
  const { find } = await mount(Bubble, { side: "in" }, slots);
  assert.equal(find(".bubble__typing"), null);
});
