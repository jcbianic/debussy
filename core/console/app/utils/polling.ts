// Des minuteurs partagés par clé, sans Vue : le premier qui en demande un le pose, le dernier qui le rend l'enlève. usePolling s'en
// sert pour que la coque et une page qui relisent la même donnée ne doublent pas les requêtes. Testé par `pnpm test`.

export interface Clock { start: (tick: () => void, ms: number) => unknown; stop: (handle: unknown) => void }

const intervals: Clock = {
  start: (tick, ms) => setInterval(tick, ms),
  stop: (handle) => clearInterval(handle as ReturnType<typeof setInterval>),
};

export function sharedTimers(clock: Clock = intervals) {
  const held = new Map<string | symbol, { count: number; handle: unknown }>();
  return {
    /** Prend le minuteur de `key`, le pose s'il n'existe pas encore. */
    take(key: string | symbol, tick: () => void, ms: number) {
      const t = held.get(key);
      if (t) t.count++;
      else held.set(key, { count: 1, handle: clock.start(tick, ms) });
    },
    /** Le rend ; le dernier à le rendre l'enlève. */
    give(key: string | symbol) {
      const t = held.get(key);
      if (t && --t.count <= 0) { clock.stop(t.handle); held.delete(key); }
    },
    count: () => held.size,
  };
}
