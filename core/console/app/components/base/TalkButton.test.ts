import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import TalkButton from "./TalkButton.vue";

test("the button names whom it is for, and a click asks to converse", async () => {
  const { find, emitted } = await mount(TalkButton, { name: "Maurice Ravel" });
  const button = find("[data-test=talk-button]") as HTMLButtonElement;
  assert.equal(button.getAttribute("aria-label"), "Converser avec Maurice Ravel");
  assert.equal(button.getAttribute("title"), "Converser avec Maurice Ravel");
  assert.equal(button.textContent, "");   // an icon only
  button.click();
  assert.deepEqual(emitted.talk, [[]]);
});

test("labelled, it says the word", async () => {
  const { find } = await mount(TalkButton, { name: "Ravel", labelled: true });
  assert.equal(find("[data-test=talk-button]")!.textContent, "Converser");
});
