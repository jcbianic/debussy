import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { detail } from "../../test/fixtures.ts";
import { useCardPage } from "./useCardPage.ts";

startEach(import.meta.url);

test("a card reads its journal and its digest, the slowest reads of the page, on their tab alone", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [] }));
  gateway.on("GET /api/journal", { lines: [], next: null });
  gateway.on("GET /api/journal/digest", { scope: "card:1" });
  const asked = () => ["GET /api/journal", "GET /api/journal/digest"].map((r) => gateway.to(r).length);
  nuxt.route.query = { vue: "echange" };
  const { unmount } = await mountComposable(() => useCardPage(ref("1")));
  await settle();
  assert.deepEqual(asked(), [0, 0]);
  nuxt.route.query = { vue: "journal" };
  await settle();
  assert.deepEqual(asked(), [1, 1]);
  await unmount();
});
