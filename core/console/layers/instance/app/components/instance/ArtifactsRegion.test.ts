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

test("the list is not read yet: not said to be none", async () => {
  let say!: (body: object) => void;
  gateway.on("GET /api/instance/artifacts", () => new Promise((said) => { say = said; }));
  const { find } = await mount(Region, {});
  await settle();
  assert.equal(!!find("[data-test=instance-artifacts-none]"), false);
  assert.match(find("[data-test=instance-artifacts]")!.textContent!, /…$/);
  say({ first: [], problem: "" });
  await settle();
  assert.ok(find("[data-test=instance-artifacts-none]"));
});

test("a list the gateway refuses says why, and not that there is none", async () => {
  gateway.on("GET /api/instance/artifacts", () => { throw gateway.failure(502, "passerelle arrêtée"); });
  const { find } = await mount(Region, {});
  await settle();
  assert.equal(!!find("[data-test=instance-artifacts-none]"), false);
  assert.match(find("[data-test=instance-artifacts-problem]")!.textContent!, /passerelle arrêtée/);
});
