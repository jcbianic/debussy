import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach, tick } from "../../../../test/composable.ts";
import { useRead } from "../../../../app/composables/useRead.ts";
import { useBoardFab } from "./useBoardFab.ts";

startEach(import.meta.url);

const listed = (id: string) => ({ id, name: id, types: [{ id: "card", label: "Carte" }], states: [], columns: [], start: "", problem: "", post: false });
const reads = () => gateway.calls.filter((c) => c.path.startsWith("/api/boards/")).map((c) => c.path);

const at = (id: string) => Object.assign(nuxt.route, { path: `/boards/${id}`, params: { id } });

/** The shell's button, on the page of the board `flux`, which its form opens on. */
async function fab() {
  at("flux");
  gateway.on("GET /api/boards", { boards: ["flux", "ops"].map(listed), total: 2, unloaded: [], pending: [] });
  for (const id of ["flux", "ops"]) gateway.on(`GET /api/boards/${id}`, { board: { id, types: [{ id: "card", label: "Carte", artifacts: [] }] } });
  return mountComposable(() => useBoardFab());
}

test("no board is read until the form opens, then the one it opens on, once", async () => {
  const { result, unmount } = await fab();
  await tick(10_000);
  assert.deepEqual([reads(), result.read.value], [[], null]);
  result.open.value = true;
  await settle();
  assert.deepEqual([result.board.value, reads(), result.read.value?.id], ["flux", ["/api/boards/flux"], "flux"]);
  await unmount();
});

test("another board chosen is read in its turn, and a form closed reads none", async () => {
  const { result, unmount } = await fab();
  result.open.value = true;
  await settle();
  result.board.value = "ops";
  await settle();
  assert.deepEqual([reads(), result.read.value?.id], [["/api/boards/flux", "/api/boards/ops"], "ops"]);
  result.open.value = false;
  await tick(10_000);
  assert.equal(reads().length, 2);
  await unmount();
});

test("opened where no board is shown, the form reads none until one is chosen", async () => {
  const { result, unmount } = await fab();
  Object.assign(nuxt.route, { path: "/", params: {} });
  result.open.value = true;
  await settle();
  assert.deepEqual([result.board.value, reads(), result.read.value], ["", [], null]);
  result.board.value = "ops";
  await settle();
  assert.deepEqual([reads(), result.read.value?.id], [["/api/boards/ops"], "ops"]);
  await unmount();
});

test("a form that closes keeps what it was drawn from; opened again on the same board, it is read again", async () => {
  const { result, unmount } = await fab();
  result.open.value = true;
  await settle();
  result.open.value = false;
  await settle();
  assert.deepEqual([result.read.value?.id, reads().length], ["flux", 1]);
  await tick(3_000);
  result.open.value = true;
  await settle();
  assert.deepEqual([result.read.value?.id, reads()], ["flux", ["/api/boards/flux", "/api/boards/flux"]]);
  await unmount();
});

test("on the page of its board the form opens on what the page holds, then on its own read, and shares no key with it: the page would be read again by the form's fetch", async () => {
  at("flux");
  gateway.on("GET /api/boards", { boards: ["flux", "ops"].map(listed), total: 2, unloaded: [], pending: [] });
  for (const id of ["flux", "ops"]) gateway.on(`GET /api/boards/${id}`, { board: { id, name: "lu", types: [] } });
  const { result, unmount } = await mountComposable(() => {
    void useRead("board-flux", () => Promise.resolve({ board: { id: "flux", name: "tenu", types: [] } }));
    return useBoardFab();
  });
  const drawn = () => result.read.value && [result.read.value.id, result.read.value.name];
  assert.equal(drawn(), null, "closed, it is drawn from nothing");
  result.open.value = true;
  await nextTick();
  assert.deepEqual(drawn(), ["flux", "tenu"]);
  await settle();
  assert.deepEqual(drawn(), ["flux", "lu"]);
  result.board.value = "ops";
  await nextTick();
  assert.equal(drawn(), null, "never another board than the one asked");
  await settle();
  assert.deepEqual([drawn(), reads()], [["ops", "lu"], ["/api/boards/flux", "/api/boards/ops"]]);
  assert.equal(nuxt.data.get("board-flux")!.peers!.size, 1, "the page alone reads its key");
  await unmount();
});

test("opened again on another board's page, the form reads that board alone", async () => {
  const { result, unmount } = await fab();
  result.open.value = true;
  await settle();
  result.open.value = false;
  await settle();
  at("ops");
  result.open.value = true;
  await settle();
  assert.deepEqual([result.board.value, reads()], ["ops", ["/api/boards/flux", "/api/boards/ops"]]);
  await unmount();
});

test("a board that cannot be read says why, until a read answers", async () => {
  const { result, unmount } = await fab();
  gateway.on("GET /api/boards/flux", () => Promise.reject(Object.assign(new Error("503"), { data: { detail: "la passerelle redémarre" } })));
  assert.equal(result.unread.value, "");
  result.open.value = true;
  await settle();
  assert.deepEqual([result.read.value, result.unread.value], [null, "la passerelle redémarre"]);
  gateway.on("GET /api/boards/flux", { board: { id: "flux", types: [] } });
  result.open.value = false;
  await settle();
  result.open.value = true;
  await settle();
  assert.deepEqual([result.read.value?.id, result.unread.value], ["flux", ""]);
  await unmount();
});
