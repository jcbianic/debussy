import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, start, stop, tick } from "../../../../test/composable.ts";
import { useBoardTalk } from "./useBoardTalk.ts";

beforeEach(start);
afterEach(stop);

const board = (id: string, name: string) => ({ id, name, icon: "kanban", color: "", problem: "" });
const master = (id: string, status = "done") => ({ id, name: `master-${id}`, status, pending: 0, archived: false });
const listing = (boards: unknown[], masters: Record<string, unknown> = {}) => ({ boards, total: boards.length, unloaded: [], pending: [], masters });
const open = () => mountComposable(() => useBoardTalk());

test("a board has a card, whose master is the one the list carries, and whose label is « Master » while the instance has one board", async () => {
  gateway.on("GET /api/boards", listing([board("flux", "Le flux")], { flux: master("s1") }));
  const { result, unmount } = await open();
  assert.deepEqual(result.cards.value.map((c) => [c.board.id, c.master?.name, c.label]), [["flux", "master-s1", "Master"]]);
  assert.equal(result.open.value, false);
  await unmount();
});

test("among several boards each card carries the board's name, and one with no master yet has none", async () => {
  gateway.on("GET /api/boards", listing([board("a", "Alpha"), board("b", "Beta")], { b: master("s2") }));
  const { result, unmount } = await open();
  assert.deepEqual(result.cards.value.map((c) => [c.label, c.master?.id ?? null]), [["Alpha", null], ["Beta", "s2"]]);
  await unmount();
});

test("a panel opens on a board and closes; its conversation is read only while it is open", async () => {
  gateway.on("GET /api/boards", listing([board("flux", "Le flux")], { flux: master("s1") }));
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "master-s1", status: "done" }, runs: [], messages: [], steps: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await open();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  result.talking.value = "flux";
  await tick(0);
  assert.equal(result.open.value, true);
  assert.equal(result.board.value?.name, "Le flux");
  assert.equal(result.master.value?.id, "s1");
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  result.open.value = false;
  assert.equal(result.talking.value, "");
  await unmount();
});

test("what is told goes through the board, the draft empties, and the list is read again: the master it made is in it", async () => {
  gateway.on("GET /api/boards", listing([board("flux", "Le flux")]));
  gateway.on("POST /api/boards/flux/master", { outcome: "started", name: "master-flux", session: "s1" });
  const { result, unmount } = await open();
  result.talking.value = "flux";
  result.message.value = "Où en est-on ?";
  gateway.on("GET /api/boards", listing([board("flux", "Le flux")], { flux: master("s1", "starting") }));
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to("POST /api/boards/flux/master").map((c) => c.body), [{ text: "Où en est-on ?" }]);
  assert.equal(result.message.value, "");
  assert.equal(result.master.value?.status, "starting");
  await unmount();
});

test("a refused message stays in the draft, and says why", async () => {
  gateway.on("GET /api/boards", listing([board("flux", "Le flux")]));
  gateway.on("POST /api/boards/flux/master", () => { throw gateway.failure(409, "Debussy est en pause"); });
  const { result, unmount } = await open();
  result.talking.value = "flux";
  result.message.value = "Bonjour";
  assert.equal(await result.tell(), false);
  assert.equal(result.message.value, "Bonjour");
  assert.match(result.telling.failure.value, /pause/);
  await unmount();
});
