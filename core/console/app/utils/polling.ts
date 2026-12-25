// Timers shared by key, without Vue: the first who asks for one sets it, the last who gives it back removes it. usePolling uses
// them so that the shell and a page that read the same data do not double the requests, useNow so that the console has one clock. A
// timer is keyed by the data it refreshes: `follow` holds the timer of a key that changes (a search typed), giving the old one back and
// taking the new one. A key's timer ticks the newest of its holders still there. By default a timer does not tick while the page is
// hidden (`whileShown`). `keepSame` keeps the data already there when a read answers the same, and its parts that say the same when it
// does not; `changed` says when a read said something new, the first read aside. A clock of the ledger (`changing`) ticks when the
// gateway says the ledger moved (ADR 0087: `ledgerFeed`, which the plugin `changes.client.ts` feeds from `/api/changes`), and on its
// period only while that stream is closed. A read whose tick gives its promise is never read again on top of itself, and rests in proportion
// to what it took (`breath`): a machine under load is asked less, not more. Tested by `pnpm test`.

/** `age`: how long ago what `tick` reads was read, when the clock starts (`changing`); for ever, when the ledger moved since. */
export interface Clock { start: (tick: () => unknown, ms: number, age?: number) => unknown; stop: (handle: unknown) => void }

export type TimerKey = string | symbol;

export interface Page {
  readonly hidden: boolean;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
  removeEventListener: (type: "visibilitychange", listener: () => void) => void;
}

export const intervals: Clock = {
  start: (tick, ms) => setInterval(tick, ms),
  stop: (handle) => clearInterval(handle as ReturnType<typeof setInterval>),
};

export function whileShown(clock: Clock, page: () => Page = () => document): Clock {
  return {
    start(tick, ms, age) {
      const doc = page();
      let missed = false;
      const shown = () => { if (missed && !doc.hidden) { missed = false; tick(); } };
      doc.addEventListener("visibilitychange", shown);
      return { inner: clock.start(() => { if (doc.hidden) { missed = true; return; } return tick(); }, ms, age), doc, shown };
    },
    stop(handle) {
      const h = handle as { inner: unknown; doc: Page; shown: () => void };
      clock.stop(h.inner);
      h.doc.removeEventListener("visibilitychange", h.shown);
    },
  };
}

/** Longest a read of the ledger waits while the stream is open: what a view judges by time (a card late, a wait that lasts) moves with
 *  no line written, so it is read again all the same. */
export const LEDGER_QUIET_MS = 30_000;

/** The period of what the shell draws around every page (the counts of its rail, the header's cards): on a ledger that never rests, a page
 *  reads what it is about every period of its own, and its surroundings at this one. On a ledger at rest a move is read at once all the same. */
export const SHELL_MS = 10_000;

/** Longest what an act of the tab wakes waits for that act to end (`acting`): one that goes on after its write (a server started, a restart) keeps no read of the console back. */
const HELD_MS = 1_000;

/** How long a read rests once it answered, in times what it took. */
const RESTS = 4;

/** The pace of one timer's reads: `run` starts one, `rests` says that another would come on top of it, or too soon after it. A read asked
 *  again on its period while the last one goes cancels it, so that a gateway slower than the period never has its answer drawn, and works
 *  for nothing. A read that goes for `LEDGER_QUIET_MS` is given up: the next one is asked. One whose rest ends within `ms`, the timer's
 *  period, takes none: the period is its rest, and a turn let go would show what moved a whole period late. */
function breath(now: () => number, ms: number, age = 0) {
  let last = now() - age, rest = 0, turn = 0;
  return {
    since: () => now() - last,
    rests: () => now() - last < rest,
    run(tick: () => unknown) {
      const mine = ++turn;
      last = now();
      const going = tick();
      if (!(going instanceof Promise)) { rest = 0; return; }
      rest = LEDGER_QUIET_MS;
      const ended = () => {
        if (mine !== turn) return;
        const whole = (now() - last) * (1 + RESTS);
        rest = whole > ms ? Math.min(LEDGER_QUIET_MS, whole) : 0;
      };
      going.then(ended, ended);
    },
  };
}

