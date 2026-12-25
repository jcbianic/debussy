import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { usePolledRead } from "../../../../app/composables/usePolledRead.ts";
import { useBoardRemoval } from "./useBoardRemoval.ts";

startEach(import.meta.url);

const REMOVAL = { board: "flux", name: "Flux", cards: 3 };

test("what the deletion takes is read when the confirmation opens, and the typed name starts empty", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/flux/removal", REMOVAL);
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("flux")));
  assert.equal(gateway.to("GET /api/boards/flux/removal").length, 0);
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

test("who left while the board was being deleted stays where they went", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("flux")));
  assert.deepEqual(await ledOnceGone("DELETE /api/boards/flux", REMOVAL, result.remove), []);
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
  gateway.on("GET /api/boards/autre/removal", { board: "autre", name: "Autre", cards: 0 });
  gateway.on("DELETE /api/boards/autre", { board: "autre", name: "Autre", cards: 0 });
  const { result, unmount } = await mountComposable(() => useBoardRemoval(shallowRef("")));
  result.ask("autre");
  await settle();
  assert.equal(result.open.value, true);
  assert.deepEqual(result.removal.value, { board: "autre", name: "Autre", cards: 0 });
  assert.equal(await result.remove(), true);
  assert.equal(gateway.to("DELETE /api/boards/autre").length, 1);
  await unmount();
});

test("nothing is polled while the board is being deleted, whatever the outcome", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/boards/flux/removal", REMOVAL);
  gateway.on("GET /api/probe", { ok: true });
  const { result, unmount } = await mountComposable(() => { const r = useBoardRemoval(shallowRef("flux")); usePolledRead("probe", () => $fetch("/api/probe"), { ms: 1000 }); return r; });
  gateway.on("DELETE /api/boards/flux", () => { mock.timers.tick(3000); throw gateway.failure(409, "refusé"); });
  const before = gateway.to("GET /api/probe").length;
  assert.equal(await result.remove(), false);
  assert.equal(gateway.to("GET /api/probe").length, before, "no tick read while the delete was going");
  await tick(1000);
  assert.ok(gateway.to("GET /api/probe").length > before, "and polling resumed after the refusal");
  await unmount();
});
