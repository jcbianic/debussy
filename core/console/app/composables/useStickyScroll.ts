// An area that scrolls and sticks to its bottom: the most recent at the bottom from the start, and as long as one is there when
// content arrives (no one who scrolled up to read is pulled down). `atBottom` says whether one is there; `follow` is to be called when
// the content changes.
export function useStickyScroll(scroller: Ref<HTMLElement | undefined>) {
  const atBottom = ref(true);
  const measure = () => {
    const el = scroller.value;
    if (el) atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };
  const toBottom = (smooth = false) => nextTick(() => scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: smooth ? "smooth" : "auto" }));
  const follow = () => { if (atBottom.value) void toBottom(); };
  // A second time a moment later: the layout (fonts, images) may lengthen the area after the first pass.
  onMounted(() => { void toBottom(); setTimeout(() => { void toBottom(); measure(); }, 150); });
  return { atBottom, measure, toBottom, follow };
}
