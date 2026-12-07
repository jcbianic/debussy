import { test } from "node:test";
import assert from "node:assert/strict";
import { closeThenReframe, type ThreadRowBox } from "./threadsReframe.ts";

const setup = (before: [string, number][], after: [string, number][]) => {
  const revealed: string[] = [];
  let list = before;
  const box = ([key, top]: [string, number]): ThreadRowBox => ({ key, top, bottom: top + 40, reveal: () => revealed.push(key) });
  const env = { rows: () => list.map(box), height: () => 800, settle: async () => {} };
  const close = (ok: boolean) => async () => { if (ok) list = after; return ok; };
  return { env, close, revealed };
};

test("no row left in the window: the row that took the closed one's place is revealed", async () => {
  const s = setup([["a", -900], ["b", -800], ["c", -700]], [["a", -900], ["c", -800]]);
  assert.equal(await closeThenReframe("b", s.close(true), s.env), true);
  assert.deepEqual(s.revealed, ["c"]);
});

test("the last row closed: the nearest row is revealed", async () => {
  const s = setup([["a", -900], ["b", -800]], [["a", -900]]);
  await closeThenReframe("b", s.close(true), s.env);
  assert.deepEqual(s.revealed, ["a"]);
});

test("rows already visible: nothing moves", async () => {
  const s = setup([["a", 100], ["b", 200]], [["a", 100]]);
  await closeThenReframe("b", s.close(true), s.env);
  assert.deepEqual(s.revealed, []);
});

test("a refused closing touches nothing", async () => {
  const s = setup([["a", -900], ["b", -800]], [["a", -900]]);
  assert.equal(await closeThenReframe("b", s.close(false), s.env), false);
  assert.deepEqual(s.revealed, []);
});
