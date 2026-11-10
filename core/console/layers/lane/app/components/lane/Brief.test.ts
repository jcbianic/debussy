import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Brief from "./Brief.vue";

test("a lane's brief is drawn", async () => {
  const { find } = await mount(Brief, { brief: "Les cartes du 1.8.0." });
  assert.match(find("[data-test=lane-brief] .lane-brief")!.textContent!, /Les cartes du 1\.8\.0\./);
  assert.equal(find("[data-test=lane-brief-none]"), null);
});

test("a lane without a brief says so", async () => {
  const { find } = await mount(Brief, { brief: "  " });
  assert.equal(find("[data-test=lane-brief-none]")!.textContent, "Elle n'a pas encore de brief.");
  assert.equal(find(".lane-brief"), null);
});
