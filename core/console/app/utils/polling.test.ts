import { test } from "node:test";
import assert from "node:assert/strict";
import { breathing, changed, changing, keepSame, ledgerFeed, renderMark, sharedTimers, streaming, whileShown, type Stream, type Clock, type Page } from "./polling.ts";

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
  ticks[0]!();
  ticks[1]!();
  assert.deepEqual(rang, ["B", "A"]);
  b.release();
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
  ticks[0]!();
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

test("an answer that changed in one row keeps the rows that say the same as before: only what draws the changed one draws again", () => {
  const before = { board: { id: "flux", name: "Flux" }, cards: [{ id: 1, state: "todo", tags: ["a"] }, { id: 2, state: "todo", tags: ["b"] }] };
  const answer = { board: { id: "flux", name: "Flux" }, cards: [{ id: 1, state: "todo", tags: ["a"] }, { id: 2, state: "done", tags: ["b"] }] };
  const kept = keepSame(before, answer);
  assert.deepEqual(kept, answer);
  assert.notEqual(kept, before);
  assert.equal(kept.board, before.board);
  assert.equal(kept.cards[0], before.cards[0]);
  assert.notEqual(kept.cards[1], before.cards[1]);
  assert.equal(kept.cards[1]!.tags, before.cards[1]!.tags);   // within the changed row too
  assert.deepEqual(answer.cards[0], { id: 1, state: "todo", tags: ["a"] });   // the answer is copied where it shares, never changed
  assert.notEqual(answer.cards[0], before.cards[0]);
  const grown = keepSame(kept, { ...answer, cards: [...answer.cards, { id: 3, state: "todo", tags: [] }] });
  assert.deepEqual([grown.cards.length, grown.cards[0] === before.cards[0], grown.board === before.board], [3, true, true]);
  assert.equal(keepSame(grown, answer).cards[1], kept.cards[1]);   // a row gone: the others are kept
});

test("rows that moved are kept wherever they are: a row that comes or goes above them, or a new order, draws only what changed", () => {
  const row = (id: number, state = "todo") => ({ card: { id, state }, tags: [] as string[] });
  const before = { todo: [row(1), row(2), row(3)], done: [row(4, "done")] };
  const moved = keepSame(before, { todo: [row(2), row(3)], done: [row(1, "done"), row(4, "done")] });   // card 1 moved to done, at its head
  assert.deepEqual([moved.todo[0] === before.todo[1], moved.todo[1] === before.todo[2], moved.done[1] === before.done[0]], [true, true, true]);
  assert.deepEqual(moved.done[0], row(1, "done"));
  const turned = keepSame(before, { ...before, todo: [row(3), row(1), row(2)] });
  assert.deepEqual(turned.todo.map((r) => before.todo.indexOf(r)), [2, 0, 1]);
  const twins = { rows: [{ n: 1 }, { n: 1 }, { n: 2 }] };
  const shifted = keepSame(twins, { rows: [{ n: 0 }, { n: 1 }, { n: 1 }, { n: 2 }] });
  assert.deepEqual(shifted.rows.map((r) => twins.rows.indexOf(r)).sort(), [-1, 0, 1, 2]);   // rows that say the same are each kept once
});

test("the data kept is said once: the reads that follow compare the answer to what it said when it was kept", () => {
  let told = 0;
  const counted = (cards: unknown[]) => ({ cards, toJSON() { told += 1; return { cards }; } });
  const first = counted([{ id: 1 }]);
  assert.equal(keepSame(first, counted([{ id: 1 }])), first);
  told = 0;
  assert.equal(keepSame(first, counted([{ id: 1 }])), first);
  assert.equal(told, 1);
  const moved = counted([{ id: 2 }]);
  assert.equal(keepSame(first, moved), moved);
  told = 0;
  assert.equal(keepSame(moved, counted([{ id: 2 }])), moved);
  assert.equal(told, 1);
});

test("a read changed when it says something else than the read before; the first read is no change, an empty one is a read", () => {
  assert.equal(changed(null, ""), false);
  assert.equal(changed(undefined, "r1:done"), false);
  assert.equal(changed("", "r1:done"), true);
  assert.equal(changed("r1:running", "r1:done"), true);
  assert.equal(changed("r1:done", "r1:done"), false);
  assert.equal(changed("r1:done", null), false);
});

function manual() {
  const ticks = new Map<number, () => void>();
  let n = 0;
  const clock: Clock = { start: (tick) => { ticks.set(++n, tick); return n; }, stop: (h) => { ticks.delete(h as number); } };
  return { clock, fire: () => { for (const t of [...ticks.values()]) t(); }, running: () => ticks.size };
}

