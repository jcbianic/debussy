import { nextTick, onMounted, ref, type Ref } from "vue";

export function useStickyScroll(scroller: Ref<HTMLElement | undefined>) {
  const atBottom = ref(true);
  let leftUntil = 0;
  const measure = () => {
    const el = scroller.value;
    if (el && Date.now() >= leftUntil) atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };
  const leave = (ms = 1500) => { atBottom.value = false; leftUntil = Date.now() + ms; };
  const toBottom = (smooth = false) => nextTick(() => scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: smooth ? "smooth" : "auto" }));
  const follow = () => { if (atBottom.value) void toBottom(); };
  onMounted(() => { void toBottom(); setTimeout(() => { if (atBottom.value) void toBottom(); measure(); }, 150); });
  return { atBottom, measure, toBottom, follow, leave };
}
