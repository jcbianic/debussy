// Read again and again, as long as a component that asks for it is mounted (in the browser only) and the page is shown: a hidden tab reads nothing,
// and reads again as soon as it is shown (utils/polling.ts, whileShown). A read `outside` the ledger (a file, a stream, the machine) keeps its period, since nothing tells the console that it moved.
let paused = 0;
const timers = sharedTimers(whileShown(changing(intervals, LEDGER, undefined, () => paused > 0)));
const outside = sharedTimers(whileShown(breathing(intervals)));

/** Every poll held back until the returned `resume` is called: for the length of an act after which what the page reads is gone (a
 *  board deleted), so that no tick reads it a last time and the browser logs a 404, or while the server is out of reach (useReachable). What
 *  moved meanwhile is read at the tick after the resume. Counted: two pauses need two resumes. */
export function pausePolling(): () => void {
  paused += 1;
  let given = false;
  return () => { if (!given) { given = true; paused -= 1; } };
}

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: MaybeRefOrGetter<string>; during?: () => boolean; outside?: boolean; age?: () => number } = {}) {
  const own = Symbol("polling");
  const read = () => (paused ? undefined : fn().catch(() => {}));   // the promise is given to the timer, which reads nothing again on top of it
  const timer = (o.outside ? outside : timers).follow(read, o.ms ?? 2000);
  const keyed = () => (o.key === undefined ? own : toValue(o.key));
  const held = () => !o.during || o.during();
  const hold = (k: ReturnType<typeof keyed>, on: boolean, age = 0) => (on ? timer.to(k, age) : timer.release());
  const at = LEDGER.mark;   // the timers start once the page is mounted: a move said since its setup, which read or kept what it draws, was heard by none of them
  let unwatch: (() => void) | undefined;
  onMounted(() => {
    hold(keyed(), held(), LEDGER.mark === at ? o.age?.() : Infinity);
    unwatch = watch([keyed, held], ([k, on], [, was]) => { hold(k, on); if (on && !was) void read(); });
  });
  onBeforeUnmount(() => { unwatch?.(); timer.release(); });
}
