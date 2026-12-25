// The cursor of a day's replay (card 671): the active minute shown, its playing and its speed. At the end it follows the lines that come.
import type { DayNet } from "../utils/boardDay";

const BEAT = 720;

export function useBoardReplay(net: () => DayNet | null) {
  const max = computed(() => Math.max(0, (net()?.minutes.length ?? 0) - 1));
  const at = ref<number | null>(null);   // null: at the end, whatever it becomes
  const i = computed(() => Math.min(at.value ?? max.value, max.value));
  const playing = ref(false);
  const speed = ref(1);
  const sought = ref(false);   // the minute shown was reached by the hand: what moves settles at once (ADR 0126)
  let timer: ReturnType<typeof setTimeout> | undefined;

  function pause() {
    clearTimeout(timer);
    playing.value = false;
  }
  function seek(to: number) {
    pause();
    sought.value = true;
    at.value = to >= max.value ? null : Math.max(0, to);
  }
  /** A busy minute holds up to three times longer. */
  function wait() {
    const busy = net()!.exchanges.filter((e) => e.i === i.value).length;
    timer = setTimeout(() => {
      if (i.value + 1 >= max.value) { at.value = null; playing.value = false; return; }
      at.value = i.value + 1;
      wait();
    }, (BEAT * (1 + Math.min(2, busy / 12))) / speed.value);
  }
  function toggle() {
    if (playing.value) return pause();
    if (!max.value) return;
    if (i.value >= max.value) at.value = 0;
    playing.value = true;
    sought.value = false;
    wait();
  }
  watch(speed, () => { if (playing.value) { clearTimeout(timer); wait(); } }, { flush: "sync" });
  watch(() => net()?.day, () => { pause(); at.value = null; }, { flush: "sync" });

  watch(net, () => { sought.value = false; }, { flush: "sync" });

  const hidden = () => { if (document.hidden) pause(); };
  onMounted(() => document.addEventListener("visibilitychange", hidden));
  onBeforeUnmount(() => { pause(); document.removeEventListener("visibilitychange", hidden); });

  return { i, max, live: computed(() => at.value === null), playing: readonly(playing), speed, sought: readonly(sought), toggle, seek };
}