test("the feed wakes its listeners when the mark moves, and at the first mark it hears (a read before the stream opened may be stale), and says whether the stream is open", () => {
  const feed = ledgerFeed();
  let woken = 0;
  const leave = feed.hear(() => { woken += 1; });
  assert.equal(feed.live, false, "closed until it says something");
  feed.said("a:1.0");
  assert.deepEqual([feed.live, woken], [true, 1], "the first mark: what was read before the stream opened is read again, the ledger may have moved meanwhile");
  feed.said("a:1.0");
  assert.equal(woken, 1, "the same mark again: nothing moved");
  feed.said("a:1.2");
  assert.equal(woken, 2);
  feed.lost();
  assert.equal(feed.live, false);
  feed.said("b:1.0");
  assert.deepEqual([feed.live, woken], [true, 3], "the stream back on another mark (a restart, or a move while it was lost): read again");
  leave();
  feed.said("b:1.1");
  assert.equal(woken, 3, "a listener gone hears nothing");
});

test("a render is read at the mark all its reads said, or at none once two differ", () => {
  assert.equal(["a:1", "a:1", "a:1"].reduce<string | null>(renderMark, null), "a:1");
  assert.equal(["a:1", "a:2", "a:1"].reduce<string | null>(renderMark, null), "", "the ledger moved during the render: the first mark wakes, as without a seed");
  assert.equal(["a:1", "", "a:1"].reduce<string | null>(renderMark, null), "", "a read that said no mark (or was not answered): none either");
});

test("the first mark wakes nothing when it is the one the page's data was read at (the server's render); another wakes as before", () => {
  const feed = ledgerFeed();
  let woken = 0;
  feed.hear(() => { woken += 1; });
  feed.seed("a:1.0");
  feed.said("a:1.0");
  assert.deepEqual([feed.live, woken], [true, 0], "nothing moved since the render: nothing read again");
  feed.seed("a:0.9");
  feed.said("a:1.2");
  assert.equal(woken, 1, "a seed comes before the stream says anything: once it has, the mark it said stands");
  const late = ledgerFeed();
  late.hear(() => { woken += 1; });
  late.seed("a:1.0");
  late.said("a:1.1");
  assert.equal(woken, 2, "the ledger moved between the render and the stream: read again");
});

test("a clock of the ledger ticks on its period while the stream is closed, and on a move while it is open, its period stretched to 30 s", () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const clock = changing(m.clock, feed, () => at);
  let ticks = 0;
  const h = clock.start(() => { ticks += 1; }, 2000);
  at = 2000; m.fire();
  assert.equal(ticks, 1, "no stream: every period, as before");
  at = 2500; feed.said("a:1");
  assert.equal(ticks, 1, "the stream opens within the period of the last read: it waits for the period's tick");
  at = 4000; m.fire();
  assert.equal(ticks, 2, "what was read before the stream opened may be stale: read again");
  at = 6000; m.fire();
  at = 30_000; m.fire();
  assert.equal(ticks, 2, "the stream open: the period alone does not read again before 30 s");
  feed.said("a:2");
  assert.equal(ticks, 3, "the ledger moved: read at once");
  at = 59_000; m.fire();
  assert.equal(ticks, 3, "30 s count from the last read");
  at = 60_000; m.fire();
  assert.equal(ticks, 4, "what is judged by time (a card late) is read again all the same");
  feed.lost();
  at = 62_000; m.fire();
  assert.equal(ticks, 5, "the stream lost: back to every period");
  clock.stop(h);
  feed.said("a:3");
  assert.deepEqual([ticks, m.running()], [5, 0], "stopped: no tick, from the feed or the period");
});

test("a timer counts from when what it reads was read: at its first period once the ledger moved since, and never later than 30 s after it when nothing moves", () => {
  const feed = ledgerFeed();
  feed.said("a:1");
  const read: string[] = [];
  for (const age of [Infinity, 27_000, 0]) {
    const m = manual();
    let at = 0;
    const timer = sharedTimers(whileShown(changing(m.clock, feed, () => at), () => page().page)).follow(() => read.push(`${age} at ${at}`), 2000);
    timer.to("a", age);
    at = 2000; m.fire();
    at = 4000; m.fire();
    timer.release();
  }
  assert.deepEqual(read, ["Infinity at 2000", "27000 at 4000"]);
});

