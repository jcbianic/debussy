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
