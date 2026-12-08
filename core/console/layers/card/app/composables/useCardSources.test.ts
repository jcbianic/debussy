import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardSources } from "./useCardSources.ts";

startEach(import.meta.url);

test("each text shown is read once, line by line; an image is not read, nor a file that cannot be", async () => {
  gateway.on("GET /api/cards/42/artifacts/5/source", { lines: ["# Cadrage", "", "Le but"] });
  gateway.on("GET /api/cards/42/artifacts/6/source", () => { throw gateway.failure(404, "introuvable"); });
  const shown = ref([{ id: 5, name: "cadrage.md" }, { id: 6, name: "notes.txt" }, { id: 7, name: "visuel.png" }]);
  const { result, unmount } = await mountComposable(() => useCardSources(() => "42", () => shown.value));
  await tick(0);
  assert.deepEqual(result.value, { 5: { lines: ["# Cadrage", "", "Le but"] } });
  shown.value = [{ id: 5, name: "cadrage.md" }];
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/artifacts/5/source").length, 1);
  assert.equal(gateway.to("GET /api/cards/42/artifacts/7/source").length, 0);
  await unmount();
});
