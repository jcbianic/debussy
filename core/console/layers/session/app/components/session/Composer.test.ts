import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Composer from "./Composer.vue";

const photo = new File(["x"], "photo.png", { type: "image/png" });
const props = (files: File[]) => ({ live: false, busy: false, failure: "", modelValue: "", files });

test("a file waits as a chip, removable, and files alone may be sent", async () => {
  const { find, findAll, emitted } = await mount(Composer, props([photo]));
  assert.match(findAll("[data-test=chip]")[0]?.textContent ?? "", /photo\.png/);
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), false, "files alone make a message");
  (find("[data-test=chip-remove]") as HTMLElement).click();
  assert.deepEqual(emitted["update:files"]?.[0], [[]]);
});

test("without text nor file the message cannot be sent", async () => {
  const { find } = await mount(Composer, props([]));
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a dropped file joins the waiting ones", async () => {
  const { find, emitted } = await mount(Composer, props([]));
  const drop = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(drop, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")?.dispatchEvent(drop);
  assert.deepEqual(emitted["update:files"]?.[0], [[photo]]);
});