test("moves closer together than the period read once a period: a busy ledger costs no more than polling did", () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const clock = changing(m.clock, feed, () => at);
  let ticks = 0;
  clock.start(() => { ticks += 1; }, 2000);
  at = 2500; feed.said("a:1");
  assert.equal(ticks, 1, "the stream opens: the period gone since the last read, at once");
  at = 3000; feed.said("a:2");
  at = 3500; feed.said("a:3");
  assert.equal(ticks, 1, "a move within the period waits for it");
  at = 4500; m.fire();
  assert.equal(ticks, 2, "the period's tick reads what moved meanwhile, once");
  at = 6500; m.fire();
  assert.equal(ticks, 2, "nothing moved since: the stream open, no read");
});

test("a period longer than 30 s is kept when the stream is open", () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const clock = changing(m.clock, feed, () => at);
  let ticks = 0;
  clock.start(() => { ticks += 1; }, 300_000);
  feed.said("a:1");
  at = 60_000; m.fire();
  assert.equal(ticks, 1);
  at = 300_000; m.fire();
  assert.equal(ticks, 1, "then nothing moved: the period of 300 s is kept");
  at = 360_000; m.fire();
  assert.equal(ticks, 2);
});

/** A read under way until `end` is called. */
function slow() {
  const ends: (() => void)[] = [];
  return { reads: () => ends.length, tick: () => new Promise<void>((done) => { ends.push(done); }), end: async () => { ends.at(-1)!(); await Promise.resolve(); await Promise.resolve(); } };
}

test("a read that takes longer than its period is not asked again on top of itself, and a move heard meanwhile is read after it", async () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const r = slow();
  changing(m.clock, feed, () => at).start(r.tick, 2000);
  at = 2000; feed.said("a:1");
  assert.equal(r.reads(), 1);
  at = 4000; feed.said("a:2"); m.fire();
  at = 6000; m.fire();
  assert.equal(r.reads(), 1, "still under way: asked again, it would be cancelled, and none would ever be drawn");
  at = 7000; await r.end();
  at = 8000; m.fire();
  assert.equal(r.reads(), 1, "it took 5 s: it rests");
  at = 26_000; m.fire();
  assert.equal(r.reads(), 1, "four times what it took");
  at = 28_000; m.fire();
  assert.equal(r.reads(), 2, "the move it did not see is read");
});

test("a move heard while the reads are held back is kept for the tick that follows: nothing is read meanwhile, and it is not lost", () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0, reads = 0, held = false;
  feed.said("a:0");
  changing(m.clock, feed, () => at, () => held).start(() => { reads++; }, 2000);
  held = true;
  at = 3000; feed.said("b:1");
  at = 4000; m.fire();
  at = 5000; feed.acted();
  at = 40_000; m.fire();
  assert.equal(reads, 0, "held back: neither the move, nor the period, nor an act reads");
  held = false;
  at = 42_000; m.fire();
  assert.equal(reads, 1, "the move is read at the first tick");
  at = 44_000; m.fire();
  assert.equal(reads, 1, "once");
});

test("a quick read rests no longer than its period", async () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const r = slow();
  changing(m.clock, feed, () => at).start(r.tick, 2000);
  at = 2000; feed.said("a:1");
  at = 2300; await r.end();
  at = 4000; feed.said("a:2");
  assert.equal(r.reads(), 2);
});

test("a quick read lets no turn of its timer go: a move heard just after it shows at that turn, not a period later", async () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0;
  const r = slow();
  changing(m.clock, feed, () => at).start(r.tick, 2000);
  at = 3900; feed.said("a:1");
  at = 3950; await r.end();
  at = 3960; feed.said("a:2");
  assert.equal(r.reads(), 1);
  at = 4000; m.fire();
  assert.equal(r.reads(), 2);
});

test("a read that never answers is given up after 30 s", () => {
  const m = manual();
  let at = 0;
  const r = slow();
  breathing(m.clock, () => at).start(r.tick, 2000);
  at = 2000; m.fire();
  at = 31_000; m.fire();
  assert.equal(r.reads(), 1);
  at = 32_000; m.fire();
  assert.equal(r.reads(), 2);
});

