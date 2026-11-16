import { test } from "node:test";
import assert from "node:assert/strict";
import { changed, keepSame, sharedTimers, whileShown, type Clock, type Page } from "./polling.ts";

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

/** A page whose visibility the test sets, as the browser does when a tab goes to the background and comes back. */
function page() {
  const p = Object.assign(new EventTarget(), { hidden: false });
  const set = (hidden: boolean) => { p.hidden = hidden; p.dispatchEvent(new Event("visibilitychange")); };
  return { page: p as Page & EventTarget, set };
}

test("a hidden page does not tick; shown again, it ticks at once for what it missed, and only then", () => {
  const ticks: Array<() => void> = [];
  const clock: Clock = { start: (tick) => { ticks.push(tick); return ticks.length; }, stop: () => {} };
  const { page: p, set } = page();
  let rang = 0;
  whileShown(clock, () => p).start(() => { rang++; }, 2000);
  ticks[0]!();
  assert.equal(rang, 1);
  set(true);
  ticks[0]!();
  ticks[0]!();
  assert.equal(rang, 1, "nothing while hidden");
  set(false);
  assert.equal(rang, 2, "once, as soon as it is shown");
  set(true);
  set(false);
  assert.equal(rang, 2, "hidden and shown again before a tick was due: nothing missed, nothing read");
});

test("a clock stopped stops its timer and no longer hears the page", () => {
  const ticks: Array<() => void> = [];
  const stopped: unknown[] = [];
  const clock: Clock = { start: (tick) => { ticks.push(tick); return ticks.length; }, stop: (h) => { stopped.push(h); } };
  const { page: p, set } = page();
  let rang = 0;
  const shown = whileShown(clock, () => p);
  const handle = shown.start(() => { rang++; }, 1000);
  set(true);
  ticks[0]!();   // missed while hidden
  shown.stop(handle);
  set(false);
  assert.deepEqual([rang, stopped], [0, [1]]);
});

test("an answer that says the same as the data already there gives that data back; another answer, or no data yet, is the answer", () => {
  const before = { cards: [{ id: 1, state: "todo" }] };
  assert.equal(keepSame(before, { cards: [{ id: 1, state: "todo" }] }), before);
  const moved = { cards: [{ id: 1, state: "done" }] };
  assert.equal(keepSame(before, moved), moved);
  const first = { cards: [] };
  assert.equal(keepSame(undefined, first), first);
  assert.equal(keepSame(null, null), null);
});

test("a read changed when it says something else than the read before; the first read is no change, an empty one is a read", () => {
  assert.equal(changed(null, ""), false);   // nothing read yet, then a first read
  assert.equal(changed(undefined, "r1:done"), false);
  assert.equal(changed("", "r1:done"), true);   // read with no run, then with one: it started (and here already ended)
  assert.equal(changed("r1:running", "r1:done"), true);
  assert.equal(changed("r1:done", "r1:done"), false);
  assert.equal(changed("r1:done", null), false);   // nothing to read any more: nothing to read again
});
