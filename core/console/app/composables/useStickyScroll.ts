import { nextTick, onBeforeUnmount, onMounted, ref, type Ref } from "vue";

export function useStickyScroll(scroller: Ref<HTMLElement | undefined>) {
  const atBottom = ref(true);
  let leftUntil = 0, posed = -1;
  // A scroll that leaves the end lets go of it, but the one toBottom made: its event may come after the thread has grown.
  const measure = () => {
    const el = scroller.value;
    if (!el || Date.now() < leftUntil) return;
    if (el.scrollHeight - el.scrollTop - el.clientHeight < 40) atBottom.value = true;
    else if (Math.abs(el.scrollTop - posed) >= 2) atBottom.value = false;
  };
  const leave = (ms = 1500) => { atBottom.value = false; leftUntil = Date.now() + ms; };
  const toBottom = (smooth = false) => nextTick(() => {
    const el = scroller.value;
    if (!el) return;
    posed = el.scrollHeight - el.clientHeight;
    el.scrollTo({ top: el.scrollHeight, behavior: smooth ? "smooth" : "auto" });
  });
  const follow = () => { if (atBottom.value) void toBottom(); };
  // A scroller that changes height fires no scroll: its end is kept in sight from here.
  let sized: ResizeObserver | undefined;
  onMounted(() => {
    void toBottom();
    setTimeout(() => { if (atBottom.value) void toBottom(); measure(); }, 150);
    if (typeof ResizeObserver === "undefined" || !scroller.value) return;
    sized = new ResizeObserver(follow);
    sized.observe(scroller.value);
  });
  onBeforeUnmount(() => sized?.disconnect());
  return { atBottom, measure, toBottom, follow, leave };
}
