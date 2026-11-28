import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { useInstanceSkinsTally } from "./useInstanceSkinsTally.ts";

startEach(import.meta.url);

test("the tab Skins counts the palettes and the styles together, narrowed by a term, and the term reads nothing", async () => {
  gateway.on("GET /api/palettes", () => [{ word: "dusk", name: "Crépuscule", source: "acme/s" }, { word: "dawn", name: "", source: "acme/t" }]);
  gateway.on("GET /api/styles", () => [{ word: "partition", name: "Partition", source: "acme/s" }]);
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => useInstanceSkinsTally(() => true, () => term.value));
  await settle();
  assert.deepEqual(result.tallies[tk("instance.skins.kind")]!.value, { "acme/s": 2, "acme/t": 1 });
  term.value = "crepuscule";
  await settle();
  assert.deepEqual(result.tallies[tk("instance.skins.kind")]!.value, { "acme/s": 1 });
  assert.equal(gateway.to("GET /api/palettes").length, 1);
  assert.equal(gateway.to("GET /api/styles").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/palettes").length, 2);
  await unmount();
});
