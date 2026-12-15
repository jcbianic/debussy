// Timers shared by key, without Vue: the first who asks for one sets it, the last who gives it back removes it. usePolling uses
// them so that the shell and a page that read the same data do not double the requests, useNow so that the console has one clock. A
// timer is keyed by the data it refreshes: `follow` holds the timer of a key that changes (a search typed), giving the old one back and
// taking the new one. A key's timer ticks the newest of its holders still there. By default a timer does not tick while the page is
// hidden (`whileShown`). `keepSame` keeps the data already there when a read answers the same, and its parts that say the same when it
// does not; `changed` says when a read said something new, the first read aside. A clock of the ledger (`changing`) ticks when the
// gateway says the ledger moved (ADR 0087: `ledgerFeed`, which the plugin `changes.client.ts` feeds from `/api/changes`), and on its
// period only while that stream is closed. Tested by `pnpm test`.

export interface Clock { start: (tick: () => void, ms: number) => unknown; stop: (handle: unknown) => void }

export type TimerKey = string | symbol;

/** What a clock needs of the page: whether it is hidden, and to hear when that changes. */
export interface Page {
  readonly hidden: boolean;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
  removeEventListener: (type: "visibilitychange", listener: () => void) => void;
}

export const intervals: Clock = {
  start: (tick, ms) => setInterval(tick, ms),
  stop: (handle) => clearInterval(handle as ReturnType<typeof setInterval>),
};

/** A clock that does not tick while the page is hidden (a tab in the background, a window minimised): nothing is read or drawn for
 *  nobody. The tick missed meanwhile comes as soon as the page is shown again, so what it refreshes is fresh at once. */
export function whileShown(clock: Clock, page: () => Page = () => document): Clock {
  return {
    start(tick, ms) {
      const doc = page();
      let missed = false;
      const shown = () => { if (missed && !doc.hidden) { missed = false; tick(); } };
      doc.addEventListener("visibilitychange", shown);
      return { inner: clock.start(() => { if (doc.hidden) missed = true; else tick(); }, ms), doc, shown };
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

/** What the gateway's stream says of the ledger (ADR 0087): whether it is open, and each time its mark moved, to whoever hears. The first
 *  mark wakes too: a read made before the stream opened (the page's own, at load) may have missed a move that came before the first mark,
 *  and nothing would say so until the quiet read of 30 s; but not when it is the mark the page's reads were made at (`seed`: the server's
 *  render, whose reads all said that one), as nothing moved since. A mark heard after the stream was lost and found again wakes when it
 *  differs (a restart of the gateway, or a move while it was lost). What moved is never said: whoever hears reads again what it shows. */
export function ledgerFeed() {
  let live = false;
  let mark = "";
  const heard = new Set<() => void>();
  return {
    get live() { return live; },
    said(now: string) {
      live = true;
      const moved = now !== mark;
      mark = now;
      if (moved) for (const hear of [...heard]) hear();
    },
    lost() { live = false; },
    /** The mark the page's data was read at, before the stream said any. */
    seed(at: string) { if (!mark) mark = at; },
    /** Hears every move until the returned function is called. */
    hear(f: () => void): () => void {
      heard.add(f);
      return () => { heard.delete(f); };
    },
  };
}

export type LedgerFeed = ReturnType<typeof ledgerFeed>;

/** The `useState` key of the mark the server's render was read at (`renderMark`), which the browser's feed starts from (`seed`). */
export const RENDER_MARK = "ledger-mark";

/** The mark a server's render was read at, as its reads say it one by one (each answer's `X-Debussy-Mark`, the gateway's mark when the
 *  read came in; `""` for a read that said none): the one they all said, or none (`""`) once two differ (the ledger moved during the
 *  render, or a read said none); `null`, none said yet. */
export function renderMark(held: string | null, said: string): string {
  return held === null || held === said ? said : "";
}

/** The console's one feed, fed by `plugins/changes.client.ts` and heard by every read of the ledger (`usePolling`). */
export const LEDGER = ledgerFeed();

/** A clock for a read of the ledger: when `feed` says the ledger moved, it ticks at once if a period has gone since the last tick, else at
 *  the period's next tick (a busy ledger, moving every second, is read no more often than polling read it); on its period while the stream
 *  is closed; while it is open and nothing moves, once `LEDGER_QUIET_MS` (or the period, if longer) have gone since the last tick. */
export function changing(clock: Clock, feed: LedgerFeed, now: () => number = () => Date.now()): Clock {
  return {
    start(tick, ms) {
      let last = now();
      let moved = false;   // the ledger moved since the last tick, within its period
      const read = () => { last = now(); moved = false; tick(); };
      const leave = feed.hear(() => { if (now() - last >= ms) read(); else moved = true; });
      const inner = clock.start(() => { if (!feed.live || moved || now() - last >= Math.max(ms, LEDGER_QUIET_MS)) read(); }, ms);
      return { inner, leave };
    },
    stop(handle) {
      const h = handle as { inner: unknown; leave: () => void };
      h.leave();
      clock.stop(h.inner);
    },
  };
}

/** What each data kept says, so that the next read is compared without saying it again: half the work of a poll that brings nothing new. */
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

export function sharedTimers(clock: Clock = whileShown(intervals)) {
  // A key's timer ticks its newest holder still there: the one that took the key first may have moved on to another.
  const held = new Map<TimerKey, { ticks: Array<() => void>; handle: unknown }>();
  function take(key: TimerKey, tick: () => void, ms: number) {
    const t = held.get(key);
    if (t) { t.ticks.push(tick); return; }
    const ticks = [tick];
    held.set(key, { ticks, handle: clock.start(() => ticks[ticks.length - 1]?.(), ms) });
  }
  function give(key: TimerKey, tick?: () => void) {
    const t = held.get(key);
    if (!t) return;
    const at = tick ? t.ticks.lastIndexOf(tick) : t.ticks.length - 1;
    if (at >= 0) t.ticks.splice(at, 1);
    if (!t.ticks.length) { clock.stop(t.handle); held.delete(key); }
  }
  return {
    /** Takes the timer of `key`, sets it if it does not exist yet. */
    take,
    /** Gives it back (the holder's `tick`, else the newest); the last to give it back removes it. */
    give,
    /** A holder that follows its key: `to(key)` takes that key's timer after giving back the one it had; `release()` gives it back. */
    follow(tick: () => void, ms: number) {
      let current: TimerKey | undefined;
      return {
        to(key: TimerKey) {
          if (key === current) return;
          if (current !== undefined) give(current, tick);
          take(key, tick, ms);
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
