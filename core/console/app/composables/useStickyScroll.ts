// An area that scrolls and sticks to its bottom: the most recent at the bottom from the start, and as long as one is there when
// content arrives (no one who scrolled up to read is pulled down). `atBottom` says whether one is there; `follow` is to be called when
// the content changes; `leave` when the reader jumps elsewhere on purpose: the bottom no longer holds while the jump scrolls, so content
// that arrives meanwhile does not pull them back down.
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
  // A second time a moment later: the layout (fonts, images) may lengthen the area after the first pass. Only if the reader is still at
  // the bottom: one who jumped elsewhere in the meantime (`leave`) is not pulled back down.
  onMounted(() => { void toBottom(); setTimeout(() => { if (atBottom.value) void toBottom(); measure(); }, 150); });
  return { atBottom, measure, toBottom, follow, leave };
}