test("a slow read of a ledger that never rests keeps its period, but what this tab did is read at once", () => {
  const feed = ledgerFeed();
  const m = manual();
  let at = 0, reads = 0;
  feed.said("a:0");
  changing(m.clock, feed, () => at).start(() => { reads++; }, 10_000);
  for (at = 1000; at < 10_000; at += 1000) feed.said(`a:${at}`);
  assert.equal(reads, 0, "nine moves, one period");
  m.fire();
  assert.equal(reads, 1);
  at = 11_000; feed.acted();
  assert.equal(reads, 1, "nothing moved yet");
  feed.said("b:1");
  assert.equal(reads, 2, "the act's move");
  at = 12_000; feed.said("b:2");
  assert.equal(reads, 2, "the next one is another's");
  feed.acted();
  assert.equal(reads, 3, "the stream said the move before the act answered");
});

test("a write that no act asked and that moved nothing is no act of the tab", () => {
  const feed = ledgerFeed();
  feed.said("a:0");
  feed.acted("a:0");
  assert.equal(feed.acts, 0, "the shell looked at the quota");
  const end = feed.acting();
  feed.acted("a:0");
  end();
  assert.equal(feed.acts, 1, "a gesture may have changed what the mark does not say");
  feed.acted("a:1");
  feed.acted();
  assert.equal(feed.acts, 3, "the ledger moved, or may have");
});

test("what an act of the tab wakes waits for that act to end, then comes once, the page's reads before the shell's", (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const feed = ledgerFeed();
  const m = manual();
  const read: string[] = [];
  feed.said("a:0");
  changing(m.clock, feed, () => 0).start(() => { read.push("shell"); }, 10_000);
  changing(m.clock, feed, () => 0).start(() => { read.push("page"); }, 2000);
  const end = feed.acting(), other = feed.acting();
  feed.said("a:1");   // the stream, before the write's own answer
  feed.acted("a:1");
  end(); end();
  t.mock.timers.tick(0);
  assert.deepEqual(read, [], "another act still goes");
  other();
  assert.deepEqual(read, [], "what its author reads right behind it comes first");
  t.mock.timers.tick(0);
  assert.deepEqual(read, ["page", "shell"]);
  feed.said("a:1");
  assert.deepEqual(read, ["page", "shell"], "the mark the write left is no move");
  const long = feed.acting();
  feed.acted("a:2");
  t.mock.timers.tick(999);
  assert.equal(read.length, 2);
  t.mock.timers.tick(1);
  assert.deepEqual(read.slice(2), ["page", "shell"], "an act that goes on holds nothing back for more than a second");
  long();
  t.mock.timers.tick(0);
  assert.equal(read.length, 4);
});

test("a timer runs at the shortest of its readers' periods, and says once more what it may owe when it slows down", () => {
  const started: number[] = [], stopped: number[] = [];
  const said: string[] = [];
  const timers = sharedTimers({ start: (_tick, ms) => started.push(ms), stop: (h) => { stopped.push(h as number); } });
  const slow = () => said.push("slow"), fast = () => said.push("fast");
  timers.take("k", slow, 10_000);
  timers.take("k", fast, 2000);
  timers.take("k", slow, 10_000);
  assert.deepEqual([started, stopped, said], [[10_000, 2000], [1], []]);
  timers.give("k", fast);
  assert.deepEqual([started, said], [[10_000, 2000, 10_000], ["slow"]]);
  timers.give("k"); timers.give("k");
  assert.deepEqual([stopped, timers.count()], [[1, 2, 3], 0]);
});

test("a hidden tab gives the ledger's stream back, a connection of the six its browser has for the host; shown again, it opens it, and a mark that moved meanwhile wakes the reads", () => {
  const feed = ledgerFeed();
  const { page: p, set } = page();
  const opened: (Stream & { closed: boolean })[] = [];
  let woken = 0;
  feed.hear(() => { woken += 1; });
  const open = streaming(feed, () => {
    const s = { readyState: 1, onmessage: null, onerror: null, closed: false, close() { this.closed = true; } } as Stream & { closed: boolean };
    opened.push(s);
    return s;
  }, () => true, p);
  const says = (mark: string) => opened.at(-1)!.onmessage!({ data: mark } as MessageEvent<string>);
  open();
  open();
  assert.equal(opened.length, 1, "asked twice, opened once");
  says("a");
  set(true);
  assert.equal(opened[0]!.closed, true);
  open();
  assert.equal(opened.length, 1, "a page followed while hidden opens none");
  set(false);
  assert.equal(opened.length, 2);
  assert.equal(feed.live, false, "until the new stream speaks, the reads go on their period");
  says("a");
  assert.equal(woken, 1, "nothing moved: nothing is read");
  set(true);
  set(false);
  says("b");
  assert.equal(woken, 2);
});
