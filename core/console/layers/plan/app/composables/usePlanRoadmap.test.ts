import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { usePlanRoadmap } from "./usePlanRoadmap.ts";

startEach(import.meta.url);

const mount = async () => {
  gateway.on("GET /api/plan", { cut: {}, columns: [], releases: [], triage: [] });
  gateway.on("POST /api/plan/changes", { before: { kind: "placed", horizon: "now", after: "" } });
  const mounted = await mountComposable(() => usePlanRoadmap({ columns: "horizon", rows: "none", scope: "all", boards: [] }));
  await mounted.result.ready;
  return mounted;
};
const offered = () => nuxt.toasts.filter((t) => t.open !== false);

test("633:C8 moving then filing a feature leaves one « Annuler », another feature keeps its own", async () => {
  const { result, unmount } = await mount();
  await result.place("feature:1", "next", "");
  await result.file("feature:1", "");
  await result.place("feature:2", "next", "");
  assert.deepEqual(offered().map((t) => [t.title, t.actions?.[0]?.label]), [[nuxt.toasts[1]!.title, "Annuler"], [nuxt.toasts[2]!.title, "Annuler"]]);
  await unmount();
});

test("633:C7 an undo is confirmed in place of its « Annuler », one that failed is not", async () => {
  const { result, unmount } = await mount();
  await result.place("feature:1", "next", "");
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(409, "trop tard"); });
  offered()[0]!.actions![0]!.onClick!();
  await settle();
  assert.equal(nuxt.toasts.length, 1);
  gateway.on("POST /api/plan/changes", { before: {} });
  nuxt.toasts[0]!.actions![0]!.onClick!();
  await settle();
  assert.deepEqual(offered().map((t) => t.title), ["Décision annulée."]);
  await unmount();
});
