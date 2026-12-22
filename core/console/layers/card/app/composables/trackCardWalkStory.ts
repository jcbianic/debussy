// The story of a step: its why and its list of anchors each scroll in their own zone. The list follows the anchor read, and each zone says where
// it goes on (`data-fade`). Named `track…`, not `use…`: a presenter calls it. Never `scrollIntoView`: it would move the diff too.
export function trackCardWalkStory(story: () => HTMLElement | null | undefined, reading: () => number | undefined) {
  const fade = () => {
    for (const zone of story()?.querySelectorAll<HTMLElement>(".card-walk__said, .card-walk__files") ?? []) {
      const edges = scrollEdges({ scrollLeft: zone.scrollTop, clientWidth: zone.clientHeight, scrollWidth: zone.scrollHeight });   // the same measure, vertically
      if (edges) zone.dataset.fade = edges; else delete zone.dataset.fade;
    }
  };
  const scrolls = (el: HTMLElement) => el.scrollHeight > el.clientHeight + 1 && getComputedStyle(el).overflowY === "auto";
  const keep = () => {
    const on = story()?.querySelector<HTMLElement>("[aria-current=location]");
    const file = on?.closest<HTMLElement>(".card-walk__files > li");
    if (!on || !file) return;
    let zone = file.parentElement!;
    if (!scrolls(zone)) {   // a panel too low: the whole story scrolls, and it stays on the why at the step's first anchor
      zone = story()!;
      if (!reading() || !scrolls(zone)) return;
    }
    const b = zone.getBoundingClientRect(), r = on.getBoundingClientRect(), head = file.querySelector("a")!.getBoundingClientRect(), gap = 32;
    if (r.bottom > b.bottom - gap) zone.scrollTop += r.bottom - b.bottom + gap;
    // Back up: the head of its file comes too, where both fit.
    else if (Math.min(head.top, r.top) < b.top + gap) zone.scrollTop -= b.top - (r.bottom - head.top > b.height - 2 * gap ? r.top : head.top) + gap;
  };
  const follow = () => { keep(); fade(); };
  let resized: ResizeObserver | undefined;
  onMounted(() => {
    const el = story();
    if (!el) return;
    el.addEventListener("scroll", fade, { capture: true, passive: true });
    resized = new ResizeObserver(fade);
    for (const zone of el.querySelectorAll(".card-walk__said, .card-walk__files")) resized.observe(zone);
    follow();
  });
  onBeforeUnmount(() => resized?.disconnect());
  watch(reading, follow, { flush: "post" });
}
