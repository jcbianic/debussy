// The story of a step: its list of anchors scrolls in its own zone, follows the anchor read and says where it goes on (`data-fade`). Named `track…`, not `use…`: a presenter calls it. Never `scrollIntoView`: it would move the diff too.
export function trackCardWalkStory(story: () => HTMLElement | null | undefined, reading: () => number | undefined) {
  const list = () => story()?.querySelector<HTMLElement>(".card-walk__files");
  // The list gives way first, down to a useful height, never more than what it holds (measured: CSS has no `min(content, 120px)`), so it is
  // never stretched and its `scrollHeight` stays its content's.
  const fit = () => {
    const el = list();
    if (!el) return;
    el.style.setProperty("--sk-walk-list-min", `${Math.min(el.scrollHeight, 120)}px`);   // read by the sheet where the list scrolls, only there
    const edges = scrollEdges({ scrollLeft: el.scrollTop, clientWidth: el.clientHeight, scrollWidth: el.scrollHeight });   // the same measure, vertically
    if (edges) el.dataset.fade = edges; else delete el.dataset.fade;
  };
  const scrolls = (el: HTMLElement) => el.scrollHeight > el.clientHeight + 1 && getComputedStyle(el).overflowY === "auto";
  // Scrolls `zone` until the anchor's link is in it.
  const bring = (zone: HTMLElement, on: HTMLElement, file: HTMLElement) => {
    const b = zone.getBoundingClientRect(), r = on.getBoundingClientRect(), head = file.querySelector("a")!.getBoundingClientRect(), gap = 32;
    if (r.bottom > b.bottom - gap) zone.scrollTop += r.bottom - b.bottom + gap;
    // Back up: the head of its file comes too, where both fit.
    else if (Math.min(head.top, r.top) < b.top + gap) zone.scrollTop -= b.top - (r.bottom - head.top > b.height - 2 * gap ? r.top : head.top) + gap;
  };
  const keep = () => {
    const on = story()?.querySelector<HTMLElement>("[aria-current=location]");
    const file = on?.closest<HTMLElement>(".card-walk__files > li");
    if (!on || !file) return;
    const inner = file.parentElement!, whole = story()!;
    if (scrolls(inner)) bring(inner, on, file);
    // Then the story, where it scrolls (a panel too low, or a column that does not hold it all): at the step's first anchor it is back on the why.
    if (!reading()) whole.scrollTop = 0;
    else if (scrolls(whole)) bring(whole, on, file);
  };
  const follow = () => { fit(); keep(); fit(); };
  let resized: ResizeObserver | undefined;
  onMounted(() => {
    const el = story();
    if (!el) return;
    el.addEventListener("scroll", fit, { capture: true, passive: true });
    resized = new ResizeObserver(fit);
    for (const zone of [el, list()]) if (zone) resized.observe(zone);
    follow();
  });
  onBeforeUnmount(() => resized?.disconnect());
  watch(reading, follow, { flush: "post" });
}
