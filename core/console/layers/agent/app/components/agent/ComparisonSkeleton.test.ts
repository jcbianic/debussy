import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ComparisonSkeleton from "./ComparisonSkeleton.vue";

test("the comparison being read is three lines, announced as busy", async () => {
  const { find, findAll } = await mount(ComparisonSkeleton, {});
  assert.equal(findAll(".agent-skeleton__line").length, 3);
  assert.equal(find("[data-test=agent-comparison-skeleton]")!.getAttribute("aria-busy"), "true");
});
