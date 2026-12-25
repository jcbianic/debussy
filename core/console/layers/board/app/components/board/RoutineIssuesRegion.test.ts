import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RoutineIssuesRegion from "./RoutineIssuesRegion.vue";

startEach(import.meta.url);

test("670: the region reads the issues of its group and hands its slot how many are left and the group's name", async () => {
  gateway.on("GET /api/cards/board/flux/issues", { group: { id: "framed", label: "Cadrées" }, issues: [], left: 7 });
  const { find } = await mount(RoutineIssuesRegion, { board: "flux", group: "framed" }, { default: (s: { left: number | null; label: string }) => h("p", { "data-test": "got" }, JSON.stringify([s.left, s.label])) } as never);
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/issues").map((c) => c.query!.group), ["framed"]);
  assert.equal(find("[data-test=got]")!.textContent, '[7,"Cadrées"]');
});
