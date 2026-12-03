import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useCardContract } from "./useCardContract.ts";

startEach(import.meta.url);

const GRID = { type: "framing", criteria: 1, promised: 1, tickets: 0, promise: null, outside: [], rows: [{ id: "C1", text: "Un", cells: [{ proof: "test", state: "promised", found: [], missing: [], why: "" }], tickets: [] }] };

test("the contract is the one the card's read carries: the same key, one request, nothing more", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: GRID });
  const { result, unmount } = await mountComposable(() => useCardContract(ref("7")));
  await settle();
  assert.deepEqual(JSON.parse(JSON.stringify(result.contract.value)), GRID);
  assert.equal(gateway.to("GET /api/cards/7").length, 1);
  await unmount();
});

test("a card with no contract reads none, and the read follows the card when the grid is deposited", async () => {
  let contract: unknown = null;
  gateway.on("GET /api/cards/7", () => ({ card: { id: 7 }, contract }));
  const { result, unmount } = await mountComposable(() => useCardContract(ref("7")));
  await settle();
  assert.equal(result.contract.value, null);
  contract = GRID;
  await tick(60_000);
  assert.deepEqual(JSON.parse(JSON.stringify(result.contract.value)), GRID);
  await unmount();
});
