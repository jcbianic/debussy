// The « Artefacts en tête » region on the fake gateway (card 556): the list as written, none, or why it does not read.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./ArtifactsRegion.vue";

startEach(import.meta.url);

const shown = async (body: object) => {
  gateway.on("GET /api/instance/artifacts", body);
  const m = await mount(Region, {});
  await settle();
  return m;
};

test("556:C6 the list is shown numbered, in the order the file writes it", async () => {
  const { find, findAll } = await shown({ first: ["walkthrough", "review", "framing"], problem: "" });
  assert.deepEqual(findAll("[data-test=instance-artifacts-item]").map((x) => x.textContent), ["walkthrough", "review", "framing"]);
  assert.equal(find("[data-test=instance-artifacts-list]")!.tagName, "OL");
  assert.equal(find("[data-test=instance-artifacts-none]"), null);
  assert.equal(find("[data-test=instance-artifacts-problem]"), null);
});

test("556:C6 with no list, the region says each card keeps its course's order and where to declare it", async () => {
  const { find } = await shown({ first: [], problem: "" });
  assert.match(find("[data-test=instance-artifacts-none]")!.textContent!, /\[artifacts\] first/);
  assert.equal(find("[data-test=instance-artifacts-list]"), null);
});

test("556:C6 a list that does not read shows its problem and no list", async () => {
  const { find } = await shown({ first: [], problem: "debussy.toml : artifacts.first : une liste est attendue" });
  assert.match(find("[data-test=instance-artifacts-problem]")!.textContent!, /artifacts\.first/);
  assert.equal(find("[data-test=instance-artifacts-none]"), null);
});
