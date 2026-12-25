// The lot's page holds what the Director reads (card 635): the head or the cards, above and out of sight, change height when the steward writes, and the page moves by as
// much, so the talk does not jump. The frame turns the browser's own anchoring off (`.shell__main`).
import type { Ref } from "vue";

export function useBoardLotHold(...parts: Readonly<Ref<HTMLElement | null>>[]) {
  const heights = new Map<Element, number>();
  let observer: ResizeObserver | undefined;
  const hold = (el: Element) => {
    const { height, bottom } = el.getBoundingClientRect();
    const by = height - (heights.get(el) ?? height);
    heights.set(el, height);
    if (!by) return;
    // Out of sight: it ended above what the page's head leaves to see, a sliver aside. Beside the talk (a wide screen), nothing below it moves.
    const seen = (document.querySelector(".page-head")?.getBoundingClientRect().bottom ?? 0) + 32;
    const next = el.nextElementSibling?.getBoundingClientRect();
    if (bottom - by <= seen && (!next || next.top >= bottom - 1)) window.scrollBy(0, by);
  };
  onMounted(() => {
    if (typeof ResizeObserver === "undefined") return;
    observer = new ResizeObserver((entries) => entries.forEach((e) => hold(e.target)));
    for (const p of parts) if (p.value) observer.observe(p.value);
  });
  onBeforeUnmount(() => observer?.disconnect());
}
