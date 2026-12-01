import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Fresh from "./Fresh.vue";

test("a new instance says nothing runs yet and leads to its steward and to the page where a board is defined", async () => {
  const { find } = await mount(Fresh);
  assert.match(find("[data-test=home-fresh]")!.textContent!, /Rien ne tourne encore/);
  assert.equal(find("[data-test=home-fresh-steward]")!.getAttribute("href"), "/instance#instance-sessions");
  assert.equal(find("[data-test=home-fresh-board]")!.getAttribute("href"), "/instance/boards");
});

test("in English, it is in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Fresh);
    assert.match(find("[data-test=home-fresh]")!.textContent!, /Nothing runs yet/);
  });
});
