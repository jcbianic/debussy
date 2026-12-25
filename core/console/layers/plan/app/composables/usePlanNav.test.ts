// The sidebar's entry for Planification: what is yours to arm is its badge, in the warn tone; else what waits to be sorted, as before.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { usePlanNav } from "./usePlanNav.ts";

startEach(import.meta.url);

const serve = (yours: number, triage: number) => gateway.on("GET /api/plan/counts", { yours, triage });
const entry = async () => { const { result, unmount } = await mountComposable(() => usePlanNav()); await settle(); const nav = { ...result.value }; await unmount(); return nav; };

test("424:C4 what is yours to arm is the badge, in the warn tone", async () => {
  serve(2, 3);
  const nav = await entry();
  assert.equal(nav.badge, 2);
  assert.equal(nav.badgeTone, "warn");
});

test("without anything yours, the badge counts what waits to be sorted, as before", async () => {
  serve(0, 3);
  const nav = await entry();
  assert.equal(nav.badge, 3);
  assert.equal(nav.badgeTone, undefined);
});

test("nothing yours and nothing to sort: no badge", async () => {
  serve(0, 0);
  assert.equal((await entry()).badge, undefined);
});

test("491 the badge counts the whole instance: what the gateway counts, never limited to boards nor worked out from a cut of the plan", async () => {
  serve(0, 1);
  await entry();
  assert.deepEqual([gateway.to("GET /api/plan/counts").map((asked) => asked.query?.board), gateway.to("GET /api/plan").length], [[undefined], 0]);
});
