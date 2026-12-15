// The current time for the durations of what still runs: the same at server rendering and at hydration (useState passes it on), then
// it moves every second in the browser, on one timer for the whole console however many components ask for it, which waits while the
// page is hidden (utils/polling.ts). Call it in a page and pass the presenters its getter, `const clock = () => now.value` (one function for
// the page's life, so the prop never changes): a presenter words its times from `clock()` in computeds, and a tick that changes no word
// draws nothing again.
const clock = sharedTimers();

export function useNow() {
  const now = useState("now", () => Date.now());
  const tick = () => { now.value = Date.now(); };
  onMounted(() => clock.take("now", tick, 1000));
  onBeforeUnmount(() => clock.give("now", tick));
  return now;
}
