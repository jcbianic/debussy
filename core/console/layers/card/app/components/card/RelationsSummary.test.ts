import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import RelationsSummary from "./RelationsSummary.vue";

const { card } = relationsFixture;

test("the centre's summary: its state, its runs, its cost and its sessions", async () => {
  const { find } = await mount(RelationsSummary, { relations: card(2), centre: "assignment:1" });
  assert.match(find("[data-test=relations-summary]")!.textContent!, /card-42/);
  assert.equal(find("[data-test=summary-state]")!.textContent, "fait");
  assert.equal(find("[data-test=summary-runs]")!.textContent, "2 runs · 11:00–…");
  assert.equal(find("[data-test=summary-cost]")!.textContent, "$4.00");
  assert.equal(find("[data-test=summary-sessions]")!.textContent, "1");
});

test("its exchanges come in the order of the star, the one on top first, and each opens its own", async () => {
  const { findAll, emitted } = await mount(RelationsSummary, { relations: card(3), centre: "assignment:1" });
  const rows = findAll("[data-test=summary-exchange]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-key")), ["director", "assignment:2", "assignment:3", "assignment:4"]);
  assert.match(rows[1]!.textContent!, /1\. d1.*↓1 ↑0/);
  rows[2]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.select, [["assignment:3"]]);
});

test("a delegation at the centre lists its owner alone; a party that does not exist draws nothing", async () => {
  const { findAll, find } = await mount(RelationsSummary, { relations: card(3), centre: "assignment:3" });
  assert.deepEqual(findAll("[data-test=summary-exchange]").map((r) => r.getAttribute("data-key")), ["assignment:1"]);
  const none = await mount(RelationsSummary, { relations: card(1), centre: "nobody" });
  assert.equal(none.find("[data-test=relations-summary]"), null);
  assert.ok(find("[data-test=relations-hint]"));
});
