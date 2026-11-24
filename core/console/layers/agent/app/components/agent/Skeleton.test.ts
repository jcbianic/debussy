import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Skeleton from "./Skeleton.vue";

test("what is being read is three lines, announced as busy", async () => {
  const { find, findAll } = await mount(Skeleton, { "data-test": "x" });
  assert.equal(findAll(".agent-skeleton__line").length, 3);
  assert.equal(find("[data-test=x]")!.getAttribute("aria-busy"), "true");
});
