import { test } from "node:test";
import assert from "node:assert/strict";
import { sharedTimers, type Clock } from "./polling.ts";

function fake() {
  const started: number[] = [];
  const stopped: unknown[] = [];
  const clock: Clock = { start: (_tick, ms) => { started.push(ms); return started.length; }, stop: (h) => { stopped.push(h); } };
  return { clock, started, stopped };
}

test("the readers of one key share one timer, removed by the last one to leave", () => {
  const f = fake();
  const t = sharedTimers(f.clock);
  t.take("sessions", () => {}, 2000);
  t.take("sessions", () => {}, 2000);
  assert.deepEqual(f.started, [2000]);
  t.give("sessions");
  assert.deepEqual(f.stopped, []);
  t.give("sessions");
  assert.deepEqual([f.stopped, t.count()], [[1], 0]);
});

test("different keys have their own timers, and giving back a timer nobody holds does nothing", () => {
  const f = fake();
  const t = sharedTimers(f.clock);
  const own = Symbol("own");
  t.take("a", () => {}, 1000);
  t.take(own, () => {}, 500);
  assert.deepEqual([f.started, t.count()], [[1000, 500], 2]);
  t.give("nobody");
  t.give(own);
  assert.deepEqual([f.stopped, t.count()], [[2], 1]);
});

test("two holders on two keys each get their own tick, and the last to give a key back stops its timer", () => {
  const f = fake();
  const t = sharedTimers(f.clock);
  const layout = t.follow(() => {}, 2000);
  const page = t.follow(() => {}, 2000);
  layout.to("boards:");
  page.to("boards:ada");
  assert.deepEqual([f.started, t.count()], [[2000, 2000], 2]);
  page.release();
  assert.deepEqual([f.stopped, t.count()], [[2], 1]);
  layout.release();
  layout.release();
  assert.deepEqual([f.stopped, t.count()], [[2, 1], 0]);
});

test("a key that changes gives the old timer back and takes the new one", () => {
  const f = fake();
  const t = sharedTimers(f.clock);
  const h = t.follow(() => {}, 1000);
  h.to("a");
  h.to("a");
  assert.deepEqual(f.started, [1000]);
  h.to("b");
  assert.deepEqual([f.started, f.stopped, t.count()], [[1000, 1000], [1], 1]);
});

test("a key's timer ticks a holder still on it: the first holder moving away leaves it to the next", () => {
  const ticks: Array<() => void> = [];
  const clock: Clock = { start: (tick) => { ticks.push(tick); return ticks.length; }, stop: () => {} };
  const t = sharedTimers(clock);
  const rang: string[] = [];
  const a = t.follow(() => rang.push("A"), 1000);
  const b = t.follow(() => rang.push("B"), 1000);
  a.to("K");
  b.to("K");
  a.to("K2");
  ticks[0]!();   // K's timer
  ticks[1]!();   // K2's timer
  assert.deepEqual(rang, ["B", "A"]);
  b.release();   // K has no holder left
  assert.equal(t.count(), 1);
});

test("a key moving onto one that another holds shares its timer", () => {
  const f = fake();
  const t = sharedTimers(f.clock);
  const a = t.follow(() => {}, 1000);
  const b = t.follow(() => {}, 1000);
  a.to("x");
  b.to("y");
  b.to("x");
  assert.deepEqual([f.started.length, f.stopped, t.count()], [2, [2], 1]);
});
