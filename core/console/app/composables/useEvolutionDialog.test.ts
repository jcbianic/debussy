import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../test/composable.ts";
import { useEvolutionDialog } from "./useEvolutionDialog.ts";

startEach(import.meta.url);

const boards = { boards: [{ id: "sep3ey", name: "Medicis", is_self: true }], total: 1 };

test("the request is asked from the place it is given, then the Director is led to the card's conversation", async () => {
  gateway.on("GET /api/boards", boards);
  gateway.on("POST /api/cards/requests", { card: { id: 214 }, session: "s-214" });
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "card:12"));
  await settle();
  result.open.value = true;
  result.message.value = "Limite à 3";
  assert.equal(await result.submit(), true);
  assert.deepEqual((gateway.to("POST /api/cards/requests")[0]!.body as { asked_from: string }).asked_from, "card:12");
  assert.deepEqual(nuxt.navigations, ["/cards/214?vue=echange"]);
  assert.equal(result.open.value, false);
  assert.equal(result.message.value, "");
  await unmount();
});

test("a refusal stays in the dialog, open, with its draft", async () => {
  gateway.on("GET /api/boards", boards);
  gateway.on("POST /api/cards/requests", () => { throw gateway.failure(409, "Le board de l'instance n'existe pas."); });
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  result.open.value = true;
  result.message.value = "Limite à 3";
  assert.equal(await result.submit(), false);
  assert.match(result.failure.value, /n'existe pas/);
  assert.equal(result.open.value, true);
  assert.equal(result.message.value, "Limite à 3");
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});

test("an empty draft asks nothing", async () => {
  gateway.on("GET /api/boards", boards);
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  assert.equal(await result.submit(), false);
  assert.equal(gateway.to("POST /api/cards/requests").length, 0);
  await unmount();
});

test("the board's name is the target the composer shows; none without a board of its own", async () => {
  gateway.on("GET /api/boards", boards);
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  await settle();
  assert.equal(result.target.value, "Medicis");
  assert.equal(result.available.value, true);
  await unmount();
});
