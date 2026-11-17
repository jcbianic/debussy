// Read again and again, as long as a component that asks for it is mounted (in the browser only) and the page is shown: a hidden tab
// reads nothing, and reads again as soon as it is shown (utils/polling.ts, whileShown). The timer is keyed by the data it
// refreshes (utils/polling.ts): components that read the same data share one timer (the shell and a page read the same list without
// doubling the requests), and when the `key` changes (a search typed) the old timer is given back and the new one taken. Without a
// key, each call has its own. Prefer usePolledRead, which keys the timer by the read's own data key.
const timers = sharedTimers();
let paused = 0;

/** Every poll held back until the returned `resume` is called: for the length of an act after which what the page reads is gone (a
 *  board deleted), so that no tick reads it a last time and the browser logs a 404. Counted: two pauses need two resumes. */
export function pausePolling(): () => void {
  paused += 1;
  let given = false;
  return () => { if (!given) { given = true; paused -= 1; } };
}

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: MaybeRefOrGetter<string> } = {}) {
  const own = Symbol("polling");
  const timer = timers.follow(() => { if (!paused) fn().catch(() => {}); }, o.ms ?? 2000);
  const keyed = () => (o.key === undefined ? own : toValue(o.key));
  let unwatch: (() => void) | undefined;
  onMounted(() => {
    timer.to(keyed());
    unwatch = watch(keyed, (k) => timer.to(k));
  });
  onBeforeUnmount(() => { unwatch?.(); timer.release(); });
}