/** `clock`, whose reads breathe: a tick that finds the last read under way, or resting, is let go. */
export function breathing(clock: Clock, now: () => number = () => Date.now()): Clock {
  return {
    start(tick, ms) {
      const pace = breath(now, ms);
      return clock.start(() => { if (!pace.rests()) pace.run(tick); }, ms);
    },
    stop: (handle) => clock.stop(handle),
  };
}

/** What the gateway's stream says of the ledger (ADR 0087): whether it is open, and each time its mark moved, to whoever hears. The first
 *  mark wakes too: a read made before the stream opened (the page's own, at load) may have missed a move that came before the first mark,
 *  and nothing would say so until the quiet read of 30 s; but not when it is the mark the page's reads were made at (`seed`: the server's
 *  render, whose reads all said that one), as nothing moved since. A mark heard after the stream was lost and found again wakes when it
 *  differs (a restart of the gateway, or a move while it was lost). What moved is never said: whoever hears reads again what it shows.
 *  The gateway takes the reads one by one (ADR 0095): while an act of the tab goes (`acting`), what it reads itself is what its author looks for, and a wake waits for its end, `HELD_MS` at
 *  most; then those who read most often, the page's, come before the shell's. */
export function ledgerFeed() {
  let live = false;
  let mark = "";
  let acts = 0;
  let going = 0;   // the acts under way
  let owed: boolean | undefined;   // the wake that waits for their end
  let late: ReturnType<typeof setTimeout> | undefined;
  const heard = new Map<(move: boolean) => void, number>();
  const tell = (move: boolean) => { for (const [hear] of [...heard].sort((a, b) => a[1] - b[1])) hear(move); };
  const pay = () => { const move = owed; clearTimeout(late); owed = undefined; if (move !== undefined) tell(move); };
  const wake = (move: boolean) => {
    if (!going) return tell(move);
    if (owed === undefined) late = setTimeout(pay, HELD_MS);
    owed ||= move;
  };
  return {
    get live() { return live; },
    /** The last mark said: a read asked at it says what the ledger said until another is. */
    get mark() { return mark; },
    /** How many acts this tab made (`acted`). */
    get acts() { return acts; },
    said(now: string) {
      live = true;
      const moved = now !== mark;
      mark = now;
      if (moved) wake(true);
    },
    /** This tab wrote, and left the ledger `at` that mark ("" when the gateway could not say it): what it moved is read at once, whatever
     *  the period of who hears (`changing`), before or after the stream says it. A write that no act asked (`acting`) and that moved nothing
     *  is none (the quota the shell looks at, at each load): nothing read before it is older for it. */
    acted(at = "") {
      if (!going && at && at === mark) return;
      acts += 1;
      const moved = !!at && at !== mark;
      if (moved) mark = at;
      wake(moved);
    },
    /** An act of the tab begins (`useAct`); the returned function ends it. */
    acting(): () => void {
      let given = false;
      going += 1;
      return () => {
        if (given) return;
        given = true;
        going -= 1;
        if (going || owed === undefined) return;
        clearTimeout(late);
        late = setTimeout(pay, 0);   // what its author reads right behind it, first
      };
    },
    lost() { live = false; },
    /** The mark the page's data was read at, before the stream said any. */
    seed(at: string) { if (!mark) mark = at; },
    /** Hears every move (`true`) and every act of the tab (`false`), read again every `ms` at most, until the returned function is called. */
    hear(f: (move: boolean) => void, ms = 0): () => void {
      heard.set(f, ms);
      return () => { heard.delete(f); };
    },
  };
}

export type LedgerFeed = ReturnType<typeof ledgerFeed>;

/** The `useState` key of the mark the server's render was read at (`renderMark`), which the browser's feed starts from (`seed`). */
export const RENDER_MARK = "ledger-mark";
/** The `useState` key of what the server's render drew on an answer of a moment ago (`readPast`), which the page reads again as soon as it is there. */
export const RENDER_PAST = "ledger-past";

/** The mark a server's render was read at, as its reads say it one by one (each answer's `X-Debussy-Mark`, the gateway's mark when the
 *  read came in; `""` for a read that said none): the one they all said, or none (`""`) once two differ (the ledger moved during the
 *  render, or a read said none); `null`, none said yet. */
export function renderMark(held: string | null, said: string): string {
  return held === null || held === said ? said : "";
}

/** The console's one feed, fed by `plugins/changes.client.ts` and heard by every read of the ledger (`usePolling`). */
export const LEDGER = ledgerFeed();

