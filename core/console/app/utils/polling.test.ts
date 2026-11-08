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
