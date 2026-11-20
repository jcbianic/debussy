import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick, settle } from "../../test/composable.ts";
import type { JournalLine } from "../utils/journal.ts";
import { useJournal } from "./useJournal.ts";

startEach(import.meta.url);

const line = (id: number, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", owner: "card:1", owner_name: "T", parent: "board:b", kind: "state", text: "x",
  note: "", to: 0, label: "", weight: "fact", role: "moves", tone: "", state: "", state_label: "", state_rank: -1, state_ranks: 0, state_end: "", file: null, ...more,
});
const page = (ids: number[], more = false) => ({ lines: ids.map((id) => line(id)), more, day: "" });
const ids = (r: { lines: { value: JournalLine[] } }) => r.lines.value.map((l) => l.id);
const asked = () => gateway.to("GET /api/journal").map((c) => c.query);

test("it reads the page the gateway gives first, at the scope named", async () => {
  gateway.on("GET /api/journal", page([3, 4], true));
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:debussy"));
  assert.deepEqual(ids(result), [3, 4]);
  assert.equal(result.more.value, true);
  assert.deepEqual(asked(), [{ scope: "board:debussy" }]);
  await unmount();
});

test("polled, it asks only for what is newer than the newest place and adds it, never reading the page again", async () => {
  gateway.on("GET /api/journal", page([3, 4]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  gateway.on("GET /api/journal", page([5]));
  await tick(2000);
  assert.deepEqual(ids(result), [3, 4, 5]);
  gateway.on("GET /api/journal", page([]));
  await tick(2000);
  assert.deepEqual(ids(result), [3, 4, 5]);
  assert.deepEqual(asked(), [{ scope: "*" }, { scope: "*", after: 4 }, { scope: "*", after: 5 }]);
  await unmount();
});

test("a card's page asks for the newer lines when its journal grew, and not on a tick", async () => {
  gateway.on("GET /api/journal", page([1, 2]));
  const grown = ref(2);
  const { result, unmount } = await mountComposable(() => useJournal(() => "card:1", { changed: () => grown.value }));
  await tick(6000);
  assert.equal(asked().length, 1);
  gateway.on("GET /api/journal", page([3]));
  grown.value = 3;
  await settle();
  assert.deepEqual(ids(result), [1, 2, 3]);
  assert.deepEqual(asked().at(-1), { scope: "card:1", after: 2 });
  await unmount();
});

test("a page of newer lines that says more remains is followed by the next", async () => {
  gateway.on("GET /api/journal", page([1]));
  const { result, unmount } = await mountComposable(() => useJournal(() => "*", { poll: true }));
  gateway.on("GET /api/journal", (c: { query?: Record<string, unknown> }) => (c.query?.after === 1 ? page([2, 3], true) : page([4])));
  await tick(2000);
  assert.deepEqual(ids(result), [1, 2, 3, 4]);
  await unmount();
});

test("older lines are asked for `before` the oldest place held, page after page with no cap on all of them", async () => {
  gateway.on("GET /api/journal", page([7, 8], true));
  const { result, unmount } = await mountComposable(() => useJournal(() => "board:b"));
  gateway.on("GET /api/journal", page([5, 6], true));
  await result.older();
  assert.deepEqual(ids(result), [5, 6, 7, 8]);
  assert.equal(result.more.value, true);
  gateway.on("GET /api/journal", page([1, 2, 3, 4], false));
  await result.older();
  assert.deepEqual(ids(result), [1, 2, 3, 4, 5, 6, 7, 8]);
  assert.equal(result.more.value, false);
  assert.deepEqual(asked().slice(1), [{ scope: "board:b", before: 7 }, { scope: "board:b", before: 5 }]);
  await unmount();
});

test("a change of scope, of state or of whose lines starts again from the first page", async () => {
  gateway.on("GET /api/journal", page([3, 4], true));
  const at = ref("board:a");
  const state = ref("");
  const { result, unmount } = await mountComposable(() => useJournal(() => at.value, { state: () => state.value }));
  gateway.on("GET /api/journal", page([1, 2]));
  await result.older();
  assert.deepEqual(ids(result), [1, 2, 3, 4]);
  gateway.on("GET /api/journal", page([9]));
  at.value = "board:b";
  await settle();
  assert.deepEqual(ids(result), [9]);
  state.value = "build";
  await settle();
  result.who.value = "director";
  await settle();
  assert.deepEqual(asked().slice(-2), [{ scope: "board:b", state: "build" }, { scope: "board:b", actor: "director", state: "build" }]);
  assert.deepEqual(ids(result), [9]);
  await unmount();
});