/** What `streaming` asks of an `EventSource`. */
export interface Stream { readonly readyState: number; onmessage: ((e: MessageEvent<string>) => void) | null; onerror: ((e: Event) => void) | null; close: () => void }

const CLOSED = 2;   // EventSource.CLOSED: the browser reopens a lost stream by itself, and gives up one it was refused
const AGAIN_MS = 5000;   // a refused stream is asked again after this

/** Feeds `feed` from the gateway's stream (`make`), while `allowed` and the page is shown; the returned function opens it if it is not. A hidden
 *  tab reads nothing (`whileShown`) and gives its stream back: over HTTP/1.1 a browser opens six connections to a host for all its tabs, and a
 *  stream holds one for good, so that the sixth tab left none for any read of any of them. Shown again, the first mark says whether the ledger
 *  moved meanwhile, and wakes the reads only if it did. */
export function streaming(feed: LedgerFeed, make: () => Stream, allowed: () => boolean = () => true, page: Page = document): () => void {
  let source: Stream | null = null;
  const open = () => {
    if (source || page.hidden || !allowed()) return;
    const s = (source = make());
    s.onmessage = (e) => feed.said(e.data);
    s.onerror = () => {
      if (source !== s) return;
      feed.lost();
      if (s.readyState !== CLOSED) return;
      source = null;
      setTimeout(open, AGAIN_MS);
    };
  };
  page.addEventListener("visibilitychange", () => {
    if (!page.hidden) { feed.lost(); return open(); }   // until its first mark, the reads go on their period
    source?.close();
    source = null;
  });
  return open;
}

/** A clock for a read of the ledger: when `feed` says the ledger moved, it ticks at once if a period has gone since the last tick, else at
 *  the period's next tick (a busy ledger, moving every second, is read no more often than polling read it); on its period while the stream
 *  is closed; while it is open and nothing moves, once `LEDGER_QUIET_MS` (or the period, if longer) have gone since the last tick. A move
 *  heard while the last read goes or rests, or while every read is `held` back (`pausePolling`), is kept for the tick that follows. A move that
 *  comes with an act of this tab waits for no period: who acted sees what it did everywhere at once, the slow counts of the shell included. */
export function changing(clock: Clock, feed: LedgerFeed, now: () => number = () => Date.now(), held: () => boolean = () => false): Clock {
  return {
    start(tick, ms, age) {
      const pace = breath(now, ms, age);
      let moved = false;
      let acts = feed.acts;   // the tab's acts this read has followed
      const read = () => { moved = false; pace.run(tick); };
      const leave = feed.hear((move) => {
        moved ||= move;
        const mine = feed.acts !== acts;
        if (!moved || held() || pace.rests() || (!mine && pace.since() < ms)) return;
        acts = feed.acts;
        read();
      }, ms);
      const inner = clock.start(() => { if (!held() && !pace.rests() && (!feed.live || moved || pace.since() >= Math.max(ms, LEDGER_QUIET_MS))) read(); }, ms);
      return { inner, leave };
    },
    stop(handle) {
      const h = handle as { inner: unknown; leave: () => void };
      h.leave();
      clock.stop(h.inner);
    },
  };
}

const said = new WeakMap<object, string>();

/** The data already there when the answer says the same, else the answer with each of its parts that says the same as a part of
 *  the data being that part (`share`): given back to a read, it leaves its data as it is (a ref set to the value it holds
 *  triggers nothing), so a poll that brings nothing new draws nothing again, and one that changed one row of a list draws that row
 *  alone. What is kept is read, never changed in place: what it said when it was kept is what it says. */
export function keepSame<T>(before: unknown, answer: T): T {
  if (before === undefined) return answer;
  const now = JSON.stringify(answer);
  const held = typeof before === "object" && before !== null ? before : undefined;
  if (((held && said.get(held)) ?? JSON.stringify(before)) === now) {
    if (held) said.set(held, now);
    return before as T;
  }
  const kept = share(before, answer) as T;
  if (typeof kept === "object" && kept !== null) said.set(kept, now);
  return kept;
}

/** The answer, each of its parts that says the same as a part of `before` being that part: an object's by its key, a list's row by its
 *  place, or, where rows moved (the list grew or shrank, or more than one row differs at its place), by what it says, wherever it was.
 *  Walked only when the two differ; copies the answer where it shares, never changes what it is given. */
