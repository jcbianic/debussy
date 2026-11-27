import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../test/composable.ts";
import { useEvolution } from "./useEvolution.ts";

startEach(import.meta.url);

const board = (id: string, is_self = false) => ({ id, name: id, is_self });
const requested = { card: { id: 214 }, session: "s-214" };

test("the gesture is there when the instance has a board of its own, read once", async () => {
  gateway.on("GET /api/boards", { boards: [board("prod"), board("sep3ey", true)], total: 2 });
  const { result, unmount } = await mountComposable(() => useEvolution());
  await settle();
  assert.equal(result.available.value, true);
  assert.equal(gateway.to("GET /api/boards").length, 1);
  await unmount();
});

test("without a board of its own the gesture is absent, and so it is while the boards are not read", async () => {
  gateway.on("GET /api/boards", { boards: [board("prod")], total: 1 });
  const { result, unmount } = await mountComposable(() => useEvolution());
  assert.equal(result.available.value, false);
  await settle();
  assert.equal(result.available.value, false);
  await unmount();
});

test("a request that cannot be read leaves the gesture absent", async () => {
  gateway.on("GET /api/boards", () => { throw gateway.failure(500, "boom"); });
  const { result, unmount } = await mountComposable(() => useEvolution());
  await settle();
  assert.equal(result.available.value, false);
  await unmount();
});

test("asking sends the text, its files and where it was asked from, and gives back the card and the session", async () => {
  gateway.on("GET /api/boards", { boards: [board("sep3ey", true)], total: 1 });
  gateway.on("POST /api/cards/requests", requested);
  const { result, unmount } = await mountComposable(() => useEvolution());
  const out = await result.ask("La colonne Revue : limite à 3", [new File(["x"], "a.txt")], "board:prod");
  assert.deepEqual(out, requested);
  assert.deepEqual(gateway.to("POST /api/cards/requests")[0]!.body, { text: "La colonne Revue : limite à 3", files: [{ name: "a.txt", data: "eA==" }], asked_from: "board:prod" });
  await unmount();
});

test("the open requests of a place are asked of the cards, open ones only", async () => {
  gateway.on("GET /api/boards", { boards: [board("sep3ey", true)], total: 1 });
  gateway.on("GET /api/cards", { cards: [{ id: 212 }], total: 1, activity: {}, board_name: "", state_label: "" });
  const { result, unmount } = await mountComposable(() => useEvolution());
  const listing = await result.open("board:prod");
  assert.deepEqual(listing.cards.map((c) => c.id), [212]);
  assert.deepEqual(gateway.to("GET /api/cards")[0]!.query, { asked_from: "board:prod", open: true });
  await unmount();
});

test("a message to a request's handler goes through its card, with its files", async () => {
  gateway.on("GET /api/boards", { boards: [board("sep3ey", true)], total: 1 });
  gateway.on("POST /api/cards/214/handler", { outcome: "queued" });
  const { result, unmount } = await mountComposable(() => useEvolution());
  await result.tell(214, "Et la colonne Test ?", [new File(["x"], "a.txt")]);
  assert.deepEqual(gateway.to("POST /api/cards/214/handler")[0]!.body, { text: "Et la colonne Test ?", files: [{ name: "a.txt", data: "eA==" }] });
  await unmount();
});
