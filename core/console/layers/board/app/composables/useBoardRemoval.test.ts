import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { useBoardRemoval } from "./useBoardRemoval.ts";

startEach(import.meta.url);

const REMOVAL = { board: "flux", name: "Flux", cards: 3, lanes: 1 };

test("what the deletion takes is read when the confirmation opens, and the typed name starts empty", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/flux/removal", REMOVAL);
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("flux")));
  assert.equal(gateway.to("GET /api/boards/flux/removal").length, 0);   // not polled, not read before it is asked
  result.typed.value = "Flu";
  result.open.value = true;
  await settle();
  assert.deepEqual(result.removal.value, REMOVAL);
  assert.equal(result.typed.value, "");
  await unmount();
});

test("deleting sends the DELETE, closes the dialog, leaves for the boards' list and reads it again", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/flux/removal", REMOVAL);
  gateway.on("DELETE /api/boards/flux", REMOVAL);
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("flux")));
  result.open.value = true;
  await settle();
  const reads = gateway.to("GET /api/boards").length;
  assert.equal(await result.remove(), true);
  assert.equal(gateway.to("DELETE /api/boards/flux").length, 1);
  assert.equal(result.open.value, false);
  assert.deepEqual(nuxt.navigations, ["/instance/boards"]);
  assert.ok(gateway.to("GET /api/boards").length > reads);
  await unmount();
});

test("a refusal stays on the dialog and the page does not leave", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/flux/removal", REMOVAL);
  gateway.on("DELETE /api/boards/flux", () => { throw gateway.failure(409, "le board flux est celui d'un poste"); });
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("flux")));
  result.open.value = true;
  await settle();
  assert.equal(await result.remove(), false);
  assert.match(result.removing.failure.value, /poste/);
  assert.equal(result.open.value, true);
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});

test("from a list, the board is the one asked for: its removal is read, and it is the one deleted", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/autre/removal", { board: "autre", name: "Autre", cards: 0, lanes: 2 });
  gateway.on("DELETE /api/boards/autre", { board: "autre", name: "Autre", cards: 0, lanes: 2 });
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("")));
  result.ask("autre");
  await settle();
  assert.equal(result.open.value, true);
  assert.deepEqual(result.removal.value, { board: "autre", name: "Autre", cards: 0, lanes: 2 });
  assert.equal(await result.remove(), true);
  assert.equal(gateway.to("DELETE /api/boards/autre").length, 1);
  await unmount();
});
