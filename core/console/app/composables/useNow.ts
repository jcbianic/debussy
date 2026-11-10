// The current time for the durations of what still runs: the same at server rendering and at hydration (useState passes it on), then
// it moves every second in the browser, on one timer for the whole console however many components ask for it, which waits while the
// page is hidden (utils/polling.ts). Call it in a page, pass it as props to the presenters.
const clock = sharedTimers();

export function useNow() {
  const now = useState("now", () => Date.now());
  const tick = () => { now.value = Date.now(); };
  onMounted(() => clock.take("now", tick, 1000));
  onBeforeUnmount(() => clock.give("now", tick));
  return now;
}
