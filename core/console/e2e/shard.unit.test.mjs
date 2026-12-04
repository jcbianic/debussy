// The shards of an e2e file: which shard a process is, the chapters read from a source, how they are shared, and which tests a shard declares.
import { test } from "node:test";
import assert from "node:assert/strict";
import { assign, chapters, shardOf, sharded } from "./shard.mjs";

const SOURCE = [
  'test("a first test, before any chapter", () => {});',
  'chapter("door");',
  'test("d1", () => {});',
  'test("d2", () => {});',
  'test("d3", () => {});',
  'chapter("boards");',
  'test("b1", () => {});',
  'for (const x of [1, 2]) {',
  '  test(`b2 ${x}`, () => {});',
  '}',
  'chapter("cards");',
  'test("c1", () => {});',
  'chapter("queue", { alone: true });',
  'test("q1", () => {});',
  'chapter("closing", { every: true });',
  'test("no error", () => {});',
  'test("stop", () => {});',
].join("\n");

test("a process with no E2E_SHARD is the one shard; i/n and alone are read, and anything else refused", () => {
  assert.deepEqual(shardOf(undefined), { index: 1, count: 1 });
  assert.deepEqual(shardOf("alone"), { index: -1, count: 1 });
  assert.deepEqual(shardOf("2/3"), { index: 2, count: 3 });
  for (const bad of ["0/3", "4/3", "1/0", "1", "a/b", "1/3/4"]) assert.throws(() => shardOf(bad), /E2E_SHARD/, bad);
});

test("the chapters are read in order with their tests, a test in a loop counted once, and those before the first chapter are one", () => {
  assert.deepEqual(chapters(SOURCE), [
    { name: "", every: false, alone: false, tests: 1 },
    { name: "door", every: false, alone: false, tests: 3 },
    { name: "boards", every: false, alone: false, tests: 2 },
    { name: "cards", every: false, alone: false, tests: 1 },
    { name: "queue", every: false, alone: true, tests: 1 },
    { name: "closing", every: true, alone: false, tests: 2 },
  ]);
  assert.deepEqual(chapters('chapter("a");\ntest("x", () => {});').map((c) => c.name), ["a"], "no empty chapter before the first");
  assert.throws(() => chapters('chapter("a");\nchapter("a");'), /opened twice/);
});

test("the largest chapter goes first to the least loaded shard, the first of them on a tie, the closing one to every shard, the same on every call", () => {
  const shards = assign(chapters(SOURCE), 2);
  assert.deepEqual(Object.fromEntries(shards), { closing: 0, queue: -1, door: 1, boards: 2, "": 2, cards: 1 });
  assert.deepEqual(Object.fromEntries(assign(chapters(SOURCE), 1)), { closing: 0, queue: -1, door: 1, boards: 1, "": 1, cards: 1 });
  assert.deepEqual(assign(chapters(SOURCE), 2), shards);
});

/** The titles of the tests a shard declares, running SOURCE's lines that call test and chapter. */
function declared(value) {
  const titles = [];
  const { test: t, chapter } = sharded((title) => titles.push(title), SOURCE, value);
  t("a first test, before any chapter");
  chapter("door"); t("d1"); t("d2"); t("d3");
  chapter("boards"); t("b1"); for (const x of [1, 2]) t(`b2 ${x}`);
  chapter("cards"); t("c1");
  chapter("queue", { alone: true }); t("q1");
  chapter("closing", { every: true }); t("no error"); t("stop");
  return titles;
}

test("a shard declares its chapters' tests in the file's order, then the closing ones; the shard alone, the chapters that need the machine; the whole file, every test", () => {
  assert.deepEqual(declared("1/2"), ["d1", "d2", "d3", "c1", "no error", "stop"]);
  assert.deepEqual(declared("2/2"), ["a first test, before any chapter", "b1", "b2 1", "b2 2", "no error", "stop"]);
  assert.deepEqual(declared("alone"), ["q1", "no error", "stop"]);
  assert.deepEqual(declared(undefined), ["a first test, before any chapter", "d1", "d2", "d3", "b1", "b2 1", "b2 2", "c1", "q1", "no error", "stop"]);
});

test("a chapter the source does not show on a line of its own is refused, not run in every shard", () => {
  const { chapter } = sharded(() => {}, SOURCE, "1/2");
  assert.throws(() => chapter("nowhere"), /not read from the source/);
});
