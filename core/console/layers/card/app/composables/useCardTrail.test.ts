import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { detail } from "../../test/fixtures.ts";
import { useCard } from "./useCard.ts";
import { useCardTrail } from "./useCardTrail.ts";

startEach(import.meta.url);

const card = detail({ board_name: "Le Flux" });

test("the server names the board and the card for the layout, in one read under the page's key (UX 58)", async () => {
  gateway.on("GET /api/cards/1", card);
  nuxt.route.path = "/cards/1";
  const { result, unmount } = await mountComposable(() => useCardTrail(() => "1", true));
  assert.equal(result.value?.path, "/cards/1");
  assert.deepEqual(result.value?.crumbs.map((c) => c.label), ["Le Flux", card.card.title]);
  assert.equal(gateway.to("GET /api/cards/1").length, 1);
  await unmount();
});

test("the browser reads nothing for it, and another page has none", async () => {
  const { result, unmount } = await mountComposable(() => useCardTrail(() => "1", false));
  assert.equal(result.value, null, "nothing known yet");
  assert.equal(gateway.calls.length, 0);
  await unmount();
  const off = await mountComposable(() => useCardTrail(() => "", true));
  assert.equal(off.result.value, null);
  assert.equal(gateway.calls.length, 0);
  await off.unmount();
});

test("the browser follows the page's answer without holding its read: a page seen again is not drawn from the answer kept (ADR 0102)", async () => {
  nuxt.route.path = "/cards/1";
  const { result, unmount } = await mountComposable(() => useCardTrail(() => "1", false));
  gateway.on("GET /api/cards/1", card);
  const page = await mountComposable(() => useCard(ref("1")));
  assert.deepEqual(result.value?.crumbs.map((c) => c.label), ["Le Flux", card.card.title]);
  assert.deepEqual(nuxt.held, [], "no reader counted for good among the key's");
  await page.unmount();
  await unmount();
});
