// Read again and again, as long as a component that asks for it is mounted (in the browser only). With a `key`, several components that
// read the same data share a single timer (utils/polling.ts): the shell and a page read the same list that way without doubling the
// requests. Without a key, each call has its own.
const timers = sharedTimers();

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: string } = {}) {
  const key = o.key ?? Symbol("polling");
  onMounted(() => timers.take(key, () => { fn().catch(() => {}); }, o.ms ?? 2000));
  onBeforeUnmount(() => timers.give(key));
}
