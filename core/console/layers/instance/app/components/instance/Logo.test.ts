import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Logo from "./Logo.vue";

test("the icon when there is one, else the initial, which also comes back when the icon does not load", async () => {
  const { find, set } = await mount(Logo, { src: "/api/instance/icon?v=1", initial: "D" });
  assert.equal(find("img")!.getAttribute("src"), "/api/instance/icon?v=1");
  find("img")!.dispatchEvent(new Event("error"));
  await set({});
  assert.equal(find("img"), null);
  assert.equal(find("b")!.textContent, "D");
  await set({ src: "/api/instance/icon?v=2" });   // a new icon is tried again
  assert.ok(find("img"));
  await set({ src: null });
  assert.equal(find("b")!.textContent, "D");
});
