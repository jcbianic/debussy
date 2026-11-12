import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardCost } from "./useCardCost.ts";

startEach(import.meta.url);

const split = { card: 1, total_usd: 2, parts: [], models: [], families: [], phases: [] };

test("the cost is read once the tab shows it and again when the card moved, never while hidden nor on a tick", async () => {
  gateway.on("GET /api/cards/1/cost", split);
  const shown = ref(false);
  const moved = ref(1);
  const { result, unmount } = await mountComposable(() => useCardCost(ref("1"), shown, () => moved.value));
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/cost").length, 0, "hidden, nothing is read");
  shown.value = true;
  await settle();
  assert.equal(result.data.value?.total_usd, 2);
  assert.equal(gateway.to("GET /api/cards/1/cost").length, 1);
  const before = result.data.value;
  moved.value = 2;
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/cost").length, 2);
  assert.equal(result.data.value, before, "an answer that says the same leaves the data as it is");
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/cost").length, 2, "no tick");
  await unmount();
});
