// Read again and again, as long as a component that asks for it is mounted (in the browser only) and the page is shown: a hidden tab
// reads nothing, and reads again as soon as it is shown (utils/polling.ts, whileShown). The timer is keyed by the data it
// refreshes (utils/polling.ts): components that read the same data share one timer (the shell and a page read the same list without
// doubling the requests), and when the `key` changes (a search typed) the old timer is given back and the new one taken. Without a
// key, each call has its own. Prefer usePolledRead, which keys the timer by the read's own data key. `during`, if given, is when this
// holder polls: while it is false it gives its timer back (another holder of the key keeps it ticking), and when it becomes true it
// reads at once and takes it again (the shell's reads that only one page shows: the Home's cards awaiting, the Observabilité badges).
// A read of the ledger ticks when the gateway says the ledger moved, and on its period only while that stream is closed (utils/polling.ts,
// `changing`, ADR 0087); a read `outside` the ledger (a file, a stream, the machine: the routes `TOUCHING` names, core/tests/test_polled.py)
// keeps its period, since nothing tells the console that they moved.
const timers = sharedTimers(whileShown(changing(intervals, LEDGER)));
const outside = sharedTimers();
let paused = 0;

/** Every poll held back until the returned `resume` is called: for the length of an act after which what the page reads is gone (a
 *  board deleted), so that no tick reads it a last time and the browser logs a 404. Counted: two pauses need two resumes. */
export function pausePolling(): () => void {
  paused += 1;
  let given = false;
  return () => { if (!given) { given = true; paused -= 1; } };
}

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: MaybeRefOrGetter<string>; during?: () => boolean; outside?: boolean } = {}) {
  const own = Symbol("polling");
  const read = () => { if (!paused) fn().catch(() => {}); };
  const timer = (o.outside ? outside : timers).follow(read, o.ms ?? 2000);
  const keyed = () => (o.key === undefined ? own : toValue(o.key));
  const held = () => !o.during || o.during();
  const hold = (k: ReturnType<typeof keyed>, on: boolean) => (on ? timer.to(k) : timer.release());
  let unwatch: (() => void) | undefined;
  onMounted(() => {
    hold(keyed(), held());
    unwatch = watch([keyed, held], ([k, on], [, was]) => { hold(k, on); if (on && !was) read(); });
  });
  onBeforeUnmount(() => { unwatch?.(); timer.release(); });
}
