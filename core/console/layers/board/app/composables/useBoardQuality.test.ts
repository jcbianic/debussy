import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { useBoardQuality } from "./useBoardQuality.ts";

startEach(import.meta.url);

const TREND = { board: "flux", points: [], hot: [], hot_share: 0, time_median_s: null, usual: [] };
const hide = (hidden: boolean) => {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
};

test("nothing is read while the section is folded; it is read once when it opens, and never polled", async (t) => {
  t.after(() => { delete (document as { hidden?: boolean }).hidden; });
  gateway.on("GET /api/cards/board/flux/quality", TREND);
  const open = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardQuality(shallowRef("flux"), open));
  await tick(120_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 0);
  open.value = true;
  await settle();
  assert.deepEqual(result.trend.value, TREND);
  await tick(300_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 1);
  open.value = false;
  open.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 2, "opened again, read again");
  await unmount();
});

test("a hidden tab reads nothing: the read waits for the page to be shown", async (t) => {
  t.after(() => { delete (document as { hidden?: boolean }).hidden; });
  gateway.on("GET /api/cards/board/flux/quality", TREND);
  hide(true);
  const open = shallowRef(true);
  const { result, unmount } = await mountComposable(() => useBoardQuality(shallowRef("flux"), open));
  await tick(5000);
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 0);
  hide(false);
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 1);
  assert.deepEqual(result.trend.value, TREND);
  await unmount();
});

test("another board's trend is read for it, and a failed read leaves nothing drawn", async () => {
  gateway.on("GET /api/cards/board/flux/quality", TREND);
  gateway.on("GET /api/cards/board/autre/quality", () => { throw gateway.failure(404, "introuvable"); });
  const id = shallowRef("flux");
  const { result, unmount } = await mountComposable(() => useBoardQuality(id, shallowRef(true)));
  await settle();
  id.value = "autre";
  await settle();
  assert.equal(result.trend.value, null);
  assert.ok(result.reading.failure.value);
  await unmount();
});

test("a point picked opens its card", async () => {
  const { result, unmount } = await mountComposable(() => useBoardQuality(shallowRef("flux"), shallowRef(false)));
  await result.pick("12");
  assert.equal(nuxt.navigations.length, 1);
  assert.match(String(nuxt.navigations[0]), /\/12$/);
  await unmount();
});
