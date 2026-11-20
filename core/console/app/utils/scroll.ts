// Where a horizontally scrolling row has more to show: `start` (it is scrolled, so something is left of the view), `end` (something is right of it),
// `both`, or nothing when it all fits. A pixel of rounding is not an edge. Pure: it reads the three measures of the element, nothing else.
export type ScrollEdges = "start" | "end" | "both" | undefined;

export function scrollEdges(el: Pick<HTMLElement, "scrollLeft" | "clientWidth" | "scrollWidth">): ScrollEdges {
  const before = el.scrollLeft > 1;
  const after = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
  return before && after ? "both" : before ? "start" : after ? "end" : undefined;
}
