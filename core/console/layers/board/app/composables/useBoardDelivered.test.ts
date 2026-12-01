import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { LEDGER } from "../../../../app/utils/polling.ts";
import { useBoardDelivered } from "./useBoardDelivered.ts";

startEach(import.meta.url);

const DELIVERED = { board: "flux", board_name: "Flux", total: 1, themes: [{ theme: "Quota", cards: 1 }], cards: [], parents: [] };

test("nothing is read while the tab is hidden, and the delivered is read once it is shown", async () => {
  gateway.on("GET /api/cards/board/flux/delivered", DELIVERED);
  const shown = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardDelivered(shallowRef("flux"), shallowRef(""), () => shown.value));
  await tick(60_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/delivered").length, 0);
  shown.value = true;
  await settle();
  assert.deepEqual(result.delivered.value, DELIVERED);
  assert.equal(result.ready.value, true);
  await unmount();
});

test("the search goes with the read, and a new search is read again", async () => {
  gateway.on("GET /api/cards/board/flux/delivered", DELIVERED);
  const search = shallowRef("");
  const { unmount } = await mountComposable(() => useBoardDelivered(shallowRef("flux"), search, () => true));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/delivered").at(-1)?.query?.q, undefined);   // no search, no parameter
  search.value = "quota";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/delivered").at(-1)?.query, { q: "quota" });
  await unmount();
});

test("the read is made again when the ledger moves, not on a timer", async () => {
  gateway.on("GET /api/cards/board/flux/delivered", DELIVERED);
  const { unmount } = await mountComposable(() => useBoardDelivered(shallowRef("flux"), shallowRef(""), () => true));
  try {
    LEDGER.said("g:1");
    await tick(5000);
    assert.equal(gateway.to("GET /api/cards/board/flux/delivered").length, 1);
    LEDGER.said("g:2");
    await tick(0);
    assert.equal(gateway.to("GET /api/cards/board/flux/delivered").length, 2);
  } finally {
    LEDGER.lost();
    await unmount();
  }
});

test("a board that cannot be read says why and keeps nothing", async () => {
  gateway.on("GET /api/cards/board/ghost/delivered", () => { throw gateway.failure(404, "introuvable"); });
  const { result, unmount } = await mountComposable(() => useBoardDelivered(shallowRef("ghost"), shallowRef(""), () => true));
  await settle();
  assert.equal(result.delivered.value, null);
  assert.ok(result.failure.value);
  await unmount();
});

test("the agent the board is narrowed to goes with the read, and a new agent is read again", async () => {
  gateway.on("GET /api/cards/board/flux/delivered", DELIVERED);
  const agent = shallowRef("");
  const { unmount } = await mountComposable(() => useBoardDelivered(shallowRef("flux"), shallowRef(""), () => true, agent));
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/delivered").at(-1)?.query, {});   // no agent, no parameter
  agent.value = "vivaldi";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/delivered").at(-1)?.query, { agent: "vivaldi" });
  await unmount();
});
