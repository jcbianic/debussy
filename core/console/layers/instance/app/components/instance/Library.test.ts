import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Library from "./Library.vue";

test("the instance's library is a page of its own, linked from its page", async () => {
  const { find } = await mount(Library);
  assert.equal(find("[data-test=instance-library-link]")!.getAttribute("href"), "/library");
});
