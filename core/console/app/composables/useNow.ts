// The current time for the durations of what still runs: the same at server rendering and at hydration (useState passes it on), then
// it moves every second in the browser. Call it in a page, pass it as props to the presenters.
export function useNow() {
  const now = useState("now", () => Date.now());
  onMounted(() => {
    const timer = setInterval(() => { now.value = Date.now(); }, 1000);
    onBeforeUnmount(() => clearInterval(timer));
  });
  return now;
}
