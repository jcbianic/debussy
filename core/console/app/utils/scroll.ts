export type ScrollEdges = "start" | "end" | "both" | undefined;

export function scrollEdges(el: Pick<HTMLElement, "scrollLeft" | "clientWidth" | "scrollWidth">): ScrollEdges {
  const before = el.scrollLeft > 1;
  const after = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
  return before && after ? "both" : before ? "start" : after ? "end" : undefined;
}
