// Timers shared by key, without Vue: the first who asks for one sets it, the last who gives it back removes it. usePolling uses
// them so that the shell and a page that read the same data do not double the requests, useNow so that the console has one clock. A
// timer is keyed by the data it refreshes: `follow` holds the timer of a key that changes (a search typed), giving the old one back and
// taking the new one. A key's timer ticks the newest of its holders still there. By default a timer does not tick while the page is
// hidden (`whileShown`). `keepSame` keeps the data already there when a read answers the same; `changed` says when a read said
// something new, the first read aside. Tested by `pnpm test`.

export interface Clock { start: (tick: () => void, ms: number) => unknown; stop: (handle: unknown) => void }

export type TimerKey = string | symbol;

/** What a clock needs of the page: whether it is hidden, and to hear when that changes. */
export interface Page {
  readonly hidden: boolean;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
  removeEventListener: (type: "visibilitychange", listener: () => void) => void;
}

const intervals: Clock = {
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

/** The data already there when the answer says the same, else the answer: given back to a read, it leaves its data as it is (a ref set
 *  to the value it holds triggers nothing), so a poll that brings nothing new draws nothing again. */
export function keepSame<T>(before: unknown, answer: T): T {
  return before !== undefined && JSON.stringify(before) === JSON.stringify(answer) ? (before as T) : answer;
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
