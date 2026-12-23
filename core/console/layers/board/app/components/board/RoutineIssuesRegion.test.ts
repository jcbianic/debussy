import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RoutineIssuesRegion from "./RoutineIssuesRegion.vue";

startEach(import.meta.url);

test("670: the region reads the issues of its group and the board's figures, and hands its slot how many are left, the group's name and what a card costs", async () => {
  gateway.on("GET /api/cards/board/flux/issues", { group: { id: "framed", label: "Cadrées" }, issues: [], left: 7 });
  gateway.on("GET /api/cards/board/flux/stats", { budget_per_card_usd: 15.2 });
  const { find, unmount } = await mount(RoutineIssuesRegion, { board: "flux", group: "framed" }, { default: (s: { left: number | null; label: string; mean: number | null }) => h("p", { "data-test": "got" }, JSON.stringify([s.left, s.label, s.mean])) } as never);
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/issues").map((c) => c.query!.group), ["framed"]);
  assert.equal(find("[data-test=got]")!.textContent, '[7,"Cadrées",15.2]');
  unmount();
});
