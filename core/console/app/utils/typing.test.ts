import { test } from "node:test";
import assert from "node:assert/strict";
import { asTyped } from "./typing.ts";

const settle = async () => { for (let i = 0; i < 5; i++) await Promise.resolve(); };

/** A field whose answers come when the test says: what each ask read, and whether it was given up. */
function field() {
  const asked: { text: string; given: () => boolean; answer: () => Promise<void> }[] = [];
  let text = "";
  const { typed, stop } = asTyped((signal) => new Promise<void>((done) => {
    asked.push({ text, given: () => signal.aborted, answer: () => { done(); return settle(); } });
  }));
  return { asked, texts: () => asked.map((a) => a.text), type: (now: string) => { text = now; typed(); }, stop };
}

test("the first key asks at once, and the keys typed before its answer make one more, for what is typed by then", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = field();
  f.type("p");
  assert.deepEqual(f.texts(), ["p"]);
  f.type("pa"); f.type("pal");
  assert.deepEqual(f.texts(), ["p"], "one at a time");
  await f.asked[0]!.answer();
  assert.deepEqual(f.texts(), ["p", "pal"]);
  await f.asked[1]!.answer();
  t.mock.timers.tick(1000);
  assert.deepEqual(f.texts(), ["p", "pal"], "nothing more is owed");
  f.type("pale");
  assert.deepEqual(f.texts(), ["p", "pal", "pale"], "at rest again: at once");
});

test("an answer slow to come is given up 150 ms after the last key", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = field();
  f.type("p");
  f.type("pa");
  t.mock.timers.tick(100);
  f.type("pal");
  t.mock.timers.tick(149);
  assert.deepEqual([f.texts(), f.asked[0]!.given()], [["p"], false], "each key gives the wait again");
  t.mock.timers.tick(1);
  assert.deepEqual([f.texts(), f.asked[0]!.given()], [["p", "pal"], true]);
  await f.asked[0]!.answer();
  assert.deepEqual(f.texts(), ["p", "pal"], "the late answer of the one given up asks nothing");
});

test("a stop gives up what is under way and what is owed; the next key asks at once", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = field();
  f.type("p"); f.type("pa");
  f.stop();
  assert.equal(f.asked[0]!.given(), true);
  await f.asked[0]!.answer();
  t.mock.timers.tick(1000);
  assert.deepEqual(f.texts(), ["p"]);
  f.type("x");
  assert.deepEqual(f.texts(), ["p", "x"]);
});