function share(before: unknown, answer: unknown): unknown {
  if (before === answer) return before;
  if (typeof before !== "object" || typeof answer !== "object" || before === null || answer === null || Array.isArray(before) !== Array.isArray(answer)) return answer;
  if (Array.isArray(answer)) return shareRows(before as unknown[], answer);
  const b = before as Record<string, unknown>;
  const a = answer as Record<string, unknown>;
  const keys = Object.keys(a);
  let same = keys.length === Object.keys(b).length;
  let out: Record<string, unknown> | undefined;
  for (const k of keys) {
    const part = Object.hasOwn(b, k) ? share(b[k], a[k]) : a[k];
    if (part !== b[k]) same = false;
    if (part !== a[k]) { out ??= { ...a }; out[k] = part; }
  }
  return same ? before : (out ?? answer);
}

/** A list's rows shared with `before`'s: at their place, then, for the rows that moved, by what they say. */
function shareRows(before: unknown[], answer: unknown[]): unknown[] {
  const out = answer.map((x, i) => (i < before.length ? share(before[i], x) : x));
  const moved = out.flatMap((x, i) => (x === before[i] ? [] : [i]));
  if (moved.length > 1 || (moved.length && before.length !== answer.length)) {
    const kept = new Set(out);
    const free = new Map<string, unknown[]>();   // the rows of before no place kept, by what they say
    for (const x of before) if (typeof x === "object" && x !== null && !kept.has(x)) { const says = JSON.stringify(x); free.set(says, [...(free.get(says) ?? []), x]); }
    if (free.size) for (const i of moved) {
      const row = answer[i];
      const twin = typeof row === "object" && row !== null ? free.get(JSON.stringify(row))?.shift() : undefined;
      if (twin !== undefined) out[i] = twin;
    }
  }
  if (before.length === answer.length && out.every((x, i) => x === before[i])) return before;
  return out.every((x, i) => x === answer[i]) ? answer : out;
}

/** Whether a read says something else than the read before, as a key of what matters in it (`null`: nothing read yet). The first read
 *  is no change; from one read to another is, an empty one included: a session read with no run, then with one that went and ended
 *  between the two reads, changed, and what it said must be read again. */
export function changed(before: string | null | undefined, now: string | null | undefined): boolean {
  return before != null && now != null && now !== before;
}

/** Timers shared by key: one runs for all who take the key, at the shortest of their periods, and ticks the last who took it. */
export function sharedTimers(clock: Clock = whileShown(intervals)) {
  type Held = { ticks: { tick: () => unknown; ms: number }[]; ms: number; handle: unknown };
  const held = new Map<TimerKey, Held>();
  const run = (t: Held, age?: number) => clock.start(() => t.ticks.at(-1)?.tick(), t.ms, age);
  function pace(t: Held): boolean {
    const ms = Math.min(...t.ticks.map((x) => x.ms));
    if (ms === t.ms) return false;
    clock.stop(t.handle);
    t.ms = ms;
    t.handle = run(t);
    return true;
  }
  function take(key: TimerKey, tick: () => unknown, ms: number, age?: number) {
    const t = held.get(key);
    if (t) { t.ticks.push({ tick, ms }); pace(t); return; }
    const made: Held = { ticks: [{ tick, ms }], ms, handle: undefined };
    made.handle = run(made, age);
    held.set(key, made);
  }
  function give(key: TimerKey, tick?: () => unknown) {
    const t = held.get(key);
    if (!t) return;
    const at = tick ? t.ticks.findLastIndex((x) => x.tick === tick) : t.ticks.length - 1;
    if (at >= 0) t.ticks.splice(at, 1);
    if (!t.ticks.length) { clock.stop(t.handle); held.delete(key); return; }
    if (pace(t)) void t.ticks.at(-1)!.tick();   // the timer given up may have owed a move
  }
  return {
    take,
    give,
    follow(tick: () => unknown, ms: number) {
      let current: TimerKey | undefined;
      return {
        to(key: TimerKey, age?: number) {
          if (key === current) return;
          if (current !== undefined) give(current, tick);
          take(key, tick, ms, age);
          current = key;
        },
        release() {
          if (current !== undefined) give(current, tick);
          current = undefined;
        },
      };
    },
    count: () => held.size,
  };
}
