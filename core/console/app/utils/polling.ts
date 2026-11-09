// Timers shared by key, without Vue: the first who asks for one sets it, the last who gives it back removes it. usePolling uses
// them so that the shell and a page that read the same data do not double the requests. A timer is keyed by the data it refreshes:
// `follow` holds the timer of a key that changes (a search typed), giving the old one back and taking the new one. Tested by `pnpm test`.

export interface Clock { start: (tick: () => void, ms: number) => unknown; stop: (handle: unknown) => void }

export type TimerKey = string | symbol;

const intervals: Clock = {
  start: (tick, ms) => setInterval(tick, ms),
  stop: (handle) => clearInterval(handle as ReturnType<typeof setInterval>),
};

export function sharedTimers(clock: Clock = intervals) {
  const held = new Map<TimerKey, { count: number; handle: unknown }>();
  function take(key: TimerKey, tick: () => void, ms: number) {
    const t = held.get(key);
    if (t) t.count++;
    else held.set(key, { count: 1, handle: clock.start(tick, ms) });
  }
  function give(key: TimerKey) {
    const t = held.get(key);
    if (t && --t.count <= 0) { clock.stop(t.handle); held.delete(key); }
  }
  return {
    /** Takes the timer of `key`, sets it if it does not exist yet. */
    take,
    /** Gives it back; the last to give it back removes it. */
    give,
    /** A holder that follows its key: `to(key)` takes that key's timer after giving back the one it had; `release()` gives it back. */
    follow(tick: () => void, ms: number) {
      let current: TimerKey | undefined;
      return {
        to(key: TimerKey) {
          if (key === current) return;
          if (current !== undefined) give(current);
          take(key, tick, ms);
          current = key;
        },
        release() {
          if (current !== undefined) give(current);
          current = undefined;
        },
      };
    },
    count: () => held.size,
  };
}
