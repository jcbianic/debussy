import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Boards from "./Boards.vue";

test("the instance's boards are a page of their own, linked from its page", async () => {
  const { find } = await mount(Boards);
  assert.equal(find("[data-test=instance-boards-link]")!.getAttribute("href"), "/instance/boards");
});
