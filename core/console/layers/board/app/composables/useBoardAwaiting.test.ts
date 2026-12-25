import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useBoardAwaiting } from "./useBoardAwaiting.ts";

startEach(import.meta.url);

test("the cards that wait on every board are unsaid until they are read, and when they cannot be: never none", async () => {
  let answer = (_: unknown) => {};
  gateway.on("GET /api/cards/counts", () => new Promise((said) => { answer = said; }));
  const { result, unmount } = await mountComposable(() => ({ awaiting: useBoardAwaiting() }));
  assert.equal(result.awaiting.value, undefined);
  answer({ boards: {}, awaiting: { flux: 2, site: 1 } });
  await settle();
  assert.equal(result.awaiting.value, 3);
  await unmount();
  gateway.on("GET /api/cards/counts", () => { throw gateway.failure(500, "boom"); });
  const failed = await mountComposable(() => ({ awaiting: useBoardAwaiting() }));
  await settle();
  assert.equal(failed.result.awaiting.value, undefined);
  await failed.unmount();
});
