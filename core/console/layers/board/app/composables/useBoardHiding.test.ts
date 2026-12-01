import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { ref } from "vue";
import { useBoardHiding } from "./useBoardHiding.ts";

startEach(import.meta.url);

test("hiding a board puts it away on the gateway, then reads the list again for the bar and for the page that searches, without a reload", async () => {
  gateway.on("PUT /api/boards/flux/hidden", {});
  const { result, unmount } = await mountComposable(() => useBoardHiding(ref("flu")));
  await result.set("flux", false);
  assert.equal(gateway.to("PUT /api/boards/flux/hidden").length, 1);
  assert.deepEqual(nuxt.refreshed, [["boards:", "boards:flu"]]);   // the bar reads `boards:`, the page `boards:<what it searches>`
  assert.equal(nuxt.reloads, 0);
  await unmount();
});

test("showing a board again deletes its hiding, and a refusal is said readably and leaves the act free", async () => {
  gateway.on("DELETE /api/boards/flux/hidden", {});
  const { result, unmount } = await mountComposable(() => useBoardHiding(ref("")));
  await result.set("flux", true);
  assert.equal(gateway.to("DELETE /api/boards/flux/hidden").length, 1);
  assert.deepEqual(nuxt.refreshed, [["boards:"]]);   // no search: one key
  gateway.on("PUT /api/boards/flux/hidden", () => { throw gateway.failure(409, "pas de login", "NO_LOGIN"); });
  await result.set("flux", false);
  assert.match(result.failure.value, /pas de login/);
  assert.equal(result.busy.value, false);
  await unmount();
});
