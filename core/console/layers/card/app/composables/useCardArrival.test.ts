import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { useCardArrival } from "./useCardArrival.ts";

startEach(import.meta.url);

test("nothing is announced nor marked before an arrival", async () => {
  const { result, unmount } = await mountComposable(() => useCardArrival());
  assert.equal(result.live.value, "");
  assert.equal(result.marked.value, false);
  await unmount();
});

test("an arrival is announced and marks the number for 1.5 s, and a second one starts the delay again", async () => {
  const { result, unmount } = await mountComposable(() => useCardArrival());
  result.arrive({ id: 2, title: "Carte 2" });
  assert.equal(result.live.value, "Carte #2 : Carte 2");
  assert.equal(result.marked.value, true);
  await tick(1000);
  result.arrive({ id: 3, title: "Carte 3" });
  assert.equal(result.live.value, "Carte #3 : Carte 3");
  await tick(1000);
  assert.equal(result.marked.value, true, "the second arrival gave it 1.5 s more");
  await tick(500);
  assert.equal(result.marked.value, false);
  await unmount();
});
