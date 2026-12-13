// The sidebar's entry for Planification: what is yours to arm is its badge, in the warn tone; else what waits to be sorted, as before.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { usePlanNav } from "./usePlanNav.ts";

startEach(import.meta.url);

const serve = (yours: string[], triage: unknown[]) => gateway.on("GET /api/plan", { cut: { columns: "horizon", rows: "none", scope: "all" }, columns: [], triage, yours });
const entry = async () => { const { result, unmount } = await mountComposable(() => usePlanNav()); await settle(); const nav = { ...result.value }; await unmount(); return nav; };

test("424:C4 what is yours to arm is the badge, in the warn tone", async () => {
  serve(["intake:2", "intake:3"], [{}, {}, {}]);
  const nav = await entry();
  assert.equal(nav.badge, 2);
  assert.equal(nav.badgeTone, "warn");
});

test("without anything yours, the badge counts what waits to be sorted, as before", async () => {
  serve([], [{}, {}, {}]);
  const nav = await entry();
  assert.equal(nav.badge, 3);
  assert.equal(nav.badgeTone, undefined);
});

test("nothing yours and nothing to sort: no badge", async () => {
  serve([], []);
  assert.equal((await entry()).badge, undefined);
});

test("491 the badge counts the whole instance: the sidebar reads the plan at the plain cut, never limited to boards", async () => {
  serve([], [{}]);
  await entry();
  assert.equal(gateway.to("GET /api/plan")[0]!.query?.board, undefined);
});
