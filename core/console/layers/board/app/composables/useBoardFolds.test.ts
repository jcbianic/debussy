import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { splitFolded } from "../../../../app/utils/tile.ts";
import { useBoardFolds } from "./useBoardFolds.ts";

startEach(import.meta.url);

const split = (parent: number, cards: number[]) => ({ parent, title: "", cards: cards.map((id) => ({ id })), done: 0, total: cards.length, waiting: 0, columns: [] });
const SPLITS = [split(40, [41, 42]), split(50, [51])];
const open = (narrowed = false, board = "flux") => mountComposable(() => useBoardFolds(board, () => SPLITS as never, () => narrowed));
const cookie = (board: string) => nuxt.states.get(`cookie:board-parents-${board}`);
const seed = (board: string, value: unknown) => { nuxt.states.set(`cookie:board-parents-${board}`, ref(value)); };

test("folding a mother clears the gestures made on her sub-cards, not those on another's or on a card with none", async () => {
  const { result, unmount } = await open();
  for (const id of [41, 42, 51, 7]) result.fold(id, true);
  result.foldSplit(40, true);
  assert.deepEqual(result.folds.value.cards, { 51: true, 7: true });
  assert.deepEqual(result.folds.value.splits, { 40: true });
  await unmount();
});

test("a gesture on one card does not change its mother's order", async () => {
  const { result, unmount } = await open();
  result.foldSplit(40, true);
  result.fold(41, false);
  assert.equal(splitFolded(result.folds.value, 40), true);
  assert.deepEqual(result.folds.value.cards, { 41: false });
  await unmount();
});

test("folding all flips dense and resets the mothers and the gestures", async () => {
  const { result, unmount } = await open();
  result.foldSplit(40, true);
  result.fold(51, true);
  result.foldAll();
  assert.equal(result.folds.value.dense, true);
  assert.deepEqual(result.folds.value.splits, {});
  assert.deepEqual(result.folds.value.cards, {});
  assert.equal(splitFolded(result.folds.value, 40), true);
  await unmount();
});

test("none of it reaches the gateway", async () => {
  const { result, unmount } = await open();
  result.foldSplit(40, true);
  result.fold(7, true);
  result.foldAll();
  assert.deepEqual(gateway.calls, []);
  await unmount();
});

test("a cookie that folds a mother is read at the first read, before any wait", async () => {
  seed("flux", { 40: true });
  const { result, unmount } = await open();
  assert.equal(splitFolded(result.folds.value, 40), true);
  assert.deepEqual(result.folds.value.splits, { 40: true });
  await unmount();
});

test("a click writes this board's cookie and leaves another board's alone", async () => {
  seed("autre", { 40: false });
  const { result, unmount } = await open();
  result.foldSplit(40, true);
  assert.deepEqual(cookie("flux")!.value, { 40: true });
  assert.deepEqual(cookie("autre")!.value, { 40: false });
  await unmount();
});

test("the order of a mother that is gone is dropped at the write, kept while the page is narrowed", async () => {
  seed("flux", { 99: true });
  const wide = await open();
  wide.result.foldSplit(40, true);
  assert.deepEqual(cookie("flux")!.value, { 40: true });
  await wide.unmount();
  seed("flux", { 99: true });
  const narrow = await open(true);
  narrow.result.foldSplit(40, true);
  assert.deepEqual(cookie("flux")!.value, { 99: true, 40: true });
  await narrow.unmount();
});

test("at the read, a mother that is gone and a value that is no boolean are ignored", async () => {
  seed("flux", { 40: true, 99: true, 50: "yes" });
  const { result, unmount } = await open();
  assert.deepEqual(result.folds.value.splits, { 40: true });
  await unmount();
});

test("folding all deletes this board's cookie only", async () => {
  seed("flux", { 40: true });
  seed("autre", { 40: true });
  const { result, unmount } = await open();
  result.foldAll();
  assert.equal(cookie("flux")!.value, null);
  assert.deepEqual(cookie("autre")!.value, { 40: true });
  await unmount();
});
