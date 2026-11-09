// Timers shared by key, without Vue: the first who asks for one sets it, the last who gives it back removes it. usePolling uses
// them so that the shell and a page that read the same data do not double the requests. Tested by `pnpm test`.

export interface Clock { start: (tick: () => void, ms: number) => unknown; stop: (handle: unknown) => void }

const intervals: Clock = {
  start: (tick, ms) => setInterval(tick, ms),
  stop: (handle) => clearInterval(handle as ReturnType<typeof setInterval>),
};

export function sharedTimers(clock: Clock = intervals) {
  const held = new Map<string | symbol, { count: number; handle: unknown }>();
  return {
    /** Takes the timer of `key`, sets it if it does not exist yet. */
    take(key: string | symbol, tick: () => void, ms: number) {
      const t = held.get(key);
      if (t) t.count++;
      else held.set(key, { count: 1, handle: clock.start(tick, ms) });
    },
    /** Gives it back; the last to give it back removes it. */
    give(key: string | symbol) {
      const t = held.get(key);
      if (t && --t.count <= 0) { clock.stop(t.handle); held.delete(key); }
    },
    count: () => held.size,
  };
}
