import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../test/composable.ts";
import { useMentions } from "./useMentions.ts";

startEach(import.meta.url);

test("`#` asks the search route, by what was typed, eight cards at a time, and the cards come back as mentions", async () => {
  gateway.on("GET /api/cards/search", { cards: [{ id: 99, title: "Palette", board: "self", board_name: "Self", state: "draft", state_label: "Brouillon", archived: false }] });
  const { result, unmount } = await mountComposable(() => useMentions());
  assert.deepEqual(await result("#", "99"), [{ id: "99", label: "Palette · carte 99", insert: "carte Palette (id: 99)" }]);
  assert.deepEqual(gateway.to("GET /api/cards/search").map((c) => c.query), [{ q: "99", limit: 8 }]);
  assert.equal(gateway.to("GET /api/cards").length, 0);
  await unmount();
});

test("a search that fails proposes nothing and throws nothing", async () => {
  gateway.on("GET /api/cards/search", () => { throw gateway.failure(500, "down"); });
  const { result, unmount } = await mountComposable(() => useMentions());
  assert.deepEqual(await result("#", "x"), []);
  await unmount();
});
